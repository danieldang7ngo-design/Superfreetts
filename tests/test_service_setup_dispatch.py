"""Tests for the per-engine setup button/dialog dispatch table."""

import types

import pytest

from superfreetts_addon.engines import component_service_setup, component_services, engine_registry


LOCAL_ENGINES = ("KokoroTTS", "MmsTTS", "PiperTTS", "SupertonicTTS")
REMOTE_SERVICES = ("EdgeTTS", "GoogleTranslate", "OpenAI")


def test_setup_dialog_table_keys_match_engine_registry():
    assert set(component_service_setup.SETUP_DIALOGS) == engine_registry.EXPENSIVE_SERVICES


def test_setup_dialog_handlers_are_callable():
    for handler in component_service_setup.SETUP_DIALOGS.values():
        assert callable(handler)


def test_get_setup_dialog_returns_none_for_unknown_service():
    assert component_service_setup.get_setup_dialog("UnknownTTS") is None


@pytest.mark.parametrize("name", LOCAL_ENGINES)
def test_get_setup_dialog_returns_handler_for_local_engine(name):
    handler = component_service_setup.get_setup_dialog(name)
    assert handler is component_service_setup.SETUP_DIALOGS[name]
    assert callable(handler)


@pytest.mark.parametrize("name", LOCAL_ENGINES)
def test_setup_shortcut_supported_for_local_engines(name):
    page = component_services.ServicesPage.__new__(component_services.ServicesPage)
    assert page._supports_setup_shortcut(types.SimpleNamespace(name=name)) is True


@pytest.mark.parametrize("name", REMOTE_SERVICES)
def test_setup_shortcut_not_offered_for_remote_services(name):
    page = component_services.ServicesPage.__new__(component_services.ServicesPage)
    assert page._supports_setup_shortcut(types.SimpleNamespace(name=name)) is False


def test_services_page_inherits_service_setup_mixin():
    assert issubclass(component_services.ServicesPage, component_service_setup.ServiceSetupMixin)
