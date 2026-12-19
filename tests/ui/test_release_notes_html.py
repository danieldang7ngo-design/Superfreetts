from superfreetts_addon.ui import component_changes, component_release_notes
from superfreetts_addon import release_notes


def test_build_release_notes_html_escapes_and_falls_back_to_english():
    entry = release_notes.ReleaseNoteEntry(version="1.2", title={"en": "T<&>"}, bullets={"en": ["a & b"]})
    result = component_release_notes.build_release_notes_html([entry], "vi")
    assert "v1.2 - T&lt;&amp;&gt;" in result
    assert "<li>a &amp; b</li>" in result
    stripped = result.strip()
    assert stripped.startswith("<html>")
    assert stripped.endswith("</html>")


def test_changes_page_delegates_to_release_notes_helper():
    page = component_changes.ChangesPage.__new__(component_changes.ChangesPage)
    assert page._build_html("en") == component_release_notes.build_release_notes_html(release_notes.RELEASE_NOTES, "en")
