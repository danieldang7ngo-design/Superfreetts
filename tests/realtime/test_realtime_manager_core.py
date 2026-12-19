"""Core behaviour tests for RealtimeManager (tags, presets, config persistence)."""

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

from superfreetts_addon.config import config_models
from superfreetts_addon import constants
from superfreetts_addon.core import context
from superfreetts_addon.core import errors
from superfreetts_addon.realtime.realtime_manager import RealtimeManager


def make_voice(name="English", voice_id="v1"):
    return SimpleNamespace(voice_id=voice_id, audio_languages=[SimpleNamespace(name=name)])


def make_side(field_name="Front", field_type=None, enabled=True, multiple_voices=None):
    side = config_models.RealtimeConfigSide()
    side.side_enabled = enabled
    source = config_models.RealtimeSourceAnkiTTS()
    source.field_name = field_name
    source.field_type = field_type or constants.AnkiTTSFieldType.Regular
    side.source = source
    if multiple_voices is None:
        selection = config_models.VoiceSelectionSingle()
        selection.set_voice(SimpleNamespace(voice_id="v1"))
    else:
        selection = config_models.VoiceSelectionSequence()
        for entry in multiple_voices:
            selection.add_voice(entry)
    side.voice_selection = selection
    text_processing = config_models.TextProcessing()
    text_processing.enabled = False
    side.text_processing = text_processing
    return side


def make_manager():
    hypertts = MagicMock()
    hypertts.service_manager.locate_voice.return_value = make_voice()
    hypertts.get_audio_file.return_value = ("/media/audio.mp3", "audio.mp3")
    return RealtimeManager(hypertts), hypertts


def test_build_realtime_tts_tag_single_voice():
    manager, _ = make_manager()
    tag = manager.build_realtime_tts_tag(make_side("Front"), "my_key")
    assert tag.startswith("{{tts English ")
    assert "superfreetts_preset=my_key" in tag
    assert "SuperFreeTTS:Front" in tag
    assert tag.endswith("}}")


def test_build_realtime_tts_tag_cloze_variants():
    manager, _ = make_manager()
    cloze = manager.build_realtime_tts_tag(make_side("Text", constants.AnkiTTSFieldType.Cloze), "k")
    cloze_only = manager.build_realtime_tts_tag(make_side("Text", constants.AnkiTTSFieldType.ClozeOnly), "k")
    assert "SuperFreeTTS:cloze:Text" in cloze
    assert "SuperFreeTTS:cloze-only:Text" in cloze_only


def test_build_realtime_tts_tag_multiple_uses_first_voice():
    manager, hypertts = make_manager()
    side = make_side(multiple_voices=[SimpleNamespace(voice_id="first"), SimpleNamespace(voice_id="second")])
    manager.build_realtime_tts_tag(side, "k")
    hypertts.service_manager.locate_voice.assert_called_once_with("first")


def test_build_realtime_tts_tag_rejects_unknown_source_mode():
    manager, _ = make_manager()
    side = make_side()
    side.source = SimpleNamespace(mode="not-a-real-mode")
    with pytest.raises(Exception):
        manager.build_realtime_tts_tag(side, "k")


def test_extract_preset_supports_current_and_legacy_keys():
    manager, _ = make_manager()
    assert manager.extract_preset(["voice=SuperFreeTTS:Front", "superfreetts_preset=abc"]) == "abc"
    assert manager.extract_preset(["superfreetss_preset=old"]) == "old"


def test_extract_preset_rejects_missing_or_duplicate():
    manager, _ = make_manager()
    with pytest.raises(errors.TTSTagProcessingError):
        manager.extract_preset(["voice=SuperFreeTTS:Front"])
    with pytest.raises(errors.TTSTagProcessingError):
        manager.extract_preset(["superfreetts_preset=a", "superfreetts_preset=b"])


def test_get_realtime_side_config_routes_by_side_prefix():
    manager, hypertts = make_manager()
    hypertts.load_realtime_config.return_value = SimpleNamespace(front="F", back="B")
    assert manager.get_realtime_side_config("Front_name") == "F"
    assert manager.get_realtime_side_config("Back_name") == "B"
    assert hypertts.load_realtime_config.call_args_list[0].args == ("name",)


def test_card_template_has_tts_tag_finds_preset_and_strips_side():
    manager, _ = make_manager()
    note = MagicMock()
    note.note_type.return_value = {"tmpls": [{"qfmt": "hi\n{{tts en superfreetts_preset=Front_demo voices=x:F}}", "afmt": ""}]}
    assert manager.card_template_has_tts_tag(note, constants.AnkiCardSide.Front, 0) == "demo"


def test_card_template_has_tts_tag_returns_none_without_tag():
    manager, _ = make_manager()
    note = MagicMock()
    note.note_type.return_value = {"tmpls": [{"qfmt": "plain {{Front}}", "afmt": "plain {{Back}}"}]}
    assert manager.card_template_has_tts_tag(note, constants.AnkiCardSide.Back, 0) is None


def test_get_realtime_audio_processes_text_and_uses_realtime_context():
    manager, hypertts = make_manager()
    full, audio = manager.get_realtime_audio(make_side(), "<b>hello</b>")
    assert (full, audio) == ("/media/audio.mp3", "audio.mp3")
    args = hypertts.get_audio_file.call_args.args
    assert args[0] == "<b>hello</b>"  # processing disabled -> unchanged
    assert isinstance(args[2], context.AudioRequestContext)
    assert args[2].audio_request_reason == constants.AudioRequestReason.realtime


def test_get_realtime_audio_rejects_empty_text():
    manager, _ = make_manager()
    with pytest.raises(errors.SourceTextEmpty):
        manager.get_realtime_audio(make_side(), "")


def test_play_realtime_audio_tracks_usage_and_plays_sound():
    manager, hypertts = make_manager()
    manager.play_realtime_audio(make_side(), "hello")
    hypertts.usage_tracker.record_realtime_play.assert_called_once()
    hypertts.anki_utils.play_sound.assert_called_once_with("/media/audio.mp3")


def test_play_realtime_audio_still_plays_when_usage_tracking_fails():
    manager, hypertts = make_manager()
    hypertts.usage_tracker.record_realtime_play.side_effect = RuntimeError("tracker down")
    manager.play_realtime_audio(make_side(), "hello")
    hypertts.anki_utils.play_sound.assert_called_once()


def test_alter_tts_tag_strips_old_tags_then_appends():
    manager, _ = make_manager()
    note_model = {"tmpls": [{"qfmt": "old {{tts x}} text", "afmt": ""}]}
    updated = manager.alter_tts_tag_note_model(note_model, constants.AnkiCardSide.Front, 0, False, "{{tts new}}")
    assert updated["tmpls"][0]["qfmt"] == "old  text\n{{tts new}}"


def test_alter_tts_tag_clear_only_removes_tags():
    manager, _ = make_manager()
    note_model = {"tmpls": [{"qfmt": "old {{tts x}} text", "afmt": ""}]}
    updated = manager.alter_tts_tag_note_model(note_model, constants.AnkiCardSide.Front, 0, True, "")
    assert updated["tmpls"][0]["qfmt"] == "old  text"


def test_persist_realtime_config_writes_enabled_side_and_clears_disabled():
    manager, hypertts = make_manager()
    hypertts.save_realtime_config.return_value = "saved_key"
    front = make_side("Front", enabled=True)
    back = make_side("Back", enabled=False)
    model = config_models.RealtimeConfig()
    model.front = front
    model.back = back
    note = MagicMock()
    note.note_type.return_value = {"tmpls": [{"qfmt": "front", "afmt": "back {{tts old}}"}]}

    manager.persist_realtime_config_update_note_type(model, note, 0, None)

    hypertts.save_realtime_config.assert_called_once_with(model, None)
    hypertts.anki_utils.save_note_type_update.assert_called_once()
    saved_model = hypertts.anki_utils.save_note_type_update.call_args.args[0]
    assert "superfreetts_preset=Front_saved_key" in saved_model["tmpls"][0]["qfmt"]
    assert "{{tts" not in saved_model["tmpls"][0]["afmt"]
    hypertts.anki_utils.undo_tts_tag_start.assert_called_once()
    hypertts.anki_utils.undo_end.assert_called_once()


def test_remove_tts_tags_clears_both_sides():
    manager, hypertts = make_manager()
    note = MagicMock()
    note.note_type.return_value = {
        "tmpls": [{"qfmt": "q {{tts a}}", "afmt": "a {{tts b}}"}]
    }

    manager.remove_tts_tags(note, 0)

    saved_model = hypertts.anki_utils.save_note_type_update.call_args.args[0]
    assert saved_model["tmpls"][0]["qfmt"] == "q "
    assert saved_model["tmpls"][0]["afmt"] == "a "


def test_set_tts_tag_clear_only_does_not_build_tag():
    manager, _ = make_manager()
    note_model = {"tmpls": [{"qfmt": "q", "afmt": ""}]}
    updated = manager.set_tts_tag_note_model(make_side(), None, note_model, constants.AnkiCardSide.Front, 0, True)
    assert updated["tmpls"][0]["qfmt"] == "q"


def test_build_side_settings_key():
    manager, _ = make_manager()
    assert manager.build_side_settings_key(constants.AnkiCardSide.Front, "abc") == "Front_abc"


def test_render_card_template_extract_tts_tag_returns_extracted_tags():
    manager, hypertts = make_manager()
    side_model = make_side("Front", enabled=True)
    note = MagicMock()
    note.note_type.return_value = {"tmpls": [{"qfmt": "{{Front}}", "afmt": "{{Back}}"}]}
    card = MagicMock()
    card.question_av_tags.return_value = ["tag1"]
    hypertts.anki_utils.create_card_from_note.return_value = card
    hypertts.anki_utils.extract_tts_tags.return_value = ["parsed"]

    assert manager.render_card_template_extract_tts_tag(side_model, note, constants.AnkiCardSide.Front, 0) == ["parsed"]
    hypertts.anki_utils.extract_tts_tags.assert_called_once_with(["tag1"])
