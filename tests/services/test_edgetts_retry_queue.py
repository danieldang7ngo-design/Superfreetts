"""Retry/cooldown semantics of the EdgeTTS batch path.

Regression target (measured 2026-12-09 on a 50-note run): a single HTTP 429 or
503 set the module-wide 60 s connectivity deadline, and every retry then slept
``max(backoff, remaining_cooldown)`` while still holding a permit, so three
workers froze for a minute at a time.

What must hold now:
* 429/503 get a per-request backoff, capped, honouring Retry-After;
* only a hard connection failure sets the batch-wide cooldown;
* a text can spend at most EDGETTS_TASK_TIMEOUT_SECONDS in total;
* every permit is returned (the semaphore can be filled again after a batch).
"""

import asyncio
import json
import threading
import time

import aiohttp
import pytest

from superfreetts_addon import edgetts_metrics
from superfreetts_addon.audio import edgetts_pacer
from superfreetts_addon.services import service_edgetts

_REAL_PREFLIGHT = service_edgetts._is_edge_connectivity_available


class _FakeVoice(object):
    voice_key = 'vi-VN-HoaiMyNeural'


class _HTTPError(Exception):
    """Stands in for aiohttp.WSServerHandshakeError with a status + headers."""

    def __init__(self, status, retry_after=None):
        Exception.__init__(self, 'HTTP {}'.format(status))
        self.status = status
        self.headers = {}
        if retry_after is not None:
            self.headers['Retry-After'] = str(retry_after)


class _Communicate:
    """Drop-in for edge_tts.Communicate driven by a per-text outcome script."""

    def __init__(self, text, outcome):
        self._text = text
        self._outcome = outcome

    async def stream(self):
        if self._outcome == 'ok':
            yield {'type': 'audio', 'data': b'ID3' + self._text.encode('utf-8')[:8]}
            return
        if self._outcome == 'hang':
            await asyncio.sleep(3600)
            yield {'type': 'audio', 'data': b''}
            return
        if isinstance(self._outcome, tuple) and self._outcome[0] == 'partial':
            # Bytes reach the caller, then the stream dies: the truncated-audio
            # path the vendor patch raises NoAudioReceived for.
            yield {'type': 'audio', 'data': b'ID3-partial'}
            raise self._outcome[1]
        raise self._outcome


class _WebSocketClosed(Exception):
    """A WebSocket error that carries the aiohttp close code."""

    def __init__(self, code=1006, message='websocket closed'):
        Exception.__init__(self, message)
        self.code = code


class _IncompleteAudio(Exception):
    """The vendored patch's truncation exception (NoAudioReceived-shaped)."""


class _Harness(object):
    """Records how many times each text was attempted, replaying a script."""

    def __init__(self):
        self.used = {}
        self.scripts = {}
        self.order = []
        self.starts = {}

    def reset(self, scripts):
        self.used = {}
        self.scripts = dict((key, list(value)) for key, value in scripts.items())
        self.order = []
        self.starts = {}

    def communicate(self, text, voice_key, **kwargs):
        script = self.scripts.get(text) or ['ok']
        used = self.used.get(text, 0)
        self.used[text] = used + 1
        self.order.append(text)
        self.starts.setdefault(text, []).append(time.monotonic())
        return _Communicate(text, script[min(used, len(script) - 1)])


@pytest.fixture(autouse=True)
def fast_edgetts(monkeypatch, tmp_path):
    """Neutralise network probes, sleeps and metrics persistence."""
    service_edgetts._request_gate = None
    service_edgetts._request_gate_size = None
    service_edgetts._edge_connectivity_failure_until = 0.0
    monkeypatch.setattr(service_edgetts, '_is_edge_connectivity_available', lambda: True)

    sleeps = []

    async def _fast_sleep(seconds):
        sleeps.append(seconds)

    monkeypatch.setattr(service_edgetts, '_sleep', _fast_sleep)

    edgetts_metrics.reset()
    edgetts_metrics.set_runs_path(str(tmp_path / 'edgetts_runs.jsonl'))
    edgetts_metrics.set_summary_logging(False)   # never append to a real user log
    # The pacer is process-wide: start and end every test from a clean state.
    edgetts_pacer.pacer.reset()
    yield sleeps
    edgetts_pacer.pacer.reset()
    edgetts_metrics.reset()
    edgetts_metrics.set_runs_path(None)
    edgetts_metrics.set_summary_logging(True)
    service_edgetts._request_gate = None
    service_edgetts._request_gate_size = None
    service_edgetts._edge_connectivity_failure_until = 0.0


def _service(monkeypatch, scripts, **config):
    harness = _Harness()
    harness.reset(scripts)
    monkeypatch.setattr(service_edgetts.edge_tts, 'Communicate', harness.communicate)
    service = service_edgetts.EdgeTTS()
    settings = {'concurrency_workers': 3, 'retry_backoff_seconds': 1,
                'wave_start_stagger_ms': 0, 'initial_delay_max_ms': 0}
    settings.update(config)
    service.configure(settings)
    return service, harness


def test_transient_failure_twice_then_success_returns_audio(monkeypatch):
    service, harness = _service(monkeypatch, {
        'a': [_HTTPError(429), _HTTPError(503), 'ok'],
    }, max_retries=3)

    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert results[0] is not None
    assert results[0].startswith(b'ID3')
    assert harness.used['a'] == 3


def test_429_does_not_set_the_global_cooldown_and_does_not_stall_others(monkeypatch, fast_edgetts):
    service, harness = _service(monkeypatch, {
        'a': [_HTTPError(429, retry_after=120)],
        'b': ['ok'],
        'c': ['ok'],
    }, max_retries=1, concurrency_workers=1)

    results = service.get_tts_audio_batch(['a', 'b', 'c'], _FakeVoice(), {})

    assert results[0] is None                 # 'a' never succeeds
    assert results[1] is not None             # ... but b and c are untouched
    assert results[2] is not None
    assert service_edgetts._edge_connectivity_failure_until == 0.0
    assert service_edgetts._connectivity_cooldown_remaining() == 0.0
    # Retry-After: 120 must be capped, never waited out (old code slept >= 60 s
    # while holding the only permit).
    assert fast_edgetts, 'sleeps should have been recorded'
    assert max(fast_edgetts) <= service_edgetts.DEFAULT_EDGE_RATE_LIMIT_MAX_DELAY_SECONDS


def test_hard_connection_error_does_set_the_global_cooldown(monkeypatch):
    service, _ = _service(monkeypatch, {
        'a': [aiohttp.ClientConnectionError('connection reset by peer')],
    }, max_retries=0)

    before = time.time()
    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert results[0] is None
    assert service_edgetts._edge_connectivity_failure_until > before
    assert service_edgetts._connectivity_cooldown_remaining() > 0


def test_403_is_classified_as_auth_and_not_as_connectivity(monkeypatch):
    service, _ = _service(monkeypatch, {'a': [_HTTPError(403)]}, max_retries=0)

    service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert service_edgetts._edge_connectivity_failure_until == 0.0


def test_semaphore_permits_are_all_returned_after_a_batch(monkeypatch):
    service, _ = _service(monkeypatch, {'a': ['ok'], 'b': ['ok']}, concurrency_workers=3)

    results = service.get_tts_audio_batch(['a', 'b'], _FakeVoice(), {})
    assert all(result is not None for result in results)

    gate = service_edgetts._get_request_gate(3)
    acquired = 0
    try:
        while gate.acquire(blocking=False):
            acquired += 1
            if acquired > 3:
                break
    finally:
        for _ in range(min(acquired, 3)):
            gate.release()

    assert acquired == 3, 'permit leak: only {} of 3 slots free'.format(acquired)


def test_per_text_budget_caps_time_spent_on_a_hanging_text(monkeypatch):
    monkeypatch.setattr(service_edgetts.batch_constants, 'EDGETTS_TASK_TIMEOUT_SECONDS', 1)
    service, harness = _service(monkeypatch, {'a': ['hang']}, max_retries=3)

    started = time.monotonic()
    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})
    elapsed = time.monotonic() - started

    assert results[0] is None
    assert elapsed < 4.0, 'a hung text held the permit for {:.1f}s'.format(elapsed)
    assert service_edgetts._edge_connectivity_failure_until == 0.0


def test_second_pass_recovers_a_text_that_failed_the_first_round(monkeypatch):
    service, harness = _service(monkeypatch, {
        'a': [_HTTPError(429), _HTTPError(429), 'ok'],
    }, max_retries=1)

    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert results[0] is not None
    assert harness.used['a'] == 3


def test_retry_delay_honours_and_caps_retry_after():
    delay = service_edgetts._retry_delay_seconds(
        'rate_limited', 1, 5, retry_after=120, remaining_budget=170,
    )
    assert delay == service_edgetts.DEFAULT_EDGE_RATE_LIMIT_MAX_DELAY_SECONDS

    delay = service_edgetts._retry_delay_seconds(
        'rate_limited', 1, 5, retry_after=3, remaining_budget=170,
    )
    assert delay == 3.0

    # No Retry-After: stepped backoff, still capped.
    delay = service_edgetts._retry_delay_seconds('rate_limited', 9, 30, remaining_budget=170)
    assert delay <= service_edgetts.DEFAULT_EDGE_RATE_LIMIT_MAX_DELAY_SECONDS


def test_retry_delay_never_outlives_the_remaining_budget():
    delay = service_edgetts._retry_delay_seconds(
        'timeout', 3, 30, remaining_budget=2.0,
    )
    assert delay <= 2.0
    assert service_edgetts._retry_delay_seconds('timeout', 1, 5, remaining_budget=0.0) == 0.0


def test_retry_after_header_parsing():
    assert service_edgetts._parse_retry_after('7') == 7.0
    assert service_edgetts._parse_retry_after(None) is None
    assert service_edgetts._parse_retry_after('garbage') is None
    assert service_edgetts._parse_retry_after('-5') is None


# --- preflight: probe the real synthesis host, never fail silently ---------

def test_preflight_probes_the_synthesis_host(monkeypatch):
    seen = []

    class _FakeSocket(object):
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

    def fake_create_connection(address, timeout=None):
        seen.append(address)
        return _FakeSocket()

    monkeypatch.setattr(service_edgetts.socket, 'create_connection', fake_create_connection)

    assert _REAL_PREFLIGHT() is True
    assert seen and seen[0] == ('api.msedgeservices.com', 443)


def test_preflight_retries_once_before_declaring_the_batch_offline(monkeypatch):
    calls = []

    def failing_probe(host=None):
        calls.append(host)
        return False

    monkeypatch.setattr(service_edgetts, '_probe_synth_host', failing_probe)
    monkeypatch.setattr(service_edgetts, 'DEFAULT_EDGE_PREFLIGHT_RETRY_DELAY_SECONDS', 0.0)

    assert _REAL_PREFLIGHT() is False
    assert len(calls) == 2, 'a single socket hiccup must not drop the chunk'
    assert service_edgetts._connectivity_cooldown_remaining() > 0


def test_preflight_failure_is_counted_and_never_silent(monkeypatch, tmp_path):
    monkeypatch.setattr(service_edgetts, '_is_edge_connectivity_available', _REAL_PREFLIGHT)
    monkeypatch.setattr(service_edgetts, '_probe_synth_host', lambda host=None: False)
    monkeypatch.setattr(service_edgetts, 'DEFAULT_EDGE_PREFLIGHT_RETRY_DELAY_SECONDS', 0.0)

    service, harness = _service(monkeypatch, {'a': ['ok'], 'b': ['ok']})

    results = service.get_tts_audio_batch(['a', 'b'], _FakeVoice(), {})

    assert results == [None, None]
    assert harness.used == {}, 'no request may be attempted while the probe says offline'
    assert service_edgetts._connectivity_cooldown_remaining() > 0

    import json
    with open(tmp_path / 'edgetts_runs.jsonl', 'r', encoding='utf-8') as handle:
        row = json.loads(handle.read().strip().splitlines()[-1])
    assert row['preflight_failed'] == 2
    assert row['attempts'] == 2
    assert row['skip_reason'] == 'preflight'


def test_requested_and_effective_workers_are_recorded(monkeypatch, tmp_path):
    service, _ = _service(monkeypatch, {'a': ['ok']}, concurrency_workers=3)

    service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    import json
    with open(tmp_path / 'edgetts_runs.jsonl', 'r', encoding='utf-8') as handle:
        row = json.loads(handle.read().strip().splitlines()[-1])
    assert row['cap'] == 3
    assert row['requested_workers'] == 3


# --- M1/M2: close codes and the truncated-vs-zero-audio split --------------

def _last_row(tmp_path):
    with open(tmp_path / 'edgetts_runs.jsonl', 'r', encoding='utf-8') as handle:
        return json.loads(handle.read().strip().splitlines()[-1])


def test_close_code_1006_after_partial_audio_is_recorded(monkeypatch, tmp_path):
    """M1: a WebSocket 1006 close is its own trace, not an empty close_codes."""
    monkeypatch.setattr(service_edgetts, 'DEFAULT_EDGE_SECOND_PASS_TOTAL_SECONDS', 0.0)
    service, harness = _service(monkeypatch, {
        'a': [('partial', _WebSocketClosed(1006))],
    }, max_retries=0)

    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert results[0] is None
    assert harness.used['a'] == 1
    row = _last_row(tmp_path)
    assert row['close_codes'] == {'1006': 1}
    assert row['closed_before_audio'] == 1
    assert row['incomplete_audio'] == 0


def test_truncated_stream_with_bytes_is_incomplete_audio(monkeypatch, tmp_path):
    """M2: bytes then a missing turn.end is 'incomplete', not 'no audio'."""
    monkeypatch.setattr(service_edgetts, 'DEFAULT_EDGE_SECOND_PASS_TOTAL_SECONDS', 0.0)
    service, _ = _service(monkeypatch, {
        'a': [('partial', _IncompleteAudio(
            'Audio was received but the turn never ended (64 bytes before close)'))],
    }, max_retries=0)

    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert results[0] is None
    row = _last_row(tmp_path)
    assert row['incomplete_audio'] == 1
    assert row['closed_before_audio'] == 0


def test_truncation_without_bytes_is_closed_before_audio(monkeypatch, tmp_path):
    """M2: the same exception with no bytes is a genuine pre-audio close."""
    monkeypatch.setattr(service_edgetts, 'DEFAULT_EDGE_SECOND_PASS_TOTAL_SECONDS', 0.0)
    service, _ = _service(monkeypatch, {
        'a': [_IncompleteAudio(
            'Audio was received but the turn never ended (0 bytes before close)')],
    }, max_retries=0)

    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert results[0] is None
    row = _last_row(tmp_path)
    assert row['closed_before_audio'] == 1
    assert row['incomplete_audio'] == 0


def test_byte_count_in_a_truncation_message_is_not_a_close_code():
    """m5: '1024 bytes before close' must not become close code 1024."""
    service = service_edgetts.EdgeTTS()
    error = _IncompleteAudio(
        'Audio was received but the turn never ended (1024 bytes before close)')
    assert service._extract_close_code(error) is None


# --- M4: the retry backoff must not hold the permit -----------------------

def test_release_before_backoff_frees_the_permit_for_another_text(monkeypatch):
    """The bug behind the 60 s freeze: sleeping while still holding a slot.

    A real 0.3 s backoff (fixed delay, real asyncio.sleep) and a cap-1 gate are
    shared by two workers; the second text is staggered by 50 ms so it tries to
    enter while the first is asleep.  With the release in the right place it
    starts during the backoff; holding the permit would delay it past the retry.
    """
    gate = threading.BoundedSemaphore(1)
    monkeypatch.setattr(service_edgetts, '_get_request_gate', lambda size: gate)

    def _fixed_delay(outcome, attempt, backoff_step, retry_after=None,
                     cooldown_remaining=0.0, remaining_budget=0.0):
        return 0.3

    monkeypatch.setattr(service_edgetts, '_retry_delay_seconds', _fixed_delay)

    async def _real_sleep(seconds):
        await asyncio.sleep(seconds)

    monkeypatch.setattr(service_edgetts, '_sleep', _real_sleep)
    service, harness = _service(monkeypatch, {
        'a': [_HTTPError(429), 'ok'],
        'b': ['ok'],
    }, max_retries=1, concurrency_workers=2, wave_start_stagger_ms=50)

    results = service.get_tts_audio_batch(['a', 'b'], _FakeVoice(), {})

    assert results[0] is not None and results[1] is not None
    assert len(harness.starts['a']) == 2
    assert harness.starts['a'][1] - harness.starts['a'][0] >= 0.25
    assert harness.starts['a'][0] < harness.starts['b'][0] < harness.starts['a'][1]


# --- M5: a cancelled permit wait must not leak the slot --------------------

def test_cancelled_permit_wait_does_not_leak_a_slot():
    class _TrackingGate(object):
        def __init__(self):
            self.sem = threading.BoundedSemaphore(1)
            self.thread_acquired = threading.Event()

        def acquire(self):
            acquired = self.sem.acquire()
            if acquired:
                self.thread_acquired.set()
            return acquired

        def release(self):
            self.sem.release()

    gate = _TrackingGate()
    gate.sem.acquire()   # full: the worker thread blocks in acquire()

    async def _scenario():
        task = asyncio.ensure_future(
            service_edgetts._acquire_request_slot(gate, time.monotonic() + 10)
        )
        await asyncio.sleep(0.05)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        # Free the gate: the abandoned thread takes it and must hand it back.
        gate.sem.release()
        assert await asyncio.to_thread(gate.thread_acquired.wait, 2.0)
        for _ in range(100):
            if gate.sem.acquire(blocking=False):
                return True
            await asyncio.sleep(0.01)
        return False

    available = asyncio.run(_scenario())
    assert available is True, 'the permit was leaked by the cancelled acquire'


# --- m2/m9: permanent failures and the unset-worker fallback ---------------

def test_permanent_auth_failure_is_not_retried_by_the_second_pass(monkeypatch):
    service, harness = _service(monkeypatch, {'a': [_HTTPError(403)]}, max_retries=0)

    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert results[0] is None
    assert harness.used['a'] == 1


def test_unset_concurrency_workers_falls_back_to_the_engine_cap(monkeypatch, tmp_path):
    harness = _Harness()
    harness.reset({'a': ['ok']})
    monkeypatch.setattr(service_edgetts.edge_tts, 'Communicate', harness.communicate)
    service = service_edgetts.EdgeTTS()
    service.configure({'retry_backoff_seconds': 1, 'wave_start_stagger_ms': 0,
                       'initial_delay_max_ms': 0})

    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert results[0] is not None
    row = _last_row(tmp_path)
    cap = service_edgetts.batch_constants.EDGETTS_MAX_WORKERS
    assert row['requested_workers'] == cap
    assert row['cap'] == cap


# --- M1: pacer metrics may only describe real pacing -----------------------

def test_pacing_off_records_no_pacer_metrics_even_on_a_30_task_batch(monkeypatch, tmp_path):
    """The orchestrator enables the pacer from the batch size alone.

    With ``pacing_enabled`` off nothing is reserved or noted, so the run record
    must not claim a rate the run never applied (review M1).
    """
    service, _harness = _service(
        monkeypatch, {'a': [_HTTPError(429), _HTTPError(429), 'ok']},
        max_retries=3, pacing_enabled=False,
    )
    # Exactly what _execute_unique_tasks_unified does for >= MIN_BATCH_TASKS.
    edgetts_pacer.pacer.reset(unique_tasks=30, burst=3.0)
    assert edgetts_pacer.pacer.enabled is True

    batch = edgetts_metrics.start_batch(unique_tasks=30, note_count=30)
    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})
    record = edgetts_metrics.finish_batch(batch)

    assert results[0] is not None
    assert record['attempts'] == 3
    assert record['rate_limited'] == 2
    assert record['pacer_waits'] == 0
    assert record['pacer_rate'] is None
    assert record['pacer_429'] == 0

    row = _last_row(tmp_path)             # and what production actually writes
    assert row['pacer_waits'] == 0
    assert row['pacer_rate'] is None
    assert row['pacer_429'] == 0


def test_non_batch_call_never_inherits_a_leftover_paced_rate(monkeypatch, fast_edgetts):
    """A small call after a paced batch must not sleep: review minor #1."""
    service, _harness = _service(monkeypatch, {}, pacing_enabled=False)
    edgetts_pacer.pacer.reset(unique_tasks=60, burst=3.0)
    edgetts_pacer.pacer.note('rate_limited')
    assert edgetts_pacer.pacer.snapshot()['rate'] is not None

    results = service.get_tts_audio_batch(
        ['a', 'b', 'c', 'd', 'e', 'f'], _FakeVoice(), {}
    )

    assert all(result is not None for result in results)
    assert fast_edgetts == []             # no pace sleep, no retry sleep
    assert edgetts_pacer.pacer.snapshot()['enabled'] is False


def test_paced_batch_reserves_before_the_permit_and_notes_the_outcome(
        monkeypatch, fast_edgetts):
    """The service wiring claim: reserve() first, then the permit, then note()."""
    service, _harness = _service(
        monkeypatch, {'a': [_HTTPError(429), 'ok']},
        max_retries=2, pacing_enabled=True,
    )
    events = []
    notes = []

    real_reserve = edgetts_pacer.pacer.reserve
    real_note = edgetts_pacer.pacer.note
    real_acquire = service_edgetts._acquire_request_slot

    def reserve():
        events.append('reserve')
        return real_reserve()

    def note(outcome):
        notes.append(outcome)
        return real_note(outcome)

    async def acquire(gate, deadline):
        events.append('permit')
        return await real_acquire(gate, deadline)

    monkeypatch.setattr(edgetts_pacer.pacer, 'reserve', reserve)
    monkeypatch.setattr(edgetts_pacer.pacer, 'note', note)
    monkeypatch.setattr(service_edgetts, '_acquire_request_slot', acquire)
    edgetts_pacer.pacer.reset(unique_tasks=40, burst=3.0)

    results = service.get_tts_audio_batch(['a'], _FakeVoice(), {})

    assert results[0] is not None
    assert events[:2] == ['reserve', 'permit']
    assert 'rate_limited' in notes
    assert notes[-1] == 'ok'
    assert edgetts_pacer.pacer.snapshot()['rate_limited'] == 1
