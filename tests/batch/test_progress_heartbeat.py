"""Tests for the batch progress heartbeat (slow-chunk hint + ticking elapsed time)."""

import os
import sys
from datetime import datetime, timedelta
from unittest.mock import MagicMock

from tests import mock_anki

mock_anki.mock_all()

addon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, addon_dir)
sys.path.insert(0, os.path.join(addon_dir, "external"))

from superfreetts_addon.batch import batch_progress_ui
from superfreetts_addon.batch import component_batch_preview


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
    widget.phase_labels = {
        phase: MagicMock()
        for phase in (
            batch_progress_ui.BatchProgressPhase.LOADING,
            batch_progress_ui.BatchProgressPhase.PREPARING,
            batch_progress_ui.BatchProgressPhase.DEDUPLICATING,
            batch_progress_ui.BatchProgressPhase.GENERATING,
            batch_progress_ui.BatchProgressPhase.SAVING,
        )
    }
    return widget


def test_phase_display_text_is_localised():
    assert batch_progress_ui.phase_display_text(batch_progress_ui.BatchProgressPhase.GENERATING, "en") == "Generating Audio"
    assert batch_progress_ui.phase_display_text(batch_progress_ui.BatchProgressPhase.GENERATING, "vi") == "Đang tạo âm thanh"


def test_phase_display_text_unknown_phase_falls_through():
    assert batch_progress_ui.phase_display_text("Some Custom Phase", "vi") == "Some Custom Phase"


def test_update_progress_records_progress_timestamp_and_counts():
    widget = make_bare_widget()
    start = datetime.now() - timedelta(seconds=40)
    widget.update_progress(2, 10, start, total_notes=12)

    assert widget.last_progress_at is not None
    assert widget.progress_label.setText.call_args[0][0] == "20% (2/10 unique • 12 notes)"
    elapsed_text = widget.elapsed_label.setText.call_args[0][0]
    assert elapsed_text.startswith("Elapsed: ")
    seconds = int(elapsed_text.split(": ")[1].rstrip("s"))
    assert 39 <= seconds <= 41


def test_update_progress_uses_vietnamese_labels():
    widget = make_bare_widget(lang="vi")
    widget.update_progress(1, 4, datetime.now() - timedelta(seconds=10))
    assert widget.elapsed_label.setText.call_args[0][0].startswith("Đã trôi qua: ")
    assert "thẻ/phút" in widget.speed_label.setText.call_args[0][0]


def test_refresh_stats_shows_chunk_hint_after_threshold():
    widget = make_bare_widget()
    widget.start_time = datetime.now() - timedelta(seconds=60)
    widget.completed_count = 1
    widget.total_count = 5
    widget.last_progress_at = datetime.now() - timedelta(seconds=12)

    widget.refresh_stats()

    assert widget.chunk_label.setVisible.call_args[0][0] is True
    hint = widget.chunk_label.setText.call_args[0][0]
    assert hint.startswith("Still generating current chunk · ")
    hint_seconds = int(hint.split("· ")[1].rstrip("s"))
    assert 11 <= hint_seconds <= 13


def test_refresh_stats_hides_chunk_hint_when_progress_is_fresh():
    widget = make_bare_widget()
    widget.start_time = datetime.now() - timedelta(seconds=60)
    widget.completed_count = 1
    widget.total_count = 5
    widget.last_progress_at = datetime.now()

    widget.refresh_stats()

    assert widget.chunk_label.setVisible.call_args[0][0] is False


def test_refresh_stats_hides_chunk_hint_when_nothing_pending():
    widget = make_bare_widget()
    widget.start_time = datetime.now() - timedelta(seconds=60)
    widget.completed_count = 5
    widget.total_count = 5
    widget.last_progress_at = datetime.now() - timedelta(seconds=30)

    widget.refresh_stats()

    assert widget.chunk_label.setVisible.call_args[0][0] is False


def test_refresh_stats_noop_after_completion():
    widget = make_bare_widget()
    widget.start_time = datetime.now() - timedelta(seconds=30)
    widget.current_phase = batch_progress_ui.BatchProgressPhase.COMPLETED
    widget.elapsed_label.setText.reset_mock()
    widget.chunk_label.setVisible.reset_mock()

    widget.refresh_stats()

    assert widget.elapsed_label.setText.call_count == 0
    assert widget.chunk_label.setVisible.call_count == 0


def test_refresh_stats_noop_before_start():
    widget = make_bare_widget()
    widget.refresh_stats()
    assert widget.elapsed_label.setText.call_count == 0


def test_reset_clears_heartbeat_state():
    widget = make_bare_widget()
    widget.update_progress(3, 10, datetime.now() - timedelta(seconds=20))
    widget.reset()

    assert widget.last_progress_at is None
    assert widget.completed_count == 0
    assert widget.progress_label.setText.call_args[0][0] == "0%"
    assert widget.chunk_label.setVisible.call_args[0][0] is False
    assert widget.elapsed_label.setText.call_args[0][0] == "Elapsed: 0s"


def test_format_duration_units():
    widget = make_bare_widget()
    assert widget._format_duration(timedelta(seconds=5)) == "5s"
    assert widget._format_duration(timedelta(minutes=2, seconds=3)) == "2m 3s"
    assert widget._format_duration(timedelta(hours=1, minutes=2, seconds=3)) == "1h 2m 3s"


def _bare_preview():
    preview = component_batch_preview.BatchPreview.__new__(component_batch_preview.BatchPreview)
    preview.enhanced_progress_widget = make_bare_widget()
    preview.progress_heartbeat_timer = MagicMock()
    return preview


def test_heartbeat_refreshes_running_widget_keeps_timer():
    preview = _bare_preview()
    preview.enhanced_progress_widget.start_time = datetime.now() - timedelta(seconds=5)

    preview._refresh_progress_heartbeat()

    preview.progress_heartbeat_timer.stop.assert_not_called()
    assert preview.enhanced_progress_widget.elapsed_label.setText.call_count == 1


def test_heartbeat_stops_timer_once_completed():
    preview = _bare_preview()
    preview.enhanced_progress_widget.current_phase = batch_progress_ui.BatchProgressPhase.COMPLETED

    preview._refresh_progress_heartbeat()

    preview.progress_heartbeat_timer.stop.assert_called_once()


def test_heartbeat_without_widget_is_safe():
    preview = component_batch_preview.BatchPreview.__new__(component_batch_preview.BatchPreview)
    preview.progress_heartbeat_timer = MagicMock()
    preview._refresh_progress_heartbeat()
    preview.progress_heartbeat_timer.stop.assert_not_called()


def test_heartbeat_start_and_stop_guard_missing_timer():
    preview = component_batch_preview.BatchPreview.__new__(component_batch_preview.BatchPreview)
    preview._start_progress_heartbeat()
    preview._stop_progress_heartbeat()

    preview.progress_heartbeat_timer = MagicMock()
    preview._start_progress_heartbeat()
    preview._stop_progress_heartbeat()
    preview.progress_heartbeat_timer.start.assert_called_once()
    preview.progress_heartbeat_timer.stop.assert_called_once()
