"""RequestPacer: token bucket + AIMD, and its promise not to slow a clean run."""

import pytest

from superfreetts_addon.audio.edgetts_pacer import (
    MAX_RATE,
    MIN_RATE,
    RequestPacer,
)


class FakeClock(object):
    def __init__(self, start=1000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def _pacer(tasks=100, burst=3.0):
    clock = FakeClock()
    pacer = RequestPacer(clock=clock)
    pacer.reset(unique_tasks=tasks, burst=burst)
    return pacer, clock


def test_no_rate_limit_never_waits():
    pacer, clock = _pacer()

    assert [pacer.reserve() for _ in range(100)] == [0.0] * 100
    assert pacer.snapshot()['waits'] == 0
    assert pacer.snapshot()['rate'] is None


def test_first_429_sets_rate_below_observed():
    pacer, clock = _pacer()
    # Five sends at 3.4 requests/s: the rate the server just rejected.
    for _ in range(5):
        assert pacer.reserve() == 0.0
        pacer.note('ok')
        clock.advance(1.0 / 3.4)

    pacer.note('rate_limited')

    assert pacer.snapshot()['rate'] == pytest.approx(3.4 * 0.85, abs=0.02)


def test_each_429_drops_rate_multiplicatively():
    pacer, _clock = _pacer()
    pacer.note('rate_limited')
    first = pacer.snapshot()['rate']
    pacer.note('rate_limited')
    second = pacer.snapshot()['rate']
    pacer.note('rate_limited')
    third = pacer.snapshot()['rate']

    assert first > second > third
    assert second == pytest.approx(first * 0.75)
    for _ in range(50):
        pacer.note('rate_limited')
    assert pacer.snapshot()['rate'] == MIN_RATE


def test_rate_recovers_after_20_ok():
    pacer, _clock = _pacer()
    pacer.note('rate_limited')
    start = pacer.snapshot()['rate']

    for _ in range(19):
        pacer.note('ok')
    assert pacer.snapshot()['rate'] == start

    pacer.note('ok')
    assert pacer.snapshot()['rate'] == pytest.approx(start + 0.05)

    # Many more successes never push the rate past MAX_RATE: pacing switches
    # itself off instead.
    for _ in range(20 * 60):
        pacer.note('ok')
    rate = pacer.snapshot()['rate']
    assert rate is None or rate <= MAX_RATE


def test_reserve_spaces_sends_after_the_burst():
    pacer, _clock = _pacer(burst=3.0)
    # The state a 429 leaves behind: two requests per second, three tokens.
    pacer._rate = 2.0

    assert pacer.reserve() == 0.0
    assert pacer.reserve() == 0.0
    assert pacer.reserve() == 0.0
    assert pacer.reserve() == pytest.approx(0.5)
    assert pacer.snapshot()['waits'] == 1


def test_small_batch_is_never_paced():
    pacer, _clock = _pacer(tasks=6)
    pacer.note('rate_limited')

    assert [pacer.reserve() for _ in range(50)] == [0.0] * 50
    assert pacer.snapshot() == {
        'enabled': False, 'rate': None, 'waits': 0, 'wait_s': 0.0, 'rate_limited': 0,
    }


def test_reset_clears_state_between_batches():
    pacer, _clock = _pacer()
    pacer._rate = 1.0
    pacer.reserve()
    pacer.reserve()
    pacer.reserve()
    pacer.reserve()
    pacer.note('rate_limited')
    assert pacer.snapshot()['waits'] >= 1

    pacer.reset(unique_tasks=50, burst=3.0)

    assert pacer.snapshot() == {
        'enabled': True, 'rate': None, 'waits': 0, 'wait_s': 0.0, 'rate_limited': 0,
    }


def test_snapshot_reports_waits_and_rate():
    pacer, _clock = _pacer(burst=1.0)
    pacer._rate = 2.0
    pacer.reserve()
    delay = pacer.reserve()
    pacer.note('rate_limited')

    snapshot = pacer.snapshot()
    assert snapshot['enabled'] is True
    assert snapshot['rate'] == pytest.approx(2.0 * 0.75)
    assert snapshot['waits'] == 1
    assert snapshot['wait_s'] == pytest.approx(round(delay, 3), abs=0.002)
    assert snapshot['rate_limited'] == 1


DISABLED = {'enabled': False, 'rate': None, 'waits': 0, 'wait_s': 0.0, 'rate_limited': 0}


def test_batch_end_resets_the_pacer_after_the_record_is_composed(monkeypatch):
    """The run record needs the batch's pacing numbers; the next call must not."""
    from types import SimpleNamespace

    from superfreetts_addon.batch import batch_orchestrator
    from superfreetts_addon import edgetts_metrics
    from superfreetts_addon.audio import edgetts_pacer

    hypertts = SimpleNamespace(
        anki_utils=SimpleNamespace(get_note_by_id=lambda note_id: None),
        service_manager=None,
        text_processing_cache=None,
        get_ui_language=lambda: 'en',
        _update_note_with_audio=lambda note, *args, **kwargs: None,
    )
    orchestrator = batch_orchestrator.BatchOrchestrator(hypertts)
    status = SimpleNamespace(
        must_continue=True,
        set_phase=lambda phase: None,
        set_status_message=lambda message: None,
    )

    def paced_batch(tasks, dedup_map, batch_status, checkpoint, metrics_run):
        # Stand-in for the chunks: a real paced batch leaves exactly this state.
        edgetts_pacer.pacer.reset(unique_tasks=40, burst=3.0)
        edgetts_pacer.pacer._rate = 0.8
        return {}

    monkeypatch.setattr(orchestrator, '_execute_unique_tasks_unified_inner', paced_batch)

    seen = {}
    real_finish_batch = edgetts_metrics.finish_batch

    def finish_batch(handle=None, **kwargs):
        seen['snapshot'] = edgetts_pacer.pacer.snapshot()
        return real_finish_batch(handle, **kwargs)

    monkeypatch.setattr(batch_orchestrator.edgetts_metrics, 'finish_batch', finish_batch)

    orchestrator._execute_unique_tasks_unified([], {}, status)

    # Composed first: the record still saw this batch's rate.
    assert seen['snapshot']['enabled'] is True
    assert seen['snapshot']['rate'] == 0.8
    # Cleared after: nothing survives into the next call.
    assert edgetts_pacer.pacer.snapshot() == DISABLED
