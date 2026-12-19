"""Logic tests for WorkflowDialog: preset list editing, dropdown, save/validate gates."""

import os
import sys
from unittest.mock import MagicMock

import pytest

from tests import mock_anki

mock_anki.mock_all()

addon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, addon_dir)
sys.path.insert(0, os.path.join(addon_dir, "external"))

from superfreetts_addon.batch import component_workflow as cw
from superfreetts_addon.config import config_models
from superfreetts_addon.core import errors

USER_ROLE = cw.aqt.qt.Qt.ItemDataRole.UserRole


class FakeItem:
    def __init__(self, text="", data=None):
        self._text = text
        self._data = {}
        if data is not None:
            self._data[USER_ROLE] = data

    def text(self):
        return self._text

    def setText(self, text):
        self._text = text

    def setData(self, role, value):
        self._data[role] = value

    def data(self, role):
        return self._data.get(role)


class FakeListWidget:
    def __init__(self):
        self.items = []
        self._row = -1
        self.selected = []

    def addItem(self, item):
        self.items.append(item)

    def count(self):
        return len(self.items)

    def item(self, index):
        return self.items[index]

    def currentRow(self):
        return self._row if self.items else -1

    def setCurrentRow(self, row):
        self._row = row

    def takeItem(self, row):
        return self.items.pop(row)

    def insertItem(self, row, item):
        self.items.insert(row, item)

    def clear(self):
        self.items = []
        self._row = -1

    def selectedItems(self):
        return self.selected


class FakeCombo:
    def __init__(self):
        self.entries = []
        self.index = -1

    def clear(self):
        self.entries = []
        self.index = -1

    def addItem(self, text, data):
        self.entries.append((text, data))

    def count(self):
        return len(self.entries)

    def setCurrentIndex(self, index):
        self.index = index

    def currentIndex(self):
        return self.index

    def itemData(self, index):
        if 0 <= index < len(self.entries):
            return self.entries[index][1]
        return None


def bare_dialog():
    dialog = cw.WorkflowDialog.__new__(cw.WorkflowDialog)
    dialog.hypertts = MagicMock()
    dialog.hypertts.get_ui_language.return_value = "en"
    dialog.hypertts.get_workflow_list.return_value = []
    dialog.hypertts.workflow_exists.return_value = False
    dialog.hypertts.anki_utils.get_uuid.return_value = "uuid-new"
    dialog.note_id_list = [1, 2, 3]
    dialog.current_batch_status = None
    dialog.workflow_cancelled = False
    dialog.workflow_running = False
    dialog.skip_close_prompt = False
    dialog.current_preset_name = ""
    dialog.current_preset_index = 0
    dialog.total_presets = 0
    dialog.workflow_model = None
    dialog.model_changed = False
    dialog.last_saved_workflow_id = None
    dialog.combobox_suspend_events = False
    dialog.workflow_failure_records = []
    dialog.failed_note_ids_to_tag = []
    dialog.pending_generated_audio = {}
    dialog.workflow_operation = None
    dialog.apply_workflow_indices = []
    dialog.workflow_list = FakeListWidget()
    dialog.available_list = FakeListWidget()
    dialog.workflow_name_combobox = FakeCombo()
    for name in (
        "add_button", "remove_button", "up_button", "down_button", "clear_button",
        "run_button", "apply_selected_button", "apply_all_button", "stop_button",
        "close_button", "new_button", "open_button", "save_button", "duplicate_button",
        "rename_button", "delete_button",
    ):
        setattr(dialog, name, MagicMock())
    dialog._on_all_notes_loaded = MagicMock()
    return dialog


@pytest.fixture
def fake_items(monkeypatch):
    monkeypatch.setattr(cw.aqt.qt, "QListWidgetItem", FakeItem)


def make_model(dialog, name="Workflow A", preset_ids=("p1", "p2")):
    model = config_models.WorkflowConfig(dialog.hypertts.anki_utils)
    model.name = name
    model.preset_ids = list(preset_ids)
    return model


def fill_workflow_list(dialog, preset_ids):
    dialog.workflow_list.clear()
    for index, preset_id in enumerate(preset_ids):
        dialog.workflow_list.addItem(FakeItem(f"Preset {preset_id}", preset_id))


def test_get_model_reads_preset_order_from_list():
    dialog = bare_dialog()
    dialog.workflow_model = make_model(dialog)
    fill_workflow_list(dialog, ["b", "a", "c"])

    assert dialog.get_model().preset_ids == ["b", "a", "c"]


def test_get_model_without_model_raises():
    dialog = bare_dialog()
    with pytest.raises(errors.HyperTTSError):
        dialog.get_model()


def test_load_model_clears_pending_audio_and_resets_dirty(fake_items):
    dialog = bare_dialog()
    dialog.pending_generated_audio = {0: object()}
    dialog.hypertts.preset_exists.return_value = True
    dialog.hypertts.get_preset_name.side_effect = lambda preset_id: f"name-{preset_id}"
    model = make_model(dialog, preset_ids=["p1", "p2"])

    dialog.load_model(model)

    assert dialog.pending_generated_audio == {}
    assert dialog.model_changed is False
    assert [item.data(USER_ROLE) for item in dialog.workflow_list.items] == ["p1", "p2"]
    assert dialog.workflow_list.items[0].text() == "name-p1"
    dialog.hypertts.get_workflow_list.return_value = []
    assert dialog.workflow_name_combobox.count() == 1
    assert dialog.workflow_name_combobox.itemData(0) == cw.UNSAVED_NEW_WORKFLOW


def test_new_workflow_uses_next_name(fake_items):
    dialog = bare_dialog()
    dialog.hypertts.get_next_workflow_name.return_value = "Workflow 7"

    dialog.new_workflow()

    assert dialog.workflow_model.name == "Workflow 7"
    assert dialog.model_changed is True
    dialog.delete_button.setEnabled.assert_called_with(False)


def test_new_workflow_after_delete_resets_uuid_and_clears_presets(fake_items):
    dialog = bare_dialog()
    dialog.hypertts.get_next_workflow_name.return_value = "Fresh"
    dialog.workflow_model = make_model(dialog)
    dialog.workflow_model.uuid = "old-uuid"

    dialog.new_workflow_after_delete()

    assert dialog.workflow_model.uuid == "uuid-new"
    assert dialog.workflow_model.preset_ids == []
    assert dialog.workflow_model.name == "Fresh"


def test_load_workflow_enables_delete_button():
    dialog = bare_dialog()
    dialog.hypertts.load_workflow.return_value = make_model(dialog)
    dialog.load_model = MagicMock()

    dialog.load_workflow("wf-1")

    dialog.hypertts.load_workflow.assert_called_once_with("wf-1")
    dialog.delete_button.setEnabled.assert_called_with(True)


def test_choose_existing_workflow_returns_id():
    dialog = bare_dialog()
    dialog.hypertts.get_workflow_list.return_value = [
        config_models.WorkflowInfo("id-1", "One"),
        config_models.WorkflowInfo("id-2", "Two"),
    ]
    dialog.hypertts.anki_utils.ask_user_choose_from_list.return_value = (1, 1)

    assert dialog.choose_existing_workflow("Open") == "id-2"


def test_choose_existing_workflow_raises_when_none_saved():
    dialog = bare_dialog()
    with pytest.raises(errors.HyperTTSError):
        dialog.choose_existing_workflow("Open")


def test_choose_existing_workflow_cancel_returns_none():
    dialog = bare_dialog()
    dialog.hypertts.get_workflow_list.return_value = [config_models.WorkflowInfo("id-1", "One")]
    dialog.hypertts.anki_utils.ask_user_choose_from_list.return_value = (0, 0)

    assert dialog.choose_existing_workflow("Open") is None


def test_add_selected_presets_appends_and_marks_dirty(fake_items):
    dialog = bare_dialog()
    dialog.workflow_model = make_model(dialog, preset_ids=[])
    dialog.available_list.selected = [FakeItem("Preset A", "pa"), FakeItem("Preset B", "pb")]

    dialog.add_selected_presets()

    assert [item.data(USER_ROLE) for item in dialog.workflow_list.items] == ["pa", "pb"]
    assert dialog.model_changed is True


def test_remove_selected_preset_takes_current_row(fake_items):
    dialog = bare_dialog()
    fill_workflow_list(dialog, ["a", "b", "c"])
    dialog.workflow_list.setCurrentRow(1)

    dialog.remove_selected_preset()

    assert [item.data(USER_ROLE) for item in dialog.workflow_list.items] == ["a", "c"]


def test_remove_selected_preset_without_selection_is_noop(fake_items):
    dialog = bare_dialog()
    fill_workflow_list(dialog, ["a"])
    dialog.workflow_list.setCurrentRow(-1)

    dialog.remove_selected_preset()

    assert dialog.workflow_list.count() == 1


def test_move_selected_preset_down_and_up(fake_items):
    dialog = bare_dialog()
    fill_workflow_list(dialog, ["a", "b", "c"])
    dialog.workflow_list.setCurrentRow(0)

    dialog.move_selected_preset(1)
    assert [i.data(USER_ROLE) for i in dialog.workflow_list.items] == ["b", "a", "c"]
    assert dialog.workflow_list.currentRow() == 1

    dialog.move_selected_preset(-1)
    assert [i.data(USER_ROLE) for i in dialog.workflow_list.items] == ["a", "b", "c"]


def test_move_selected_preset_at_edges_is_noop(fake_items):
    dialog = bare_dialog()
    fill_workflow_list(dialog, ["a", "b"])
    dialog.workflow_list.setCurrentRow(0)
    dialog.move_selected_preset(-1)
    assert [i.data(USER_ROLE) for i in dialog.workflow_list.items] == ["a", "b"]

    dialog.workflow_list.setCurrentRow(-1)
    dialog.move_selected_preset(1)
    assert [i.data(USER_ROLE) for i in dialog.workflow_list.items] == ["a", "b"]


def test_clear_workflow_empties_list(fake_items):
    dialog = bare_dialog()
    dialog.workflow_model = make_model(dialog)
    fill_workflow_list(dialog, ["a"])

    dialog.clear_workflow()

    assert dialog.workflow_list.count() == 0
    assert dialog.model_changed is True


def test_refresh_button_states_running_locks_editing(fake_items):
    dialog = bare_dialog()
    fill_workflow_list(dialog, ["a"])
    dialog.workflow_running = True

    dialog.refresh_button_states()

    dialog.run_button.setEnabled.assert_called_with(False)
    dialog.stop_button.setEnabled.assert_called_with(True)
    dialog.close_button.setEnabled.assert_called_with(False)
    dialog.new_button.setEnabled.assert_called_with(False)
    dialog.delete_button.setEnabled.assert_called_with(False)


def test_refresh_button_states_idle_with_items(fake_items):
    dialog = bare_dialog()
    fill_workflow_list(dialog, ["a"])
    dialog.hypertts.get_workflow_list.return_value = [config_models.WorkflowInfo("id", "Saved")]
    dialog.model_changed = True

    dialog.refresh_button_states()

    dialog.run_button.setEnabled.assert_called_with(True)
    dialog.open_button.setEnabled.assert_called_with(True)
    dialog.save_button.setEnabled.assert_called_with(True)
    dialog.stop_button.setEnabled.assert_called_with(False)
    dialog.close_button.setEnabled.assert_called_with(True)


def test_refresh_button_states_pending_audio_buttons(fake_items):
    dialog = bare_dialog()
    fill_workflow_list(dialog, ["a", "b"])
    dialog.pending_generated_audio = {1: {"audio": True}}
    dialog.workflow_list.setCurrentRow(1)

    dialog.refresh_button_states()

    dialog.apply_selected_button.setEnabled.assert_called_with(True)
    dialog.apply_all_button.setEnabled.assert_called_with(True)


def test_validate_workflow_for_run_blocks_missing_presets(fake_items):
    dialog = bare_dialog()
    dialog.workflow_model = make_model(dialog)
    fill_workflow_list(dialog, ["p1", "p2"])
    dialog.hypertts.get_missing_workflow_preset_ids.return_value = ["p2"]

    with pytest.raises(errors.HyperTTSError) as info:
        dialog.validate_workflow_for_run()
    assert "p2" in str(info.value)


def test_validate_workflow_for_run_returns_model(fake_items):
    dialog = bare_dialog()
    dialog.workflow_model = make_model(dialog)
    fill_workflow_list(dialog, ["p1"])
    dialog.hypertts.get_missing_workflow_preset_ids.return_value = []

    assert dialog.validate_workflow_for_run() is dialog.workflow_model


def test_save_workflow_persists_and_selects_saved_entry(fake_items):
    dialog = bare_dialog()
    dialog.workflow_model = make_model(dialog)
    fill_workflow_list(dialog, ["p1"])
    dialog.hypertts.get_workflow_list.return_value = [
        config_models.WorkflowInfo(dialog.workflow_model.uuid, dialog.workflow_model.name)
    ]

    dialog.save_workflow()

    dialog.hypertts.save_workflow.assert_called_once_with(dialog.workflow_model)
    assert dialog.model_changed is False
    assert dialog.last_saved_workflow_id == dialog.workflow_model.uuid
    assert dialog.workflow_name_combobox.index == 0


def test_save_workflow_if_changed_skips_clean_model():
    dialog = bare_dialog()
    dialog.model_changed = False
    dialog.save_workflow = MagicMock()

    dialog.save_workflow_if_changed()

    dialog.hypertts.anki_utils.ask_user.assert_not_called()
    dialog.save_workflow.assert_not_called()


def test_save_workflow_if_changed_asks_and_saves():
    dialog = bare_dialog()
    dialog.model_changed = True
    dialog.hypertts.anki_utils.ask_user.return_value = True
    dialog.save_workflow = MagicMock()

    dialog.save_workflow_if_changed()

    dialog.save_workflow.assert_called_once()


def test_save_workflow_if_changed_respects_decline():
    dialog = bare_dialog()
    dialog.model_changed = True
    dialog.hypertts.anki_utils.ask_user.return_value = False
    dialog.save_workflow = MagicMock()

    dialog.save_workflow_if_changed()

    dialog.save_workflow.assert_not_called()


def test_update_workflow_dropdown_marks_unsaved_when_name_differs():
    dialog = bare_dialog()
    dialog.hypertts.get_workflow_list.return_value = [
        config_models.WorkflowInfo("id-1", "Saved name")
    ]

    dialog.update_workflow_dropdown("Different name", "id-1")

    assert dialog.workflow_name_combobox.count() == 2
    assert dialog.workflow_name_combobox.itemData(1) == cw.UNSAVED_NEW_WORKFLOW
    assert dialog.workflow_name_combobox.index == 1
    assert dialog.combobox_suspend_events is False


def test_workflow_combobox_changed_ignored_when_suspended_or_running():
    dialog = bare_dialog()
    dialog.load_workflow = MagicMock()
    dialog.combobox_suspend_events = True
    dialog.workflow_combobox_changed(0)
    dialog.combobox_suspend_events = False
    dialog.workflow_running = True
    dialog.workflow_combobox_changed(0)

    dialog.load_workflow.assert_not_called()


def test_workflow_combobox_changed_loads_other_saved_workflow(fake_items):
    dialog = bare_dialog()
    dialog.workflow_model = make_model(dialog)
    dialog.workflow_model.uuid = "current"
    dialog.workflow_name_combobox.entries = [("Other", "other")]
    dialog.save_workflow_if_changed = MagicMock()
    dialog.load_workflow = MagicMock()

    dialog.workflow_combobox_changed(0)

    dialog.save_workflow_if_changed.assert_called_once()
    dialog.load_workflow.assert_called_once_with("other")


def test_workflow_combobox_changed_ignores_unsaved_entry():
    dialog = bare_dialog()
    dialog.workflow_name_combobox.entries = [("New", cw.UNSAVED_NEW_WORKFLOW)]
    dialog.load_workflow = MagicMock()

    dialog.workflow_combobox_changed(0)

    dialog.load_workflow.assert_not_called()


def test_workflow_item_text_missing_and_ready_states():
    dialog = bare_dialog()
    dialog.hypertts.preset_exists.return_value = False
    assert "missing" in dialog._workflow_item_text("p1").lower() or "p1" in dialog._workflow_item_text("p1")

    dialog.hypertts.preset_exists.return_value = True
    dialog.hypertts.get_preset_name.return_value = "My preset"
    dialog.pending_generated_audio = {1: {"audio": True}}
    assert dialog._workflow_item_text("p1", 0) == "My preset"
    assert dialog._workflow_item_text("p1", 1) != "My preset"


def test_refresh_workflow_item_labels_rewrites_text(fake_items):
    dialog = bare_dialog()
    dialog.hypertts.preset_exists.return_value = True
    dialog.hypertts.get_preset_name.return_value = "Readable"
    fill_workflow_list(dialog, ["p1", "p2"])
    dialog.pending_generated_audio = {1: {"audio": True}}

    dialog.refresh_workflow_item_labels()

    assert dialog.workflow_list.items[0].text() == "Readable"
    assert dialog.workflow_list.items[1].text() != "Readable"
