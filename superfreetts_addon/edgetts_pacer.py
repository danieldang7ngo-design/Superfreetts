"""Adaptive pacing for EdgeTTS requests (token bucket + AIMD).

Why this exists
---------------
A 429 is not one failed request: the service answers it with a 5-15 s backoff
(``service_edgetts._retry_delay_seconds``), so a burst that trips the limit
costs far more wall clock than slowing the burst down would have.  The pacer
watches the send rate that the server tolerates and spaces the next sends so
the batch stays under the limit instead of retrying into it.

Design
------
* ``rate is None`` means "not pacing": the happy path pays nothing.
* ``reset()`` fills the token bucket to ``burst`` so the first ``burst``
  requests go out immediately (the slots that already exist), and only then
  are sends spaced ``1/rate`` apart.
* ``reserve()`` fills the bucket by elapsed time; when a token is available it
  costs nothing, otherwise it returns the seconds to wait and books the future
  slot, so concurrent callers get increasing delays in call order without
  holding a lock while they sleep.
* AIMD: the first 429 drops the rate to 85 % of the observed send rate, every
  later 429 multiplies it by 0.75 (clamped to ``[MIN_RATE, MAX_RATE]``); every
  20 consecutive successes add 0.05/s, and reaching ``MAX_RATE`` switches
  pacing off again.

The pacer is process-wide because the engine calls run on several threads and
event loops; the batch orchestrator calls :func:`RequestPacer.reset` at the
start of each batch and again after the run record is composed, so state never
leaks between batches.

The sleep requested by :meth:`reserve` is NOT charged to the per-text budget
(`EDGETTS_TASK_TIMEOUT_SECONDS`): a text can overrun its deadline by the pace
delay plus ~1 s of permit/attempt floor.  Pacing is off by default, and at
``MIN_RATE`` the delay is at most 1.25 s, so the overrun stays bounded.

Stdlib only: ``scripts/bench_edgetts_throughput.py`` loads this file directly
(``importlib.util.spec_from_file_location``) because importing
``superfreetts_addon`` outside Anki pulls in ``anki``/``aqt``.
"""

import threading
import time

# Never pace below this: one request every 1.25 s already looks like a
# different client to the server and a slower batch just risks the per-text
# budget for no throttling gain.
MIN_RATE = 0.8
# Above this the account is never throttled in measurement, so pacing is
# pointless; reaching it disables pacing until the next 429.
MAX_RATE = 6.0
# Below this many unique tasks a batch cannot make the server complain: a call
# carries at most 3 texts (batch_orchestrator chunking), so counting per call
# would never enable the pacer.
MIN_BATCH_TASKS = 30
# Successful attempts needed before the rate creeps back up.
RECOVERY_STREAK = 20
RECOVERY_STEP = 0.05
# Multiplicative decrease applied to every 429 after the first one.
RATE_LIMIT_FACTOR = 0.75
# The first 429 drops to just under the rate that was just rejected.
FIRST_DROP_FACTOR = 0.85
# How many recent sends define the "observed" send rate.
OBSERVED_WINDOW = 20


class RequestPacer(object):
    """Process-wide, thread-safe adaptive pacer.  See the module docstring."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self.reset()

    # -- public API ------------------------------------------------------

    def reset(self, unique_tasks=0, burst=3.0):
        """Start a batch.  ``unique_tasks`` decides whether pacing may engage."""
        with self._lock:
            self._enabled = int(unique_tasks or 0) >= MIN_BATCH_TASKS
            self._burst = max(1.0, float(burst or 1.0))
            self._tokens = self._burst
            self._rate = None
            self._now = self._clock()
            self._sends = []
            self._ok_streak = 0
            self._waits = 0
            self._wait_s = 0.0
            self._rate_limited = 0

    def reserve(self):
        """Seconds to wait before sending, ``0.0`` when the send may go now."""
        with self._lock:
            if not self._enabled:
                return 0.0
            now = self._clock()
            if self._rate is None:
                self._mark_send(now)
                return 0.0
            self._refill(now)
            if self._tokens >= 1.0:
                self._tokens -= 1.0
                self._mark_send(now)
                return 0.0
            delay = (1.0 - self._tokens) / self._rate
            # Book the future slot now: the next caller must wait longer.
            self._tokens -= 1.0
            self._waits += 1
            self._wait_s += delay
            self._mark_send(now)
            return delay

    def note(self, outcome):
        """Record the result of one attempt: ``'ok'``, ``'rate_limited'``, ..."""
        key = str(outcome or '').strip().lower()
        with self._lock:
            if not self._enabled:
                return
            now = self._clock()
            if key == 'rate_limited':
                if self._rate is None:
                    self._rate = self._clamp(self._observed_rate(now) * FIRST_DROP_FACTOR)
                else:
                    self._rate = self._clamp(self._rate * RATE_LIMIT_FACTOR)
                self._ok_streak = 0
                self._rate_limited += 1
                return
            if key == 'ok':
                self._ok_streak += 1
                if self._ok_streak >= RECOVERY_STREAK and self._rate is not None:
                    self._ok_streak = 0
                    recovered = self._rate + RECOVERY_STEP
                    self._rate = None if recovered >= MAX_RATE else recovered

    def snapshot(self):
        """Current state, for the run metrics line."""
        with self._lock:
            return {
                'enabled': self._enabled,
                'rate': self._rate,
                'waits': self._waits,
                'wait_s': round(self._wait_s, 3),
                'rate_limited': self._rate_limited,
            }

    # -- internals -------------------------------------------------------

    @property
    def enabled(self):
        return self._enabled

    def _clamp(self, rate):
        return max(MIN_RATE, min(MAX_RATE, rate))

    def _refill(self, now):
        elapsed = now - self._now
        self._now = now
        if elapsed > 0 and self._rate:
            self._tokens = min(self._burst, self._tokens + elapsed * self._rate)

    def _mark_send(self, now):
        self._sends.append(now)
        if len(self._sends) > OBSERVED_WINDOW:
            del self._sends[0]

    def _observed_rate(self, now):
        """Sends per second over the last ``OBSERVED_WINDOW`` sends."""
        if len(self._sends) < 2:
            return MAX_RATE
        span = self._sends[-1] - self._sends[0]
        if span <= 0:
            return MAX_RATE
        return (len(self._sends) - 1) / span


pacer = RequestPacer()
