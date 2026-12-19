"""Unit tests for the Piper engine adapter (voice scan, error paths, IPC)."""

import base64
import json
import os
import sys
from unittest.mock import MagicMock

import pytest

from tests import mock_anki

mock_anki.mock_all()

addon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, addon_dir)
sys.path.insert(0, os.path.join(addon_dir, "external"))

from superfreetts_addon import constants
from superfreetts_addon.core import errors
from superfreetts_addon.core import languages
from superfreetts_addon.core import voice as voice_module
from superfreetts_addon.services import service_piper


@pytest.fixture
def svc():
    return service_piper.PiperTTS()


@pytest.fixture
def models_dir(tmp_path):
    model = tmp_path / "en_US-lessac-medium.onnx"
    model.write_bytes(b"fake-onnx")
    config = {
        "language": {"code": "en_US", "name_english": "English", "name_native": "English"},
        "dataset": "lessac",
        "audio": {"quality": "medium"},
    }
    (tmp_path / "en_US-lessac-medium.onnx.json").write_text(json.dumps(config), encoding="utf-8")
    return tmp_path


def make_voice(svc, key="en_US-lessac-medium"):
    return voice_module.build_voice_v3(
        name="Piper - English (lessac) [medium]",
        gender=constants.Gender.Male,
        language=languages.AudioLanguage.en_US,
        service=svc,
        voice_key=key,
        options={},
    )


def mock_pool(monkeypatch, process=None):
    pool = MagicMock()
    process = process or MagicMock()
    process.is_healthy = True
    pool.get_process.return_value = process
    monkeypatch.setattr(service_piper, "_piper_pool", pool)
    return pool, process


def test_service_metadata(svc):
    assert svc.name == "PiperTTS"
    assert svc.display_name == "Piper (Offline AI)"
    assert svc.service_type == constants.ServiceType.tts
    assert svc.service_fee == constants.ServiceFee.free
    assert svc.enabled_by_default() is True
    assert svc.CONFIG_MODELS_PATH in svc.configuration_options()
    advanced = svc.advanced_configuration_options()
    assert "num_threads" in advanced and "concurrency_workers" in advanced


def test_voice_list_parses_model_config(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    voices = svc.voice_list()
    assert len(voices) == 1
    assert "Piper - English (lessac) [medium]" == voices[0].name
    assert voices[0].voice_key == "en_US-lessac-medium"
    assert voices[0].gender == constants.Gender.Male
    assert "length_scale" in voices[0].options


def test_voice_list_placeholder_when_no_models(svc, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: None)
    voices = svc.voice_list()
    assert len(voices) == 1
    assert voices[0].voice_key == "piper_none"


def test_voice_list_skips_config_without_onnx(svc, models_dir, monkeypatch):
    os.remove(models_dir / "en_US-lessac-medium.onnx")
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    voices = svc.voice_list()
    assert [v.voice_key for v in voices] == ["piper_none"]


def test_voice_list_skips_unsupported_language(svc, tmp_path, monkeypatch):
    (tmp_path / "xx_XX-test.onnx").write_bytes(b"x")
    (tmp_path / "xx_XX-test.onnx.json").write_text(
        json.dumps({"language": {"code": "xx_XX"}, "dataset": "test"}), encoding="utf-8"
    )
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(tmp_path))
    voices = svc.voice_list()
    assert [v.voice_key for v in voices] == ["piper_none"]


def test_voice_list_handles_broken_json(svc, tmp_path, monkeypatch):
    (tmp_path / "en_US-broken.onnx").write_bytes(b"x")
    (tmp_path / "en_US-broken.onnx.json").write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(tmp_path))
    assert [v.voice_key for v in svc.voice_list()] == ["piper_none"]


def test_get_tts_audio_rejects_placeholder_voice(svc):
    with pytest.raises(errors.RequestError) as info:
        svc.get_tts_audio("hello", make_voice(svc, "piper_none"), {})
    assert "No Piper models installed" in str(info.value)


def test_get_tts_audio_requires_models_dir(svc, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: None)
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    with pytest.raises(errors.RequestError) as info:
        svc.get_tts_audio("hello", make_voice(svc), {})
    assert "No Piper models directory" in str(info.value)


def test_get_tts_audio_requires_engine(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: None)
    with pytest.raises(errors.RequestError) as info:
        svc.get_tts_audio("hello", make_voice(svc), {})
    assert "Piper engine not found" in str(info.value)


def test_get_tts_audio_requires_model_file(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    with pytest.raises(errors.RequestError) as info:
        svc.get_tts_audio("hello", make_voice(svc, "missing-model"), {})
    assert "Model file not found" in str(info.value)


def test_get_tts_audio_success_writes_json_and_releases_process(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    monkeypatch.setattr(svc, "_resolve_espeak_data_dir", lambda: None)
    pool, process = mock_pool(monkeypatch)
    audio = b"RIFF-fake-wav"
    monkeypatch.setattr(
        service_piper,
        "read_response",
        lambda proc, name, chunk=False: json.dumps(
            {"status": "ok", "audio_b64": base64.b64encode(audio).decode()}
        ).encode(),
    )
    monkeypatch.setattr(service_piper.audio_transcode, "convert_if_requested", lambda data, name: data)

    result = svc.get_tts_audio("hello", make_voice(svc), {"length_scale": 1.2})

    assert result == audio
    written = json.loads(process.stdin.write.call_args.args[0].decode())
    assert written["text"] == "hello"
    assert written["speed"] == 1.2
    assert written["model_path"].endswith("en_US-lessac-medium.onnx")
    pool.release_process.assert_called_once()
    assert process.is_healthy is True


def test_get_tts_audio_retries_ipc_failure_then_succeeds(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    monkeypatch.setattr(svc, "_resolve_espeak_data_dir", lambda: None)
    pool, process = mock_pool(monkeypatch)
    good = json.dumps({"status": "ok", "audio_b64": base64.b64encode(b"ok").decode()}).encode()
    monkeypatch.setattr(service_piper, "read_response", MagicMock(side_effect=[None, good]))
    monkeypatch.setattr(service_piper.audio_transcode, "convert_if_requested", lambda data, name: data)

    assert svc.get_tts_audio("hello", make_voice(svc), {}) == b"ok"
    assert pool.get_process.call_count == 2
    assert process.is_healthy is False  # first failure marks it unhealthy before retry


def test_get_tts_audio_invalid_json_raises_request_error(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    monkeypatch.setattr(svc, "_resolve_espeak_data_dir", lambda: None)
    mock_pool(monkeypatch)
    monkeypatch.setattr(service_piper, "read_response", lambda proc, name, chunk=False: b"not-json")

    with pytest.raises(errors.RequestError) as info:
        svc.get_tts_audio("hello", make_voice(svc), {})
    assert "Invalid JSON" in str(info.value)


def test_get_tts_audio_engine_error_status_raises(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    monkeypatch.setattr(svc, "_resolve_espeak_data_dir", lambda: None)
    mock_pool(monkeypatch)
    monkeypatch.setattr(
        service_piper, "read_response", lambda proc, name, chunk=False: json.dumps({"status": "error", "message": "boom"}).encode()
    )

    with pytest.raises(errors.RequestError) as info:
        svc.get_tts_audio("hello", make_voice(svc), {})
    assert "Piper Error: boom" in str(info.value)


def test_get_tts_audio_engine_busy_maps_to_request_error(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    pool = MagicMock()
    pool.get_process.side_effect = service_piper.EngineBusyError("all busy")
    monkeypatch.setattr(service_piper, "_piper_pool", pool)

    with pytest.raises(errors.RequestError) as info:
        svc.get_tts_audio("hello", make_voice(svc), {})
    assert "all busy" in str(info.value)


def test_batch_empty_returns_empty(svc):
    assert svc.get_tts_audio_batch([], make_voice(svc), {}) == []


def test_batch_returns_none_list_for_missing_engine(svc, monkeypatch):
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: None)
    assert svc.get_tts_audio_batch(["a", "b"], make_voice(svc), {}) == [None, None]


def test_batch_returns_none_list_for_missing_models_dir(svc, monkeypatch):
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: None)
    assert svc.get_tts_audio_batch(["a"], make_voice(svc), {}) == [None]


def test_batch_success_maps_partial_results(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    monkeypatch.setattr(svc, "_resolve_espeak_data_dir", lambda: None)
    pool, process = mock_pool(monkeypatch)
    response = {
        "status": "ok",
        "results": [
            {"status": "ok", "audio_b64": base64.b64encode(b"one").decode()},
            {"status": "error", "message": "failed"},
        ],
    }
    monkeypatch.setattr(service_piper, "read_response", lambda proc, name, chunk=False: json.dumps(response).encode())
    monkeypatch.setattr(service_piper.audio_transcode, "convert_if_requested", lambda data, name: data)

    assert svc.get_tts_audio_batch(["a", "b"], make_voice(svc), {}) == [b"one", None]
    written = json.loads(process.stdin.write.call_args.args[0].decode())
    assert written["action"] == "generate_batch"
    assert [t["text"] for t in written["tasks"]] == ["a", "b"]
    pool.release_process.assert_called_once()


def test_batch_engine_busy_returns_none_list(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    pool = MagicMock()
    pool.get_process.side_effect = service_piper.EngineBusyError("busy")
    monkeypatch.setattr(service_piper, "_piper_pool", pool)

    assert svc.get_tts_audio_batch(["a", "b"], make_voice(svc), {}) == [None, None]


def test_batch_persistent_failure_returns_none_list(svc, models_dir, monkeypatch):
    monkeypatch.setattr(svc, "_resolve_models_dir", lambda: str(models_dir))
    monkeypatch.setattr(svc, "_get_piper_exe", lambda: "/usr/bin/python3")
    monkeypatch.setattr(svc, "_resolve_espeak_data_dir", lambda: None)
    mock_pool(monkeypatch)
    monkeypatch.setattr(service_piper, "read_response", lambda proc, name, chunk=False: b"broken")

    assert svc.get_tts_audio_batch(["a"], make_voice(svc), {}) == [None]
