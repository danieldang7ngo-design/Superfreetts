"""Unlisted EdgeTTS voices: rebuild a delisted voice from the saved voice_key.

Microsoft keeps honouring many voices it no longer publishes.  A preset that
saved such a voice used to fail every note with ``Voice not found``.  The
service now rebuilds the voice from the ShortName, and ``ServiceManager`` asks
the service before giving up.
"""

import pytest

from superfreetts_addon import constants
from superfreetts_addon.core import errors
from superfreetts_addon import servicemanager as servicemanager_module
from superfreetts_addon.core import voice as voice_module
from superfreetts_addon.core.languages import AudioLanguage
from superfreetts_addon.services import service_edgetts

EDGE = "EdgeTTS"

ACCEPTED_KEYS = [
    ("en-GB-SoniaNeural", AudioLanguage.en_GB),
    ("zh-CN-liaoning-XiaobeiNeural", AudioLanguage.zh_CN_liaoning),
    ("iu-Latn-CA-SiqiniqNeural", AudioLanguage.iu_Latn_CA),
]

REJECTED_KEYS = [
    "",
    "   ",
    None,
    123,
    "en-US",
    "not a voice at all",
    "en-GB-Sonia",
    "SoniaNeural",
    "en-US-SoniaOnline",
    "xx-YY-UnknownNeural",
]


class _FakeService:
    """Stand-in for a ServiceBase subclass with a scripted rebuild hook."""

    def __init__(self, name=EDGE, enabled=True, rebuilt=None, error=None):
        self.name = name
        self.enabled = enabled
        self.service_fee = constants.ServiceFee.free
        self.rebuilt = rebuilt
        self.error = error
        self.calls = []

    def resolve_unlisted_voice(self, voice_id):
        self.calls.append(voice_id)
        if self.error is not None:
            raise self.error
        return self.rebuilt


def _voice_id(voice_key, service=EDGE):
    return voice_module.TtsVoiceId_v3(voice_key=voice_key, service=service)


def _edge_service():
    return service_edgetts.EdgeTTS()


def _manager(tmp_path, voices, services):
    """A ServiceManager whose discovery and voice list are faked out."""
    manager = servicemanager_module.ServiceManager(
        services_directory=str(tmp_path / "services"),
        package_name="superfreetts_addon.services",
        allow_test_services=False,
    )
    manager._services_discovered = True
    manager._service_classes = {EDGE: object}
    manager._services_initialized = True
    manager._expensive_services_loaded = True
    manager.services = dict(services)
    manager.full_voice_list = lambda single_service_name=None: list(voices)
    return manager


# --------------------------------------------------------------------------- #
# EdgeTTS.resolve_unlisted_voice
# --------------------------------------------------------------------------- #


@pytest.mark.unit
@pytest.mark.parametrize("voice_key,audio_language", ACCEPTED_KEYS)
def test_resolve_unlisted_voice_rebuilds_accepted_keys(voice_key, audio_language, monkeypatch):
    monkeypatch.setattr(service_edgetts, "run_async_safe", _no_network)

    voice = _edge_service().resolve_unlisted_voice(_voice_id(voice_key))

    assert voice is not None
    assert voice.voice_key == voice_key
    assert voice.service == EDGE
    assert voice.audio_languages == [audio_language]


@pytest.mark.unit
@pytest.mark.parametrize("voice_key", REJECTED_KEYS)
def test_resolve_unlisted_voice_refuses_rejected_keys(voice_key, monkeypatch):
    monkeypatch.setattr(service_edgetts, "run_async_safe", _no_network)

    assert _edge_service().resolve_unlisted_voice(_voice_id(voice_key)) is None


@pytest.mark.unit
@pytest.mark.parametrize("voice_key", [{"id": "en-GB-SoniaNeural"}, {"name": "en-GB-SoniaNeural"}])
def test_resolve_unlisted_voice_reads_a_dict_voice_key(voice_key):
    voice = _edge_service().resolve_unlisted_voice(_voice_id(voice_key))

    assert voice is not None
    # The rebuilt voice always stores the plain ShortName string: that is what
    # get_tts_audio_batch hands to edge_tts.Communicate.
    assert voice.voice_key == "en-GB-SoniaNeural"


@pytest.mark.unit
def test_resolve_unlisted_voice_refuses_a_dict_without_name_or_id():
    assert _edge_service().resolve_unlisted_voice(_voice_id({"locale": "en-GB"})) is None


@pytest.mark.unit
def test_resolved_voice_is_gender_any_with_the_three_edge_options():
    voice = _edge_service().resolve_unlisted_voice(_voice_id("en-GB-SoniaNeural"))

    assert voice.gender == constants.Gender.Any
    assert sorted(voice.options) == ["pitch", "speed", "volume"]
    for option in voice.options.values():
        assert option["type"] == "number_int"
        assert option["default"] == 0
        assert option["min"] == -50
        assert option["max"] == 50


@pytest.mark.unit
def test_resolve_unlisted_voice_returns_a_fresh_options_dict_per_call():
    service = _edge_service()

    first = service.resolve_unlisted_voice(_voice_id("en-GB-SoniaNeural"))
    second = service.resolve_unlisted_voice(_voice_id("en-GB-SoniaNeural"))

    assert first.options is not second.options
    first.options["speed"]["default"] = 99
    assert second.options["speed"]["default"] == 0


@pytest.mark.unit
def test_audio_language_for_locale_maps_exact_locales_and_refuses_empty():
    assert service_edgetts._audio_language_for_locale("en-GB") == AudioLanguage.en_GB
    assert service_edgetts._audio_language_for_locale("zh-CN-liaoning") == AudioLanguage.zh_CN_liaoning
    assert service_edgetts._audio_language_for_locale("iu-Latn-CA") == AudioLanguage.iu_Latn_CA
    assert service_edgetts._audio_language_for_locale("") is None


def _no_network(*args, **kwargs):
    raise AssertionError("resolve_unlisted_voice must not touch the network")


# --------------------------------------------------------------------------- #
# ServiceManager.locate_voice / _resolve_unlisted_voice
# --------------------------------------------------------------------------- #


def _known_voice():
    return voice_module.build_voice_v3(
        name="English (United States) - Aria",
        gender=constants.Gender.Female,
        language=AudioLanguage.en_US,
        service=_FakeService(name=EDGE),
        voice_key="en-US-AriaNeural",
        options=service_edgetts._edge_voice_options(),
    )


@pytest.mark.unit
def test_locate_voice_returns_a_listed_voice_without_rebuilding(tmp_path):
    known = _known_voice()
    service = _FakeService(rebuilt=known)
    manager = _manager(tmp_path, [known], {EDGE: service})

    located = manager.locate_voice(known.voice_id)

    assert located is known
    assert service.calls == []


@pytest.mark.unit
def test_locate_voice_rebuilds_a_voice_missing_from_the_list(tmp_path):
    rebuilt = _known_voice()
    service = _FakeService(rebuilt=rebuilt)
    manager = _manager(tmp_path, [], {EDGE: service})
    wanted = _voice_id("en-GB-SoniaNeural")

    located = manager.locate_voice(wanted)

    assert located is rebuilt
    assert service.calls == [wanted]


@pytest.mark.unit
def test_locate_voice_does_not_rebuild_for_a_disabled_service(tmp_path):
    service = _FakeService(enabled=False, rebuilt=_known_voice())
    manager = _manager(tmp_path, [], {EDGE: service})

    with pytest.raises(errors.VoiceIdNotFound):
        manager.locate_voice(_voice_id("en-GB-SoniaNeural"))

    assert service.calls == []


@pytest.mark.unit
@pytest.mark.parametrize(
    "services,rebuilt,error",
    [
        ({}, _known_voice(), None),  # unknown service
        ({EDGE: _FakeService(rebuilt="not a voice")}, None, None),  # wrong return type
        ({EDGE: _FakeService(error=RuntimeError("boom"))}, None, None),  # hook raises
    ],
)
def test_locate_voice_raises_when_the_voice_cannot_be_rebuilt(tmp_path, services, rebuilt, error):
    if error is not None:
        services[EDGE].error = error
    manager = _manager(tmp_path, [], services)
    manager.instantiate_service_lazy = lambda service_name: None

    with pytest.raises(errors.VoiceIdNotFound):
        manager.locate_voice(_voice_id("en-GB-SoniaNeural"))


@pytest.mark.unit
def test_locate_voice_survives_a_service_constructor_that_raises(tmp_path):
    """A service that explodes while being instantiated must still surface as
    VoiceIdNotFound: the callers only catch that one exception class."""

    class ExplodingEdgeTTS:
        name = EDGE

        def __init__(self):
            raise RuntimeError("service constructor exploded")

    manager = _manager(tmp_path, [], {})
    manager._service_classes = {EDGE: ExplodingEdgeTTS}
    manager.services = {}

    with pytest.raises(errors.VoiceIdNotFound):
        manager.locate_voice(_voice_id("en-GB-SoniaNeural"))
