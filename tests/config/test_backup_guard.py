"""Recovery-drill tests for backup_guard (audit finding F09).

Covers the full suppress/restore cycle, the nested-count contract, the
post-crash heal path, and the failure paths that used to be unexercised.
"""

import os
import sys
from unittest.mock import MagicMock

import pytest

from tests import mock_anki

mock_anki.mock_all()

addon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, addon_dir)
sys.path.insert(0, os.path.join(addon_dir, "external"))

from superfreetts_addon.core import backup_guard


@pytest.fixture
def guard():
    mw = backup_guard.mw
    mw.reset_mock()
    mw.col = MagicMock()
    original = MagicMock(name="original_create_backup")
    mw.col.create_backup = original
    mw.pm = MagicMock()
    mw.pm.profile = {}
    mw.peroidic_backup_timer = MagicMock()
    mw.taskman = MagicMock()
    mw.create_backup_now = MagicMock(name="create_backup_now")

    backup_guard._active_count = 0
    backup_guard._original_create_backup = None
    backup_guard._backup_timer_handle = None

    yield backup_guard, mw, original

    backup_guard._active_count = 0
    backup_guard._original_create_backup = None
    backup_guard._backup_timer_handle = None


def test_disable_suppresses_backups_and_records_marker(guard):
    module, mw, original = guard

    module.disable_backups()

    assert mw.col.create_backup is not original
    # The no-op accepts the real method's keyword arguments and reports False.
    assert mw.col.create_backup(backup_folder="/tmp/x", force=True, wait_for_completion=True) is False
    assert mw.col.create_backup() is False
    mw.peroidic_backup_timer.stop.assert_called_once()
    assert mw.pm.profile[module.MARKER_KEY] is True
    mw.pm.save.assert_called_once()


def test_restore_puts_original_back_and_clears_marker(guard):
    module, mw, original = guard
    module.disable_backups()

    module.restore_backups(trigger_manual_backup=False)

    assert mw.col.create_backup is original
    assert module.MARKER_KEY not in mw.pm.profile
    mw.peroidic_backup_timer.start.assert_called_once_with(5 * 60 * 1000)
    mw.taskman.run_in_background.assert_not_called()


def test_restore_takes_safety_backup_on_normal_path(guard):
    module, mw, _ = guard
    module.disable_backups()

    module.restore_backups()

    mw.taskman.run_in_background.assert_called_once()
    args, _kwargs = mw.taskman.run_in_background.call_args
    assert args[0] is mw.create_backup_now
    assert callable(args[1])


def test_nested_disable_only_restores_after_last_release(guard):
    module, mw, original = guard
    module.disable_backups()
    module.disable_backups()
    assert module._active_count == 2

    module.restore_backups(trigger_manual_backup=False)
    assert module._active_count == 1
    assert mw.col.create_backup is not original
    assert mw.pm.profile[module.MARKER_KEY] is True
    mw.peroidic_backup_timer.start.assert_not_called()

    module.restore_backups(trigger_manual_backup=False)
    assert module._active_count == 0
    assert mw.col.create_backup is original


def test_restore_without_disable_is_a_noop(guard):
    module, mw, original = guard

    module.restore_backups()

    assert module._active_count == 0
    assert mw.col.create_backup is original
    mw.taskman.run_in_background.assert_not_called()
    mw.peroidic_backup_timer.start.assert_not_called()


def test_stale_marker_is_healed_on_profile_open(guard):
    module, mw, _ = guard
    mw.pm.profile[module.MARKER_KEY] = True
    module._active_count = 1
    module._original_create_backup = MagicMock()

    module.check_and_heal_stale_disable()

    assert module.MARKER_KEY not in mw.pm.profile
    assert module._active_count == 0
    assert module._original_create_backup is None
    mw.taskman.run_in_background.assert_called_once()
    assert mw.taskman.run_in_background.call_args[0][0] is mw.create_backup_now


def test_heal_without_marker_does_nothing(guard):
    module, mw, _ = guard

    module.check_and_heal_stale_disable()

    mw.taskman.run_in_background.assert_not_called()
    mw.pm.save.assert_not_called()


def test_restore_survives_failed_timer_restart(guard):
    module, mw, original = guard
    module.disable_backups()
    mw.peroidic_backup_timer.start.side_effect = RuntimeError("timer gone")

    module.restore_backups(trigger_manual_backup=False)

    assert mw.col.create_backup is original
    assert module.MARKER_KEY not in mw.pm.profile


def test_restore_survives_failed_manual_backup(guard):
    module, mw, original = guard
    module.disable_backups()
    mw.taskman.run_in_background.side_effect = RuntimeError("no task manager")

    module.restore_backups()

    assert mw.col.create_backup is original
    assert module.MARKER_KEY not in mw.pm.profile
