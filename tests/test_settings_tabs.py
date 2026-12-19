"""The settings dialog must keep its six tabs in one table."""

import pytest

from superfreetts_addon.ui import component_about
from superfreetts_addon.ui import component_changes
from superfreetts_addon.ui import component_donation
from superfreetts_addon.ui import component_preferences
from superfreetts_addon.engines import component_services
from superfreetts_addon.ui import component_settings
from superfreetts_addon.ui import component_usage
from superfreetts_addon import i18n


TAB_LABEL_KEYS = [
    "tab_services",
    "tab_preferences",
    "tab_changes",
    "tab_donation",
    "tab_about",
    "tab_usage",
]


@pytest.mark.unit
def test_settings_tabs_has_six_rows():
    assert len(component_settings.SETTINGS_TABS) == 6


@pytest.mark.unit
def test_settings_tabs_label_keys_follow_sidebar_order():
    assert [tab["label_key"] for tab in component_settings.SETTINGS_TABS] == TAB_LABEL_KEYS


@pytest.mark.unit
def test_settings_tabs_names_follow_sidebar_order():
    assert [tab["name"] for tab in component_settings.SETTINGS_TABS] == [
        "services",
        "preferences",
        "changes",
        "donation",
        "about",
        "usage",
    ]


@pytest.mark.unit
def test_settings_tabs_page_classes_follow_sidebar_order():
    assert [tab["page_class"] for tab in component_settings.SETTINGS_TABS] == [
        component_services.ServicesPage,
        component_preferences.PreferencesPage,
        component_changes.ChangesPage,
        component_donation.DonationPage,
        component_about.AboutPage,
        component_usage.UsagePage,
    ]


@pytest.mark.unit
def test_settings_tabs_page_creation_flags_match_old_behaviour():
    assert [tab["needs_dialog"] for tab in component_settings.SETTINGS_TABS] == [
        True,
        True,
        False,
        False,
        False,
        False,
    ]
    assert [tab["model_getter"] for tab in component_settings.SETTINGS_TABS] == [
        "get_configuration",
        "get_preferences",
        None,
        None,
        None,
        None,
    ]


@pytest.mark.unit
def test_settings_tabs_draw_kwargs_match_old_behaviour():
    assert [tab["draw_kwargs"] for tab in component_settings.SETTINGS_TABS] == [
        {"show_action_buttons": False},
        {"show_action_buttons": False},
        {},
        {},
        {},
        {},
    ]


@pytest.mark.unit
@pytest.mark.parametrize("key", TAB_LABEL_KEYS)
def test_settings_tab_labels_have_english_and_vietnamese_text(key):
    assert i18n.get_text(key, "en") != key
    assert i18n.get_text(key, "vi") != key
    assert i18n.STRINGS["en"].get(key)
    assert i18n.STRINGS["vi"].get(key)


@pytest.mark.unit
def test_unified_settings_dialog_is_still_the_same_class():
    assert component_settings.UnifiedSettingsDialog is component_settings.SettingsDialog


@pytest.mark.unit
def test_settings_tab_labels_match_their_label_key():
    for tab in component_settings.SETTINGS_TABS:
        assert callable(tab["label"])
        for lang in ("en", "vi"):
            assert tab["label"](lang) == i18n.get_text(tab["label_key"], lang)
            assert tab["label"](lang) != tab["label_key"]
