from superfreetts_addon import constants
from superfreetts_addon.core import service


class _DummyService(service.ServiceBase):
    @property
    def service_type(self):
        return constants.ServiceType.tts

    @property
    def service_fee(self):
        return constants.ServiceFee.free

    def voice_list(self):
        return []

    def get_tts_audio(self, source_text, voice, options):
        return None


def _make(config):
    svc = _DummyService()
    svc.configure(config)
    return svc


def test_int_configuration_value_converts_text_number():
    svc = _make({"k": "4"})
    result = svc.get_int_configuration_value("k", 7)
    assert result == 4
    assert isinstance(result, int)


def test_int_configuration_value_uses_default_when_missing():
    svc = _make({})
    assert svc.get_int_configuration_value("k", 7) == 7


def test_int_configuration_value_uses_default_when_invalid():
    assert _make({"k": "abc"}).get_int_configuration_value("k", 7) == 7
    assert _make({"k": None}).get_int_configuration_value("k", 7) == 7
