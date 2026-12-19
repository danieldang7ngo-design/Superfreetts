"""The colour/CSS tables moved to gui_theme stay reachable through gui_utils.

gui_utils keeps the theme state (which theme is active, day/night, rendering
the stylesheet) while gui_theme owns the palettes and the CSS builders.  These
tests pin the shared objects and the names existing callers still look up.
"""

import inspect

import pytest

from superfreetts_addon.ui import gui_theme
from superfreetts_addon import gui_utils


THEME_TABLES = ["_SERVICES_TOKENS", "_THEME_METRICS", "_THEME_TOKENS", "_VIBRANT_PASTELS"]
THEME_STATE_FUNCTIONS = [
    "is_night_mode",
    "set_active_theme",
    "get_active_theme",
    "get_dynamic_stylesheet",
]


@pytest.mark.unit
@pytest.mark.parametrize("name", THEME_TABLES)
def test_theme_tables_are_the_same_object(name):
    assert getattr(gui_utils, name) is getattr(gui_theme, name)


@pytest.mark.unit
@pytest.mark.parametrize("name", THEME_STATE_FUNCTIONS)
def test_theme_state_functions_are_defined_in_gui_utils(name):
    function = getattr(gui_utils, name)

    assert inspect.isfunction(function)
    assert function.__module__ == "superfreetts_addon.gui_utils"
    assert not hasattr(gui_theme, name)


@pytest.mark.unit
def test_stylesheet_builders_are_reachable_from_gui_utils():
    builder = getattr(gui_utils, "_build_claude_stylesheet")

    assert builder is gui_theme._build_claude_stylesheet
    assert gui_utils._build_theme_stylesheet is gui_theme._build_theme_stylesheet
    assert gui_utils._build_services_extra_css is gui_theme._build_services_extra_css
    stylesheet = builder(False)
    assert isinstance(stylesheet, str)
    assert "QDialog" in stylesheet


@pytest.mark.unit
def test_gui_theme_does_not_import_gui_utils():
    source = inspect.getsource(gui_theme)
    import_lines = [
        line for line in source.splitlines() if line.lstrip().startswith(("import ", "from "))
    ]

    assert import_lines
    assert all("gui_utils" not in line for line in import_lines)
