"""Regression: the batch progress bar must move while a batch is running.

``BatchProgressWidget.update_progress()`` used to update only the percentage
label, so ``QProgressBar`` stayed at whatever ``reset()`` left it (0) and
jumped straight to 100 in ``set_completed()``.  Users saw the counter climb
while the bar sat still ("thanh tien trinh khong chay, chi so van chay").

The test drives the real ``update_progress()``/``_refresh_time_labels()`` code
path on a bare widget (no Qt ``__init__``), with only the widgets it touches
replaced by mocks.
"""

import os
import sys
from datetime import datetime, timedelta
from unittest.mock import MagicMock

from tests import mock_anki

mock_anki.mock_all()

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)
sys.path.insert(0, os.path.join(REPO_ROOT, "external"))

from superfreetts_addon.batch import batch_progress_ui


def make_bare_widget(lang="en"):
    """Build a widget without Qt __init__; only the fields the logic touches."""
    widget = batch_progress_ui.BatchProgressWidget.__new__(batch_progress_ui.BatchProgressWidget)
    widget.cancel_callback = None
    widget.lang = lang
    widget.current_phase = batch_progress_ui.BatchProgressPhase.GENERATING
    widget.start_time = None
    widget.completed_count = 0
    widget.total_count = 0
    widget.phase_start_times = {}
    widget.last_progress_at = None
    widget.chunk_wait_threshold_seconds = 3
    for name in (
        "elapsed_label",
        "eta_label",
        "speed_label",
        "progress_label",
        "chunk_label",
        "current_phase_label",
        "progress_bar",
    ):
        setattr(widget, name, MagicMock())
    return widget


def _bar_values_for_one_run(widget, start, steps):
    """Run one update_progress call per step; return the single setValue arg of each."""
    values = []
    for completed, total in steps:
        widget.progress_bar.setValue.reset_mock()
        widget.update_progress(completed, total, start)
        # Exactly one write per update: the bar moves forward, it is not
        # reset-then-set in two calls.
        assert widget.progress_bar.setValue.call_count == 1
        (value,), kwargs = widget.progress_bar.setValue.call_args
        assert kwargs == {}
        values.append(value)
    return values


def test_update_progress_advances_the_progress_bar_value():
    widget = make_bare_widget()
    start = datetime.now() - timedelta(seconds=30)

    values = _bar_values_for_one_run(widget, start, [(0, 10), (5, 10), (10, 10)])

    assert values == [0, 50, 100]


def test_progress_bar_and_label_stay_in_step():
    widget = make_bare_widget()
    start = datetime.now() - timedelta(seconds=30)

    widget.update_progress(5, 10, start)

    widget.progress_bar.setValue.assert_called_once_with(50)
    assert widget.progress_label.setText.call_args[0][0] == "50% (5/10)"

    widget.update_progress(10, 10, start)

    widget.progress_bar.setValue.assert_called_with(100)
    assert widget.progress_label.setText.call_args[0][0] == "100% (10/10)"
