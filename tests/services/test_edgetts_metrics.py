"""EdgeTTS run metrics: JSONL persistence, thread safety, never raising.

The metrics module is instrumentation only, so the bars are:
* what it writes parses and carries the fields a post-mortem needs;
* two threads writing at once cannot corrupt the file;
* a broken path (or any other failure) is swallowed, never raised into TTS;
* the statistics it reports are the statistics asked for.
"""

import json
import threading

import pytest

from superfreetts_addon import edgetts_metrics
from superfreetts_addon.audio import edgetts_pacer


@pytest.fixture(autouse=True)
def isolated_runs(tmp_path):
    edgetts_metrics.reset()
    edgetts_metrics.set_runs_path(str(tmp_path / 'edgetts_runs.jsonl'))
    edgetts_metrics.set_summary_logging(False)   # never append to a real user log
    edgetts_pacer.pacer.reset()                  # process-wide pacer
    yield
    edgetts_pacer.pacer.reset()
    edgetts_metrics.reset()
    edgetts_metrics.set_runs_path(None)
    edgetts_metrics.set_summary_logging(True)


def _capture_summaries(monkeypatch):
    """Replace the runtime-log writer and return the list of detail dicts."""
    from superfreetts_addon import service_logger

    calls = []
    monkeypatch.setattr(
        service_logger, 'write_log',
        lambda service, log_type, level, message, details=None:
            calls.append((service, log_type, level, message, details)),
    )
    return calls


def _read_lines(path):
    with open(path, 'r', encoding='utf-8') as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _run_one_batch(chars, attempts=(('ok', 1.0),), cache_hits=0):
    batch = edgetts_metrics.start_batch(unique_tasks=1, note_count=1)
    call = edgetts_metrics.start_call(cap=3, text_count=1, char_count=chars)
    for index, (outcome, duration) in enumerate(attempts, start=1):
        edgetts_metrics.record_attempt(call, outcome, duration, attempt=index)
    edgetts_metrics.finish_call(call)
    if cache_hits:
        edgetts_metrics.note_cache_hits(cache_hits)
    return edgetts_metrics.finish_batch(batch)


def test_percentile_is_nearest_rank_on_known_arrays():
    assert edgetts_metrics.percentile([], 50) is None
    assert edgetts_metrics.percentile([10, 20, 30, 40], 50) == 20
    assert edgetts_metrics.percentile([10, 20, 30, 40], 95) == 40
    assert edgetts_metrics.percentile([1, 2, 3, 4, 5], 50) == 3
    assert edgetts_metrics.percentile(list(range(1, 101)), 50) == 50
    assert edgetts_metrics.percentile(list(range(1, 101)), 95) == 95
    assert edgetts_metrics.percentile([7], 100) == 7


def test_max_overlap_counts_peak_concurrency():
    assert edgetts_metrics.max_overlap([]) == 0
    assert edgetts_metrics.max_overlap([(0.0, 1.0)]) == 1
    # Three requests, two of them in flight at the same time.
    assert edgetts_metrics.max_overlap([(0.0, 2.0), (1.0, 3.0), (2.0, 4.0)]) == 2
    assert edgetts_metrics.max_overlap([(0.0, 1.0), (1.0, 2.0), (2.0, 3.0)]) == 1


def test_finish_batch_writes_one_parseable_line_with_every_field(tmp_path):
    record = _run_one_batch(
        chars=42,
        attempts=(('ok', 1.5), ('rate_limited', 0.5), ('ok', 2.0)),
        cache_hits=2,
    )
    assert record is not None

    rows = _read_lines(tmp_path / 'edgetts_runs.jsonl')
    assert len(rows) == 1
    row = rows[0]

    expected = {
        'ts', 'cap', 'calls', 'schema', 'attempts', 'ok', 'timeout', 'no_audio',
        'closed_before_audio', 'incomplete_audio', 'auth_403', 'rate_limited',
        'connectivity', 'other', 'retries', 'chars', 'audio_bytes',
        'max_concurrency', 'p50_ms', 'p95_ms', 'max_ms', 'attempts_failed',
        'unique_tasks', 'texts_total', 'texts_ok', 'texts_failed', 'requested_workers',
        'cache_hits',
        'wall_s', 'preflight_failed',
    }
    assert expected.issubset(set(row))
    assert row['cap'] == 3
    assert row['attempts'] == 3
    assert row['ok'] == 2
    assert row['rate_limited'] == 1
    assert row['retries'] == 2          # attempts 2 and 3
    assert row['chars'] == 42
    assert row['unique_tasks'] == 1
    assert row['cache_hits'] == 2
    assert row['p50_ms'] == 1500.0
    assert row['p95_ms'] == 2000.0
    assert row['max_ms'] == 2000.0
    assert row['attempts_failed'] == 1
    assert isinstance(row['wall_s'], float)


def test_standalone_call_without_batch_still_writes_a_line(tmp_path):
    call = edgetts_metrics.start_call(cap=1, text_count=2, char_count=10)
    edgetts_metrics.record_attempt(call, 'ok', 0.25, attempt=1, audio_bytes=99)
    edgetts_metrics.finish_call(call)

    rows = _read_lines(tmp_path / 'edgetts_runs.jsonl')
    assert len(rows) == 1
    assert rows[0]['attempts'] == 1
    assert rows[0]['audio_bytes'] == 99
    assert rows[0]['unique_tasks'] == 2


def test_two_threads_write_concurrently_without_corrupting_the_file(tmp_path):
    path = tmp_path / 'edgetts_runs.jsonl'
    start = threading.Barrier(2)
    errors = []

    def writer(worker):
        try:
            start.wait(timeout=10)
            for index in range(25):
                _run_one_batch(chars=worker * 100 + index)
        except Exception as exc:  # pragma: no cover - failure detail
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(worker,)) for worker in (1, 2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert errors == []
    rows = _read_lines(path)             # every line must be valid JSON
    assert len(rows) == edgetts_metrics.MAX_RUN_LINES
    assert all(row['attempts'] == 1 for row in rows)


def test_run_log_keeps_only_the_last_50_lines(tmp_path):
    for chars in range(55):
        _run_one_batch(chars=chars)

    rows = _read_lines(tmp_path / 'edgetts_runs.jsonl')
    assert len(rows) == 50
    assert rows[-1]['chars'] == 54
    assert rows[0]['chars'] == 5


def test_write_errors_never_raise(tmp_path):
    # A directory where the log file should be: every open() call fails.
    edgetts_metrics.set_runs_path(str(tmp_path))

    batch = edgetts_metrics.start_batch(unique_tasks=1)
    call = edgetts_metrics.start_call(cap=3, text_count=1, char_count=5)
    edgetts_metrics.record_attempt(call, 'ok', 0.1, attempt=1)
    edgetts_metrics.finish_call(call)
    assert edgetts_metrics.finish_batch(batch) is not None

    # And the standalone path too.
    call = edgetts_metrics.start_call(cap=1, text_count=1, char_count=1)
    edgetts_metrics.record_attempt(call, 'timeout', 0.1, attempt=1)
    assert edgetts_metrics.finish_call(call) is not None


def test_audio_count_survives_into_the_batch_record(tmp_path):
    batch = edgetts_metrics.start_batch(unique_tasks=2)
    call = edgetts_metrics.start_call(cap=3, text_count=2, char_count=20)
    edgetts_metrics.record_attempt(call, 'rate_limited', 0.4, attempt=1)
    edgetts_metrics.record_attempt(call, 'ok', 1.0, attempt=2)
    edgetts_metrics.finish_call(call, audio_count=2)
    edgetts_metrics.finish_batch(batch)

    row = _read_lines(tmp_path / 'edgetts_runs.jsonl')[0]
    assert row['attempts'] == 2
    assert row['ok'] == 1
    assert row['retries'] == 1
    assert row['texts_ok'] == 2
    assert row['texts_total'] == 2
    assert row['texts_failed'] == 0


def test_final_failures_are_reported_separately_from_attempt_failures(tmp_path):
    batch = edgetts_metrics.start_batch(unique_tasks=2, note_count=2)
    call = edgetts_metrics.start_call(cap=3, text_count=2, char_count=20)
    # Text 1: two 429s, then audio.  Text 2: two 429s, then given up.
    edgetts_metrics.record_attempt(call, 'rate_limited', 0.4, attempt=1)
    edgetts_metrics.record_attempt(call, 'rate_limited', 0.4, attempt=2)
    edgetts_metrics.record_attempt(call, 'ok', 1.0, attempt=3)
    edgetts_metrics.record_attempt(call, 'rate_limited', 0.4, attempt=1)
    edgetts_metrics.record_attempt(call, 'rate_limited', 0.4, attempt=2)
    edgetts_metrics.finish_call(call, audio_count=1)
    edgetts_metrics.finish_batch(batch)

    row = _read_lines(tmp_path / 'edgetts_runs.jsonl')[0]
    assert row['schema'] == 2
    assert row['attempts'] == 5          # every try, not every text
    assert row['attempts_failed'] == 4   # of 5 attempts, four did not return audio
    assert row['texts_total'] == 2
    assert row['texts_ok'] == 1
    assert row['texts_failed'] == 1      # only the text that never got audio


def test_batch_without_engine_calls_writes_nothing(tmp_path):
    batch = edgetts_metrics.start_batch(unique_tasks=3)
    edgetts_metrics.note_cache_hits(3)
    record = edgetts_metrics.finish_batch(batch)

    assert record is not None
    assert record['attempts'] == 0
    assert record['cache_hits'] == 3
    assert not (tmp_path / 'edgetts_runs.jsonl').exists()


def test_broken_handles_are_ignored():
    edgetts_metrics.record_attempt(None, 'ok', 1.0)
    assert edgetts_metrics.finish_call(None) is None
    assert edgetts_metrics.start_call(cap=None, text_count=None, char_count=None) is not None
    assert edgetts_metrics.finish_batch(None) is None


def test_unknown_outcome_falls_into_the_other_bucket(tmp_path):
    _run_one_batch(chars=1, attempts=(('not-a-bucket', 0.2),))
    row = _read_lines(tmp_path / 'edgetts_runs.jsonl')[0]
    assert row['other'] == 1
    assert row['ok'] == 0


def test_requested_and_effective_cap_are_both_recorded(tmp_path):
    batch = edgetts_metrics.start_batch(unique_tasks=1)
    call = edgetts_metrics.start_call(cap=3, requested=12, text_count=1, char_count=5)
    edgetts_metrics.record_attempt(call, 'ok', 0.2, attempt=1)
    edgetts_metrics.finish_call(call, audio_count=1)
    edgetts_metrics.finish_batch(batch)

    row = _read_lines(tmp_path / 'edgetts_runs.jsonl')[0]
    assert row['cap'] == 3               # effective: min(EDGETTS_MAX_WORKERS, requested)
    assert row['requested_workers'] == 12


def test_preflight_failure_is_counted_in_its_own_bucket(tmp_path):
    call = edgetts_metrics.start_call(cap=3, requested=3, text_count=2, char_count=10)
    edgetts_metrics.finish_call(
        call, skipped_texts=2, skip_reason='preflight', audio_count=0,
        skipped_bucket='preflight_failed',
    )

    row = _read_lines(tmp_path / 'edgetts_runs.jsonl')[0]
    assert row['attempts'] == 2
    assert row['preflight_failed'] == 2
    assert row['ok'] == 0
    assert row['skip_reason'] == 'preflight'


def test_incomplete_audio_and_closed_before_audio_are_separate_buckets(tmp_path):
    batch = edgetts_metrics.start_batch(unique_tasks=2)
    call = edgetts_metrics.start_call(cap=3, text_count=2, char_count=20)
    edgetts_metrics.record_attempt(call, 'incomplete_audio', 1.0, attempt=1, close_code=1006)
    edgetts_metrics.record_attempt(call, 'closed_before_audio', 0.5, attempt=1, close_code=1006)
    edgetts_metrics.finish_call(call, audio_count=0)
    edgetts_metrics.finish_batch(batch)

    row = _read_lines(tmp_path / 'edgetts_runs.jsonl')[0]
    assert row['incomplete_audio'] == 1
    assert row['closed_before_audio'] == 1
    assert row['close_codes'] == {'1006': 2}


def test_set_batch_totals_scopes_the_run_to_one_engine(tmp_path):
    batch = edgetts_metrics.start_batch(unique_tasks=10, note_count=12)
    edgetts_metrics.set_batch_totals(batch, unique_tasks=4, note_count=5, cache_hits=2)
    call = edgetts_metrics.start_call(cap=3, text_count=4, char_count=40)
    edgetts_metrics.record_attempt(call, 'ok', 1.0, attempt=1, audio_bytes=100)
    edgetts_metrics.finish_call(call, audio_count=4)
    edgetts_metrics.finish_batch(batch)

    row = _read_lines(tmp_path / 'edgetts_runs.jsonl')[0]
    assert row['unique_tasks'] == 4
    assert row['notes'] == 5
    assert row['cache_hits'] == 2


class WSServerHandshakeError(Exception):
    """Same class name the bench classifier keys on; status drives the bucket."""

    def __init__(self, status=500):
        Exception.__init__(self, 'HTTP {}'.format(status))
        self.status = status


def _load_bench_module():
    import importlib.util
    import os

    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(repo_root, 'scripts', 'bench_edgetts_throughput.py')
    spec = importlib.util.spec_from_file_location('bench_edgetts_throughput_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bench_classifier_reports_truncation_not_no_audio():
    from edge_tts.exceptions import NoAudioReceived

    bench = _load_bench_module()

    truncated = NoAudioReceived(
        'Audio was received but the turn never ended (64 bytes before close)')
    setattr(truncated, 'audio_bytes', 64)
    setattr(truncated, 'code', 1006)
    assert bench.classify(truncated) == ('incomplete_audio', 1006)

    zero_bytes = NoAudioReceived(
        'Audio was received but the turn never ended (0 bytes before close)')
    assert bench.classify(zero_bytes) == ('closed_before_audio', None)

    assert bench.classify(NoAudioReceived('No audio was received.')) == ('no_audio', None)


def test_bench_classifier_does_not_treat_every_handshake_error_as_auth():
    bench = _load_bench_module()

    assert bench.classify(WSServerHandshakeError(status=500))[0] != 'auth_403'
    assert bench.classify(WSServerHandshakeError(status=500))[0] == 'other'
    assert bench.classify(WSServerHandshakeError(status=401))[0] == 'auth_403'
    assert bench.classify(WSServerHandshakeError(status=503))[0] == 'rate_limited'


# --- the summary's Pacing line may only claim real pacing ------------------

def test_summary_omits_pacing_when_the_run_never_paced(monkeypatch):
    calls = _capture_summaries(monkeypatch)
    edgetts_metrics.set_summary_logging(True)

    record = _run_one_batch(chars=7)

    assert record['pacer_waits'] == 0
    assert record['pacer_rate'] is None
    details = calls[0][4]
    assert 'Pacing' not in details
    assert details['Wall'].endswith('s')


def test_summary_reports_pacing_when_the_run_actually_waited(monkeypatch):
    calls = _capture_summaries(monkeypatch)
    edgetts_metrics.set_summary_logging(True)
    edgetts_pacer.pacer.reset(unique_tasks=40, burst=1.0)
    edgetts_pacer.pacer._rate = 0.8
    edgetts_pacer.pacer.reserve()
    edgetts_pacer.pacer.reserve()

    record = _run_one_batch(chars=7)

    assert record['pacer_waits'] == 1
    assert 'rate=0.8' in calls[0][4]['Pacing']


def test_standalone_call_summary_never_prints_pacing(monkeypatch):
    calls = _capture_summaries(monkeypatch)
    edgetts_metrics.set_summary_logging(True)
    edgetts_pacer.pacer.reset(unique_tasks=40, burst=1.0)
    edgetts_pacer.pacer.note('rate_limited')
    edgetts_pacer.pacer.reserve()
    edgetts_pacer.pacer.reserve()
    assert edgetts_pacer.pacer.snapshot()['waits'] == 1

    call = edgetts_metrics.start_call(cap=1, text_count=1, char_count=3)
    edgetts_metrics.record_attempt(call, 'ok', 0.1, attempt=1, audio_bytes=10)
    record = edgetts_metrics.finish_call(call, audio_count=1)

    assert record['pacer_waits'] == 1
    assert 'Pacing' not in calls[0][4]
