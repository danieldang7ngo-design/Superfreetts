"""Tests for the Piper model manager worker: catalogue fetch, download plan, model_exists."""

import hashlib
import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from tests import mock_anki

mock_anki.mock_all()

addon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, addon_dir)
sys.path.insert(0, os.path.join(addon_dir, "external"))

from superfreetts_addon import component_piper_manager as cpm


@pytest.fixture
def http_ok(monkeypatch):
    voices = {
        "en_US-lessac-medium": {
            "name": "Lessac",
            "quality": "medium",
            "language": {"code": "en_US", "name_english": "English", "country_english": "United States"},
            "files": {
                "en/en_US/lessac/medium/en_US-lessac-medium.onnx": {"md5_digest": "abc", "size_bytes": "100"},
                "en/en_US/lessac/medium/en_US-lessac-medium.onnx.json": {"md5_digest": "def", "size_bytes": "20"},
            },
        },
        "no-onnx-voice": {
            "name": "Broken",
            "language": {"code": "xx_XX", "name_english": "Nowhere"},
            "files": {"readme.txt": {}},
        },
    }
    payload = json.dumps(voices).encode()
    monkeypatch.setattr(cpm, "PIPER_VOICES_JSON_SHA256", hashlib.sha256(payload).hexdigest())
    http = MagicMock()
    http.get.return_value = SimpleNamespace(status_code=200, content=payload, json=lambda: voices)
    monkeypatch.setattr(cpm, "http_utils", http)
    return http, voices


def make_worker(lang="en"):
    worker = cpm.PiperDownloadWorker([], dest_dir="", lang=lang)
    worker.signals = MagicMock()
    return worker


def test_fetch_voices_parses_catalogue(http_ok):
    worker = make_worker()
    worker.fetch_voices()

    worker.signals.error.emit.assert_not_called()
    models = worker.signals.voices_loaded.emit.call_args.args[0]
    assert len(models) == 1  # voice without .onnx is skipped
    model = models[0]
    assert model.key == "en_US-lessac-medium"
    assert model.language_name == "English (United States)"
    assert model.size_bytes == 100
    assert model.json_size_bytes == 20
    assert model.md5_digest == "abc"
    assert model.url_onnx.startswith(cpm.HF_BASE_URL + "/en/en_US/lessac/medium/en_US-lessac-medium.onnx")
    assert "download=true" in model.url_onnx


def test_fetch_voices_rejects_hash_mismatch(http_ok, monkeypatch):
    monkeypatch.setattr(cpm, "PIPER_VOICES_JSON_SHA256", "0" * 64)
    worker = make_worker()

    worker.fetch_voices()

    worker.signals.voices_loaded.emit.assert_not_called()
    error_text = worker.signals.error.emit.call_args.args[0]
    assert "integrity check failed" in error_text


def test_fetch_voices_handles_http_error(http_ok):
    http, _ = http_ok
    http.get.return_value = SimpleNamespace(status_code=503, content=b"", json=lambda: {})
    worker = make_worker()

    worker.fetch_voices()

    worker.signals.voices_loaded.emit.assert_not_called()
    assert "503" in worker.signals.error.emit.call_args.args[0]


def test_fetch_voices_handles_exception(http_ok):
    http, _ = http_ok
    http.get.side_effect = OSError("no network")
    worker = make_worker()

    worker.fetch_voices()

    assert "no network" in worker.signals.error.emit.call_args.args[0]


def test_run_downloads_onnx_and_json_per_model(tmp_path):
    models = [
        cpm.PiperModelInfo("a", "A", "en_US", "English", "medium", "u1", "j1", "m1", 10, "jm1", 2),
        cpm.PiperModelInfo("b", "B", "vi_VN", "Vietnamese", "high", "u2", "j2", "m2", 20, "jm2", 3),
    ]
    worker = cpm.PiperDownloadWorker(models, dest_dir=str(tmp_path / "nested"), lang="en")
    worker.signals = MagicMock()
    worker._download_file = MagicMock()

    worker.run()

    assert (tmp_path / "nested").is_dir()
    assert worker._download_file.call_count == 4
    first = worker._download_file.call_args_list[0].args
    assert first == ("u1", "a.onnx")
    assert worker._download_file.call_args_list[1].args == ("j1", "a.onnx.json")
    worker.signals.finished.emit.assert_called_once()
    worker.signals.error.emit.assert_not_called()


def test_run_skips_downloads_when_cancelled_before_start(tmp_path):
    model = cpm.PiperModelInfo("a", "A", "en_US", "English", "medium", "u1", "j1")
    worker = cpm.PiperDownloadWorker([model], dest_dir=str(tmp_path), lang="en")
    worker.signals = MagicMock()
    worker._download_file = MagicMock()
    worker.is_cancelled = True

    worker.run()

    worker._download_file.assert_not_called()
    # A pre-cancelled worker breaks out of the loop and still reports completion.
    worker.signals.finished.emit.assert_called_once()


def test_run_reports_download_errors(tmp_path):
    model = cpm.PiperModelInfo("a", "A", "en_US", "English", "medium", "u1", "j1")
    worker = cpm.PiperDownloadWorker([model], dest_dir=str(tmp_path), lang="en")
    worker.signals = MagicMock()
    worker._download_file = MagicMock(side_effect=RuntimeError("disk full"))

    worker.run()

    worker.signals.error.emit.assert_called_once_with("disk full")
    worker.signals.finished.emit.assert_not_called()


def test_download_file_delegates_to_turbo_downloader(tmp_path, monkeypatch):
    downloader = MagicMock()
    factory = MagicMock(return_value=downloader)
    monkeypatch.setattr(cpm, "TurboDownloader", factory)
    mw = cpm.mw
    mw.hyper_tts = MagicMock()
    mw.hyper_tts.get_preferences.return_value = SimpleNamespace(
        error_handling=SimpleNamespace(debug_mode=True)
    )
    worker = cpm.PiperDownloadWorker([], dest_dir=str(tmp_path), lang="en")
    worker.signals = MagicMock()

    worker._download_file("http://x/model.onnx", "m.onnx", expected_md5="abc", expected_size=5)

    kwargs = factory.call_args.kwargs
    assert kwargs["expected_md5"] == "abc"
    assert kwargs["expected_size"] == 5
    assert kwargs["debug_mode"] is True
    downloader.start.assert_called_once()


def test_model_exists_checks_onnx_file(tmp_path):
    model = cpm.PiperModelInfo("a", "A", "en_US", "English", "medium", "u1", "j1")
    assert cpm.model_exists(str(tmp_path), model) is False
    (tmp_path / "a.onnx").write_bytes(b"x")
    assert cpm.model_exists(str(tmp_path), model) is True
