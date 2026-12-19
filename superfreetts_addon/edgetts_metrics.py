"""Per-run instrumentation for the EdgeTTS engine.

Why this exists
---------------
A 1 000-card batch is ~3 030 requests.  The only way to tell "slow because the
cap is 1" from "slow because 2 % of requests hang for 180 s" is to record, per
run: the effective concurrency cap, per-attempt latency and outcome, retries,
cache hits and the total wall clock.  ``usage_log.json`` does not carry any of
that, so batches were undiagnosable.

What it writes
--------------
* ``user_files/edgetts_runs.jsonl`` - one JSON object per batch run, newest
  last, at most :data:`MAX_RUN_LINES` lines / :data:`MAX_RUN_FILE_BYTES` bytes.
  Records are versioned: ``schema: 2`` (current) counts every attempt in
  ``attempts`` / ``attempts_failed`` and the texts that never produced audio in
  ``texts_failed``.  Older lines carry no ``schema`` key and use the previous
  names ``requests`` (attempts) and ``failed`` (attempts that were not ok); a
  reader must accept both shapes.
* ``attempts`` also counts a pre-flight timeout - the per-text deadline had
  already expired, or the concurrency permit was never acquired - even though
  no request left the process; ``attempts_failed`` can therefore exceed the
  number of requests the server actually saw.
* ``pacer_rate`` / ``pacer_429`` / ``pacer_waits`` describe real pacing only:
  they stay ``None`` / ``0`` / ``0`` when the ``pacing_enabled`` option is off
  (the shipped default), whatever the batch size.  The ``Pacing:`` summary line
  is emitted only when one of them is non-zero, and never for a standalone call.
* one ``Run summary`` entry in ``user_files/log/edgetts_runtime.log`` through
  ``service_logger.write_log`` - written regardless of ``debug_logging`` so the
  numbers exist after a user reports a slow batch.

Contract
--------
Every public function swallows its own exceptions: instrumentation must never
raise into the TTS path, never change a result and never block a batch.

Usage (all optional, all cheap)::

    run = start_call(cap=3, text_count=12, char_count=900)
    record_attempt(run, 'ok', 1.23, attempt=1, audio_bytes=21888)
    finish_call(run)

    batch = start_batch(unique_tasks=12)
    note_cache_hits(3)
    finish_batch(batch)
"""

import json
import math
import os
import threading
import time

from . import logging_utils

logger = logging_utils.get_child_logger(__name__)

_ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RUNS_FILENAME = 'edgetts_runs.jsonl'
MAX_RUN_LINES = 50
MAX_RUN_FILE_BYTES = 256 * 1024
# Bound the raw samples kept in memory so a long batch cannot grow the module.
MAX_SAMPLES = 20000

# Outcome -> counting bucket.  ``incomplete_audio`` is kept apart from
# ``no_audio`` because it means bytes arrived but ``turn.end`` never did (a
# truncated stream), which is a different server behaviour to "nothing at all".
BUCKETS = (
    'ok',
    'timeout',
    'no_audio',
    'closed_before_audio',
    'incomplete_audio',
    'auth_403',
    'rate_limited',
    'connectivity',
    'preflight_failed',
    'other',
)

_STATE_LOCK = threading.Lock()
_FILE_LOCK = threading.Lock()
_runs_path = None
_batch = None
_summary_logging = True


# ---------------------------------------------------------------------------
# Path handling
# ---------------------------------------------------------------------------

def set_runs_path(path):
    """Override the JSONL path (tests, or a user pointing it elsewhere).

    ``None`` restores the default ``superfreetts_addon/user_files`` location.
    """
    global _runs_path
    _runs_path = path


def set_summary_logging(enabled):
    """Enable/disable the ``Run summary`` log line (tests turn it off so they
    never append to a real user log)."""
    global _summary_logging
    _summary_logging = bool(enabled)


def get_runs_path():
    """Absolute path of the run log."""
    if _runs_path:
        return _runs_path
    return os.path.join(os.path.dirname(_ADDON_DIR), 'user_files', DEFAULT_RUNS_FILENAME)


# ---------------------------------------------------------------------------
# Small statistics helpers (also used by the bench harness expectations)
# ---------------------------------------------------------------------------

def percentile(values, pct):
    """Nearest-rank percentile, no interpolation. ``None`` for an empty list."""
    if not values:
        return None
    ordered = sorted(values)
    rank = int(math.ceil((float(pct) / 100.0) * len(ordered))) - 1
    if rank < 0:
        rank = 0
    if rank >= len(ordered):
        rank = len(ordered) - 1
    return ordered[rank]


def max_overlap(intervals):
    """Peak number of simultaneously open ``(start, end)`` intervals."""
    if not intervals:
        return 0
    events = []
    for start, end in intervals:
        events.append((start, 1))
        events.append((end, -1))
    # End before start at the same timestamp: a request that finished frees its
    # slot before the next one is counted as in flight.
    events.sort(key=lambda item: (item[0], item[1]))
    current = 0
    peak = 0
    for _, delta in events:
        current += delta
        if current > peak:
            peak = current
    return peak


# ---------------------------------------------------------------------------
# Handle/counter plumbing
# ---------------------------------------------------------------------------

def _new_call(cap, text_count, char_count, requested=None):
    return {
        'started_mono': time.monotonic(),
        # ``cap`` is the effective concurrency (min of the cap constant and the
        # configured workers); ``requested`` is what the user configured.  Both
        # are kept so a slow run can be diagnosed without guessing which won.
        'cap': max(0, int(cap or 0)),
        'requested': max(0, int(requested if requested is not None else (cap or 0))),
        'text_count': max(0, int(text_count or 0)),
        'char_count': max(0, int(char_count or 0)),
        'attempts': 0,
        'buckets': dict((bucket, 0) for bucket in BUCKETS),
        'retries': 0,
        'durations_ms': [],
        'intervals': [],
        'audio_bytes': 0,
        'close_codes': {},
        'texts_ok': 0,
    }


def _bucket_for(outcome):
    key = str(outcome or 'other').strip().lower()
    return key if key in BUCKETS else 'other'


def _merge_into(target, source):
    target['calls'] = target.get('calls', 0) + 1
    target['texts_ok'] = target.get('texts_ok', 0) + source.get('texts_ok', 0)
    if source.get('requested'):
        target.setdefault('requested_workers', []).append(source['requested'])
    target['attempts'] += source['attempts']
    for bucket, count in source['buckets'].items():
        target['buckets'][bucket] = target['buckets'].get(bucket, 0) + count
    target['retries'] += source['retries']
    target['audio_bytes'] += source['audio_bytes']
    for code, count in source['close_codes'].items():
        target['close_codes'][code] = target['close_codes'].get(code, 0) + count
    room = MAX_SAMPLES - len(target['durations_ms'])
    if room > 0:
        target['durations_ms'].extend(source['durations_ms'][:room])
        target['intervals'].extend(source['intervals'][:room])


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def start_batch(unique_tasks=0, note_count=0):
    """Open a batch-level run. Returns a handle (never raises)."""
    global _batch
    try:
        handle = {
            'started_wall': time.time(),
            'started_mono': time.monotonic(),
            'unique_tasks': max(0, int(unique_tasks or 0)),
            'note_count': max(0, int(note_count or 0)),
            'cache_hits': 0,
            'calls': 0,
            'attempts': 0,
            'text_count': 0,
            'char_count': 0,
            'caps': [],
            'requested_workers': [],
            'buckets': dict((bucket, 0) for bucket in BUCKETS),
            'retries': 0,
            'durations_ms': [],
            'intervals': [],
            'audio_bytes': 0,
            'close_codes': {},
            'texts_ok': 0,
        }
        with _STATE_LOCK:
            _batch = handle
        return handle
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug('EdgeTTS metrics: start_batch failed: %s', exc)
        return None


def note_cache_hits(count=1):
    """Add cache hits served without calling the engine."""
    try:
        delta = max(0, int(count or 0))
        with _STATE_LOCK:
            if _batch is not None:
                _batch['cache_hits'] += delta
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug('EdgeTTS metrics: note_cache_hits failed: %s', exc)


def set_batch_totals(handle=None, unique_tasks=None, note_count=None, cache_hits=None):
    """Replace batch totals with the engine's own share of the batch.

    ``start_batch`` runs before dedup has grouped tasks by engine, so it can
    only see batch-wide numbers.  A batch that mixes EdgeTTS with Kokoro/Piper
    would otherwise report their tasks and cache hits as EdgeTTS work.  Passing
    ``None`` leaves a field unchanged.
    """
    try:
        with _STATE_LOCK:
            batch = handle if handle is not None else _batch
            if batch is None:
                return
            if unique_tasks is not None:
                batch['unique_tasks'] = max(0, int(unique_tasks))
            if note_count is not None:
                batch['note_count'] = max(0, int(note_count))
            if cache_hits is not None:
                batch['cache_hits'] = max(0, int(cache_hits))
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug('EdgeTTS metrics: set_batch_totals failed: %s', exc)


def start_call(cap, text_count=0, char_count=0, requested=None):
    """Open one engine call (one chunk). Returns a handle or ``None``."""
    try:
        return _new_call(cap, text_count, char_count, requested)
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug('EdgeTTS metrics: start_call failed: %s', exc)
        return None


def record_attempt(handle, outcome, duration_s, attempt=1, close_code=None, audio_bytes=0):
    """Record one request attempt. Call once per attempt, including failures."""
    try:
        if not handle:
            return
        bucket = _bucket_for(outcome)
        duration_ms = max(0.0, float(duration_s or 0.0) * 1000.0)
        ended = time.monotonic()
        handle['attempts'] += 1
        handle['buckets'][bucket] = handle['buckets'].get(bucket, 0) + 1
        if attempt and int(attempt) > 1:
            handle['retries'] += 1
        if len(handle['durations_ms']) < MAX_SAMPLES:
            handle['durations_ms'].append(round(duration_ms, 1))
            handle['intervals'].append((ended - float(duration_s or 0.0), ended))
        if audio_bytes:
            handle['audio_bytes'] += int(audio_bytes)
        if close_code is not None:
            key = str(close_code)
            handle['close_codes'][key] = handle['close_codes'].get(key, 0) + 1
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug('EdgeTTS metrics: record_attempt failed: %s', exc)


def finish_call(handle, skipped_texts=0, skip_reason=None, audio_count=None,
                skipped_bucket='connectivity'):
    """Close a call handle, merging it into the open batch (or writing it alone).

    Returns the call's metrics dict, or ``None`` when the handle is falsy.
    """
    try:
        if not handle:
            return None
        call = dict(handle)
        call['wall_s'] = round(time.monotonic() - handle['started_mono'], 3)
        if audio_count is not None:
            call['texts_ok'] = max(0, int(audio_count))
        if skipped_texts:
            skipped = max(0, int(skipped_texts))
            bucket = _bucket_for(skipped_bucket)
            call['attempts'] += skipped
            call['buckets'][bucket] = call['buckets'].get(bucket, 0) + skipped
        with _STATE_LOCK:
            batch = _batch
            if batch is not None:
                _merge_into(batch, call)
                batch['text_count'] += call['text_count']
                batch['char_count'] += call['char_count']
                if call['cap']:
                    batch['caps'].append(call['cap'])
                merged = True
            else:
                merged = False
        if not merged:
            record = _compose(handle, call)
            record['wall_s'] = call['wall_s']
            record['skip_reason'] = skip_reason
            # A call without a batch has no batch-level pacing to report.
            _emit(record, include_pacing=False)
            return record
        return call
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug('EdgeTTS metrics: finish_call failed: %s', exc)
        return None


def finish_batch(handle=None, note_count=None):
    """Close the batch and persist one JSONL line + one log summary line."""
    global _batch
    try:
        with _STATE_LOCK:
            batch = handle if handle is not None else _batch
            if batch is None:
                return None
            if _batch is batch:
                _batch = None
        record = _compose(batch, batch)
        record['wall_s'] = round(time.monotonic() - batch['started_mono'], 3)
        record['send_rate'] = (round(record['attempts'] / record['wall_s'], 3)
                               if record['wall_s'] else 0.0)
        record['unique_tasks'] = batch['unique_tasks'] or record['attempts']
        record['cache_hits'] = batch['cache_hits']
        if note_count is not None:
            record['notes'] = max(0, int(note_count))
        elif batch['note_count']:
            record['notes'] = batch['note_count']
        # A batch that never reached EdgeTTS (all cache hits, or another
        # engine) carries no EdgeTTS signal: do not let it push real runs out
        # of the 50-line window.
        if record['attempts'] or record['calls']:
            _emit(record)
        return record
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug('EdgeTTS metrics: finish_batch failed: %s', exc)
        return None


def reset():
    """Drop in-memory state (tests)."""
    global _batch
    with _STATE_LOCK:
        _batch = None


# ---------------------------------------------------------------------------
# Record composition / persistence
# ---------------------------------------------------------------------------

def _compose(batch_like, counters):
    durations = list(counters['durations_ms'])
    caps = counters.get('caps') or []
    texts_total = counters.get('text_count', 0)
    texts_ok = counters.get('texts_ok', 0)
    record = {
        'ts': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'cap': max(caps) if caps else (counters.get('cap') or 0),
        'requested_workers': (max(counters['requested_workers'])
                              if counters.get('requested_workers')
                              else counters.get('requested', counters.get('cap') or 0)),
        'calls': counters.get('calls', 1),
        'schema': 2,
        'attempts': counters['attempts'],
        'ok': counters['buckets'].get('ok', 0),
        'timeout': counters['buckets'].get('timeout', 0),
        'no_audio': counters['buckets'].get('no_audio', 0),
        'closed_before_audio': counters['buckets'].get('closed_before_audio', 0),
        'incomplete_audio': counters['buckets'].get('incomplete_audio', 0),
        'auth_403': counters['buckets'].get('auth_403', 0),
        'rate_limited': counters['buckets'].get('rate_limited', 0),
        'connectivity': counters['buckets'].get('connectivity', 0),
        'preflight_failed': counters['buckets'].get('preflight_failed', 0),
        'other': counters['buckets'].get('other', 0),
        'retries': counters['retries'],
        'chars': counters.get('char_count', 0),
        'audio_bytes': counters['audio_bytes'],
        'max_concurrency': max_overlap(counters['intervals']),
        'p50_ms': percentile(durations, 50),
        'p95_ms': percentile(durations, 95),
        'max_ms': max(durations) if durations else None,
        'attempts_failed': max(0, counters['attempts'] - counters['buckets'].get('ok', 0)),
        'close_codes': dict(counters.get('close_codes') or {}),
        'unique_tasks': texts_total,
        'texts_total': texts_total,
        'texts_ok': texts_ok,
        'texts_failed': max(0, texts_total - texts_ok),
        'pacer_waits': 0,
        'pacer_wait_s': 0.0,
        'pacer_rate': None,
        'pacer_429': 0,
        'cache_hits': 0,
        'notes': 0,
    }
    # Pacing tells "the server throttled me" apart from "I throttled myself".
    snapshot = _pacer_snapshot()
    record['pacer_waits'] = int(snapshot.get('waits', 0) or 0)
    record['pacer_wait_s'] = float(snapshot.get('wait_s', 0.0) or 0.0)
    record['pacer_rate'] = snapshot.get('rate')
    record['pacer_429'] = int(snapshot.get('rate_limited', 0) or 0)
    return record


def _pacer_snapshot():
    """Pacer state, or {} - instrumentation must never raise."""
    try:
        from .audio import edgetts_pacer
        return edgetts_pacer.pacer.snapshot()
    except Exception as exc:
        logger.debug('EdgeTTS metrics: pacer snapshot failed: %s', exc)
        return {}


def _emit(record, include_pacing=True):
    """Persist a record. Any failure is swallowed (debug log only)."""
    try:
        _append_jsonl(get_runs_path(), record)
    except Exception as exc:
        logger.debug('EdgeTTS metrics: could not append run log: %s', exc)
    if not _summary_logging:
        return
    try:
        _write_summary(record, include_pacing=include_pacing)
    except Exception as exc:
        logger.debug('EdgeTTS metrics: could not write run summary: %s', exc)


def _append_jsonl(path, record):
    line = json.dumps(record, ensure_ascii=False, sort_keys=True)
    with _FILE_LOCK:
        directory = os.path.dirname(path)
        if directory and not os.path.isdir(directory):
            os.makedirs(directory, exist_ok=True)
        lines = []
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as handle:
                lines = handle.read().splitlines()
        lines = [existing for existing in lines if existing.strip()]
        lines.append(line)
        if len(lines) > MAX_RUN_LINES:
            lines = lines[-MAX_RUN_LINES:]
        payload = '\n'.join(lines) + '\n'
        if len(payload.encode('utf-8')) > MAX_RUN_FILE_BYTES:
            kept = []
            size = 0
            for candidate in reversed(lines):
                cost = len((candidate + '\n').encode('utf-8'))
                if kept and size + cost > MAX_RUN_FILE_BYTES:
                    break
                kept.append(candidate)
                size += cost
            kept.reverse()
            payload = ('\n'.join(kept) + '\n') if kept else ''
        tmp_path = '{0}.{1}.tmp'.format(path, os.getpid())
        with open(tmp_path, 'w', encoding='utf-8') as handle:
            handle.write(payload)
        os.replace(tmp_path, path)


def _write_summary(record, include_pacing=True):
    from . import service_logger

    buckets = []
    for bucket in ('timeout', 'no_audio', 'closed_before_audio', 'incomplete_audio',
                   'auth_403', 'rate_limited', 'connectivity', 'preflight_failed', 'other'):
        count = record.get(bucket, 0)
        if count:
            buckets.append('{0}={1}'.format(bucket, count))
    texts_total = record.get('texts_total') or record.get('unique_tasks') or 0
    texts_ok = record.get('texts_ok') or 0
    details = {
        'Texts': '{0}/{1} with audio'.format(texts_ok, texts_total),
        'Attempts': '{0} (ok {1}, failed {2}, retried {3}{4})'.format(
            record['attempts'], record['ok'], record['attempts_failed'],
            record['retries'],
            '; ' + ', '.join(buckets) if buckets else ''),
        'Latency': 'p50={0}ms p95={1}ms max={2}ms'.format(
            record['p50_ms'], record['p95_ms'], record['max_ms']),
        'Concurrency': 'cap={0} requested={1} max={2}'.format(
            record['cap'], record['requested_workers'], record['max_concurrency']),
        'Retries': record['retries'],
    }
    # A run that never paced must not print a pacing line: with the option
    # off (the shipped default) the fields are 0/None, and a standalone call
    # has no batch-level pacing at all.
    if include_pacing and (record.get('pacer_waits', 0) > 0
                           or record.get('pacer_rate') is not None):
        details['Pacing'] = 'rate={0} waits={1} ({2}s) send={3}/s'.format(
            record.get('pacer_rate'), record.get('pacer_waits', 0),
            record.get('pacer_wait_s', 0.0), record.get('send_rate', 0.0))
    details['Unique tasks'] = '{0} (cache hits {1})'.format(
        record['unique_tasks'], record['cache_hits'])
    details['Wall'] = '{0}s'.format(record.get('wall_s', 0.0))
    service_logger.write_log('edgetts', 'runtime', 'OK', 'Run summary', details)
