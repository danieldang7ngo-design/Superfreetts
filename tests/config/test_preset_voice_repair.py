"""Regression tests for Issue #4: presets that cannot resolve their voice.

Symptoms: a preset saved with an empty/unavailable voice produced
``No Voice has been set`` when rendering, and ``VoiceIdNotFound(voice_key='',
service='')`` when the preset was used from another tab.

These tests cover the ``ConfigStore`` side of the repair: deserialising and
loading presets must fix structurally broken voice ids while keeping a
well-formed saved voice untouched.
"""

from types import SimpleNamespace

import pytest

from superfreetts_addon.config import config_store
from superfreetts_addon import constants
from superfreetts_addon.core import errors
from superfreetts_addon.core import voice as voice_module
from tests.conftest import MockAnkiUtils


class FakeLanguage:
    lang_code = "en"
    lang_name = "English"


class FakeGender:
    name = "Female"


class FakeVoice:
    def __init__(self, key, service="EdgeTTS", options=None):
        self.name = key
        self.voice_key = key
        self.options = options or {}
        self.service = service
        self.gender = FakeGender()
        self.audio_languages = [
            SimpleNamespace(audio_lang_name="English (US)", lang=FakeLanguage())
        ]
        self.languages = [FakeLanguage()]
        self.service_fee = None

    @property
    def voice_id(self):
        return voice_module.TtsVoiceId_v3(self.voice_key, self.service)

    def __repr__(self):
        return f"FakeVoice({self.voice_key!r}, {self.service!r})"


SPEED_OPTION = {
    "speed": {
        "type": "number",
        "min": 0.5,
        "max": 2.0,
        "default": 1.0,
        "label": "Speed",
    }
}


class FakeServiceManager:
    def __init__(self, voices, missing=()):
        self.voices = list(voices)
        self.missing = set(missing)
        self.locate_calls = []

    def full_voice_list(self, single_service_name=None):
        return list(self.voices)

    def locate_voice(self, voice_id):
        self.locate_calls.append(voice_id)
        if voice_id in self.missing:
            raise errors.VoiceIdNotFound(voice_id)
        for voice in self.voices:
            if voice.voice_id == voice_id:
                return voice
        raise errors.VoiceIdNotFound(voice_id)


def _make_store(voices, missing=()):
    manager = FakeServiceManager(voices, missing)
    store = config_store.ConfigStore(MockAnkiUtils(), manager)
    return store, manager


def _single_config(voice_key, service):
    return {
        "voice_selection_mode": "single",
        "voice": {
            "voice_id": {"voice_key": voice_key, "service": service},
            "options": {},
        },
    }


# ---------------------------------------------------------------------------
# ConfigStore.deserialize_voice_selection
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize(
    "voice_payload",
    [
        {"voice_id": {"voice_key": "", "service": ""}, "options": {}},
        {"voice_id": {}, "options": {}},
        {"voice_id": None, "options": {}},
        None,
        {},
    ],
)
def test_broken_single_preset_is_repaired_to_first_voice(voice_payload):
    voices = [FakeVoice("alpha"), FakeVoice("beta")]
    store, manager = _make_store(voices)

    selection = store.deserialize_voice_selection(
        {"voice_selection_mode": "single", "voice": voice_payload}
    )

    assert selection.selection_mode == constants.VoiceSelectionMode.single
    assert selection.voice is not None
    assert selection.voice.voice_id == voices[0].voice_id
    selection.validate()  # must not raise NoVoiceSet
    # The repaired voice resolves, so preview/audio generation will not raise
    # VoiceIdNotFound.
    assert manager.locate_voice(selection.voice.voice_id) is voices[0]


@pytest.mark.unit
def test_single_preset_with_unavailable_service_voice_is_kept_as_saved():
    """Deserialising must not resolve (or overwrite) a well-formed voice id.

    Resolving called full_voice_list() on the realtime render path and replaced
    the user's saved voice whenever its service happened to be disabled.  The
    selection dialog repairs only structurally broken voice ids and preserves
    a well-formed one that is merely unavailable right now (see
    test_load_model_keeps_a_well_formed_voice_that_cannot_be_located).
    """
    present = FakeVoice("alpha")
    missing_id = voice_module.TtsVoiceId_v3("ghost", "EdgeTTS")
    store, manager = _make_store([present], missing=[missing_id])

    selection = store.deserialize_voice_selection(_single_config("ghost", "EdgeTTS"))

    assert selection.voice.voice_id == missing_id
    assert manager.locate_calls == []
    selection.validate()


@pytest.mark.unit
def test_valid_single_preset_does_not_enumerate_the_voice_list():
    """The realtime path must not pay for full_voice_list()."""
    store, manager = _make_store([FakeVoice("alpha")])
    enumerated = []
    manager.full_voice_list = lambda *args, **kwargs: enumerated.append(1) or []

    selection = store.deserialize_voice_selection(_single_config("alpha", "EdgeTTS"))

    assert selection.voice.voice_id == voice_module.TtsVoiceId_v3("alpha", "EdgeTTS")
    assert enumerated == []
    assert manager.locate_calls == []


@pytest.mark.unit
def test_valid_single_preset_keeps_voice_and_options():
    alpha = FakeVoice("alpha", options=SPEED_OPTION)
    beta = FakeVoice("beta")
    store, manager = _make_store([alpha, beta])

    selection = store.deserialize_voice_selection(
        {
            "voice_selection_mode": "single",
            "voice": {
                "voice_id": {"voice_key": "beta", "service": "EdgeTTS"},
                "options": {"speed": 1.5},
            },
        }
    )

    assert selection.voice.voice_id == beta.voice_id
    assert selection.voice.options == {"speed": 1.5}
    assert manager.locate_calls == []
    selection.validate()


@pytest.mark.unit
def test_single_preset_without_any_available_voice_stays_empty_but_valid_shape():
    store, _manager = _make_store([])

    selection = store.deserialize_voice_selection(_single_config("", ""))

    # No bogus TtsVoiceId_v3('', '') is handed to the batch model; validation
    # reports the real problem (NoVoiceSet) instead of VoiceIdNotFound.
    assert selection.voice is None
    with pytest.raises(errors.NoVoiceSet):
        selection.validate()


@pytest.mark.unit
@pytest.mark.parametrize("mode", ["random", "priority", "sequence"])
def test_multi_voice_preset_with_only_broken_voices_falls_back(mode):
    voices = [FakeVoice("alpha"), FakeVoice("beta")]
    store, _manager = _make_store(voices)
    config = {
        "voice_selection_mode": mode,
        "voice_list": [
            {"voice_id": {"voice_key": "", "service": ""}, "options": {}, "weight": 1},
            {"voice_id": {}, "options": {}},
        ],
    }

    selection = store.deserialize_voice_selection(config)

    assert len(selection.voice_list) == 1
    assert selection.voice_list[0].voice_id == voices[0].voice_id
    selection.validate()  # must not raise NoVoiceSet


@pytest.mark.unit
def test_load_preset_repairs_broken_preset_and_resolves_for_generation():
    voices = [FakeVoice("alpha"), FakeVoice("beta")]
    store, manager = _make_store(voices)
    store.config[constants.CONFIG_PRESETS] = {
        "preset-1": {
            "uuid": "preset-1",
            "name": "Broken preset",
            "source": {"mode": "simple", "source_field": "Front"},
            "target": {},
            "voice_selection": {
                "voice_selection_mode": "single",
                "voice": {
                    "voice_id": {"voice_key": "", "service": ""},
                    "options": {},
                },
            },
        }
    }

    batch = store.load_preset("preset-1")

    assert batch.voice_selection.voice is not None
    assert batch.voice_selection.voice.voice_id == voices[0].voice_id
    batch.voice_selection.validate()
    # Preview / batch generation resolve the voice by id; it must not raise.
    assert manager.locate_voice(batch.voice_selection.voice.voice_id) is voices[0]
    # Saving the repaired preset round-trips without losing the voice.
    assert batch.voice_selection.serialize()["voice"]["voice_id"]["voice_key"] == "alpha"
