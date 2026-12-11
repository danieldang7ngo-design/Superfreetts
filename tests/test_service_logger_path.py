"""Service logger paths: logs belong to the addon root, not to the package.

The package directory is replaced on update, so anything written inside it is
history the user loses.  These tests pin the location and the one-time,
copy-not-move migration of the pre-update logs.
"""

import os

from superfreetts_addon import service_logger


def test_log_dir_is_the_addon_root_user_files():
    addon_root = os.path.dirname(os.path.dirname(os.path.abspath(service_logger.__file__)))
    assert service_logger.LOG_DIR == os.path.join(addon_root, 'user_files', 'log')
    package_dir = os.path.dirname(os.path.abspath(service_logger.__file__))
    assert not service_logger.LOG_DIR.startswith(package_dir + os.sep)


def test_write_log_writes_next_to_usage_log(monkeypatch, tmp_path):
    monkeypatch.setattr(service_logger, 'LOG_DIR', str(tmp_path))
    monkeypatch.setattr(service_logger, '_legacy_migrated', True)

    service_logger.write_log('edgetts', 'runtime', 'OK', 'x', {'a': 1})

    path = tmp_path / 'edgetts_runtime.log'
    text = path.read_text(encoding='utf-8')
    assert '[OK] x' in text
    assert 'a: 1' in text


def test_legacy_logs_are_copied_not_deleted(monkeypatch, tmp_path):
    legacy = tmp_path / 'legacy' / 'log'
    legacy.mkdir(parents=True)
    (legacy / 'edgetts_runtime.log').write_text('[INFO] old\n', encoding='utf-8')
    target = tmp_path / 'new' / 'log'

    monkeypatch.setattr(service_logger, '_LEGACY_LOG_DIR', str(legacy))
    monkeypatch.setattr(service_logger, 'LOG_DIR', str(target))
    monkeypatch.setattr(service_logger, '_legacy_migrated', False)

    service_logger._ensure_log_dir()

    assert (target / 'edgetts_runtime.log').read_text(encoding='utf-8') == '[INFO] old\n'
    assert (legacy / 'edgetts_runtime.log').exists()      # copy, never move


def test_failed_migration_is_warned_and_retried(monkeypatch, tmp_path):
    from unittest.mock import MagicMock

    legacy = tmp_path / 'legacy' / 'log'
    legacy.mkdir(parents=True)
    (legacy / 'edgetts_runtime.log').write_text('[INFO] old\n', encoding='utf-8')
    target = tmp_path / 'new' / 'log'

    monkeypatch.setattr(service_logger, '_LEGACY_LOG_DIR', str(legacy))
    monkeypatch.setattr(service_logger, 'LOG_DIR', str(target))
    monkeypatch.setattr(service_logger, '_legacy_migrated', False)
    fake_logger = MagicMock()
    monkeypatch.setattr(service_logger, 'logger', fake_logger)

    real_copy2 = service_logger.shutil.copy2

    def boom(*args, **kwargs):
        raise OSError('disk full')

    monkeypatch.setattr(service_logger.shutil, 'copy2', boom)

    service_logger._ensure_log_dir()

    # Not marked done, and the failure was surfaced at WARNING, not DEBUG.
    assert service_logger._legacy_migrated is False
    assert fake_logger.warning.called
    assert not fake_logger.debug.called
    assert not (target / 'edgetts_runtime.log').exists()

    # The next write retries and succeeds.
    monkeypatch.setattr(service_logger.shutil, 'copy2', real_copy2)
    service_logger._ensure_log_dir()

    assert service_logger._legacy_migrated is True
    assert (target / 'edgetts_runtime.log').read_text(encoding='utf-8') == '[INFO] old\n'
