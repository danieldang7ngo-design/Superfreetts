"""Tests for the Piper setup flow (platform URL, download/extract, uninstall)."""

import os
import stat
import sys
from unittest.mock import MagicMock

import pytest

from tests import mock_anki

mock_anki.mock_all()

addon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, addon_dir)
sys.path.insert(0, os.path.join(addon_dir, "external"))

from superfreetts_addon import archive_utils
from superfreetts_addon.engines import component_piper_setup as cps
from superfreetts_addon import constants
from superfreetts_addon.core import downloader as downloader_module
from superfreetts_addon import engine_manager
from superfreetts_addon import service_logger


def test_get_piper_url_windows(monkeypatch):
    monkeypatch.setattr(cps.platform, "system", lambda: "Windows")
    monkeypatch.setattr(cps.platform, "machine", lambda: "AMD64")
    assert cps._get_piper_url() == cps.PIPER_ENGINE_URL_WINDOWS


@pytest.mark.parametrize("machine", ["x86_64", "AMD64"])
def test_get_piper_url_linux_x86_64(monkeypatch, machine):
    monkeypatch.setattr(cps.platform, "system", lambda: "Linux")
    monkeypatch.setattr(cps.platform, "machine", lambda: machine)
    assert cps._get_piper_url() == cps.PIPER_ENGINE_URL_LINUX_X86_64


def test_get_piper_url_rejects_unsupported_platform(monkeypatch):
    monkeypatch.setattr(cps.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(cps.platform, "machine", lambda: "arm64")
    with pytest.raises(RuntimeError) as info:
        cps._get_piper_url()
    assert "Unsupported platform" in str(info.value)


def bare_dialog():
    dialog = cps.PiperSetupDialog.__new__(cps.PiperSetupDialog)
    dialog.lang = "en"
    dialog.status_label = MagicMock()
    dialog.progress_bar = MagicMock()
    dialog.log_area = MagicMock()
    dialog.install_btn = MagicMock()
    dialog.uninstall_btn = MagicMock()
    dialog.manage_models_btn = MagicMock()
    dialog.setup_complete = MagicMock()
    dialog.setup_failed = MagicMock()
    return dialog


@pytest.fixture
def setup_env(monkeypatch, tmp_path):
    engine_dir = tmp_path / "piper_engine"
    models_dir = tmp_path / "piper_models"
    monkeypatch.setattr(constants, "PIPER_ENGINE_DIR", str(engine_dir))
    monkeypatch.setattr(constants, "PIPER_MODELS_DIR", str(models_dir))
    monkeypatch.setattr(cps.mw.taskman, "run_on_main", lambda fn: fn())
    monkeypatch.setattr(service_logger, "write_log", MagicMock())
    monkeypatch.setattr(engine_manager.EngineManager, "is_installed", classmethod(lambda cls: True))
    monkeypatch.setattr(engine_manager.EngineManager, "ensure_installed", MagicMock())
    return engine_dir, models_dir


class FakeDownloader:
    calls = []

    def __init__(self, url, path, progress_callback=None, expected_sha256=None, expected_size=None, **kwargs):
        self.path = path
        FakeDownloader.calls.append(
            {"url": url, "sha256": expected_sha256, "size": expected_size}
        )

    def start(self):
        with open(self.path, "wb") as handle:
            handle.write(b"archive-bytes")


def test_run_setup_skips_download_when_engine_present(setup_env, monkeypatch):
    engine_dir, _ = setup_env
    (engine_dir / "piper").mkdir(parents=True)
    (engine_dir / "piper" / "piper").write_bytes(b"bin")
    factory = MagicMock()
    monkeypatch.setattr(downloader_module, "TurboDownloader", factory)
    dialog = bare_dialog()

    dialog._run_setup()

    factory.assert_not_called()
    dialog.setup_complete.assert_called_once()
    dialog.setup_failed.assert_not_called()


def test_run_setup_downloads_extracts_and_installs_runtime(setup_env, monkeypatch):
    engine_dir, models_dir = setup_env
    FakeDownloader.calls = []
    monkeypatch.setattr(downloader_module, "TurboDownloader", FakeDownloader)
    monkeypatch.setattr(cps, "_get_piper_url", lambda: "https://example.com/piper.tar.gz")
    extracted = {}

    def fake_extract(archive_path, destination, archive_type=None):
        extracted["archive"] = archive_path
        extracted["type"] = archive_type
        binary_dir = os.path.join(destination, "piper")
        os.makedirs(binary_dir, exist_ok=True)
        with open(os.path.join(binary_dir, "piper"), "wb") as handle:
            handle.write(b"binary")

    monkeypatch.setattr(archive_utils, "safe_extract", fake_extract)
    monkeypatch.setattr(engine_manager.EngineManager, "is_installed", classmethod(lambda cls: False))
    dialog = bare_dialog()

    dialog._run_setup()

    assert models_dir.is_dir()
    assert extracted["type"] == "tar"
    assert engine_manager.EngineManager.ensure_installed.call_count == 1
    binary = engine_dir / "piper" / "piper"
    assert stat.S_IMODE(os.stat(binary).st_mode) == 0o755
    assert not os.path.exists(os.path.join(str(engine_dir), "piper.tar.gz"))
    dialog.setup_complete.assert_called_once()
    dialog.setup_failed.assert_not_called()
    assert FakeDownloader.calls[0]["url"].endswith(".tar.gz")


def test_run_setup_reports_download_failure(setup_env, monkeypatch):
    monkeypatch.setattr(cps, "_get_piper_url", lambda: "https://example.com/piper.tar.gz")

    class FailingDownloader(FakeDownloader):
        def start(self):
            raise RuntimeError("network exploded")

    monkeypatch.setattr(downloader_module, "TurboDownloader", FailingDownloader)
    dialog = bare_dialog()

    dialog._run_setup()

    dialog.setup_complete.assert_not_called()
    message = dialog.setup_failed.call_args.args[0]
    assert "network exploded" in message
    error_logs = [
        call.args for call in service_logger.write_log.call_args_list if call.args[2] == "ERROR"
    ]
    assert error_logs


def test_run_setup_reports_unsupported_platform(setup_env, monkeypatch):
    monkeypatch.setattr(cps.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(cps.platform, "machine", lambda: "arm64")
    dialog = bare_dialog()

    dialog._run_setup()

    dialog.setup_complete.assert_not_called()
    assert "Unsupported platform" in dialog.setup_failed.call_args.args[0]


def test_start_setup_disables_buttons_and_runs_thread(setup_env, monkeypatch):
    thread = MagicMock()
    monkeypatch.setattr(cps.threading, "Thread", MagicMock(return_value=thread))
    dialog = bare_dialog()

    dialog.start_setup()

    dialog.install_btn.setEnabled.assert_called_once_with(False)
    dialog.uninstall_btn.setEnabled.assert_called_once_with(False)
    dialog.progress_bar.setVisible.assert_called_once_with(True)
    thread.start.assert_called_once()
    assert cps.threading.Thread.call_args.kwargs["target"] == dialog._run_setup


def test_run_uninstall_removes_engine_and_models(setup_env, monkeypatch):
    engine_dir, models_dir = setup_env
    (engine_dir / "piper").mkdir(parents=True)
    (engine_dir / "piper" / "piper").write_bytes(b"bin")
    models_dir.mkdir(parents=True)
    (models_dir / "voice.onnx").write_bytes(b"model")
    dialog = bare_dialog()
    dialog.uninstall_complete = MagicMock()

    dialog._run_uninstall()

    assert not engine_dir.exists()
    assert not models_dir.exists()
    dialog.uninstall_complete.assert_called_once()
    dialog.setup_failed.assert_not_called()
