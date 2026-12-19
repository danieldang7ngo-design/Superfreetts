import os

import aqt.qt

from . import component_kokoro_manager, component_supertonic_setup
from .. import component_mms_manager
from .. import constants
from . import engine_registry
from .. import gui_utils
from .. import i18n


# Hộp thoại cài của từng engine. Nhận trang Services (page) và service để
# gọi lại các bước có sẵn trên trang: điền đường dẫn vào ô cấu hình, xoá
# nhớ giọng, báo trang đã đổi.
def _open_kokoro_setup_dialog(page, service):
    dlg = component_kokoro_manager.KokoroInstallManager(page.dialog)
    if dlg.exec():
        engine_path = component_kokoro_manager._get_python_exe()
        if os.path.exists(engine_path):
            page._set_service_config_value_with_ui_sync(service.name, "engine_path", engine_path)


def _open_mms_setup_dialog(page, service):
    dlg = component_mms_manager.MmsInstallManager(page.dialog)
    dlg.exec()
    page.hypertts.service_manager.clear_voice_list_cache()
    page.model_change()

    from .mms_engine_manager import MmsEngineManager
    engine_path = MmsEngineManager.get_python_exe()
    if os.path.exists(engine_path):
        page._set_service_config_value_with_ui_sync(service.name, "engine_path", engine_path)


def _open_piper_setup_dialog(page, service):
    from . import component_piper_setup
    dlg = component_piper_setup.PiperSetupDialog(page.dialog)
    dlg.exec()
    # The executable_path config should point to the Python interpreter
    # that runs piper_runner.py, NOT the piper engine folder. On Linux
    # use the auto-detected system Python; on Windows the shared engine.
    from ..engine_manager import EngineManager
    python_path = EngineManager.get_python_exe()
    if python_path and os.path.exists(python_path):
        page._set_service_config_value_with_ui_sync(service.name, "executable_path", python_path)


def _open_supertonic_setup_dialog(page, service):
    dlg = component_supertonic_setup.SupertonicSetupDialog(page.dialog)
    dlg.exec()
    page.hypertts.service_manager.clear_voice_list_cache()
    page.model_change()
    from ..engine_manager import EngineManager
    engine_path = EngineManager.get_python_exe()
    if os.path.exists(engine_path):
        page._set_service_config_value_with_ui_sync(service.name, "engine_path", engine_path)
    if os.path.exists(constants.SUPERTONIC_CACHE_DIR):
        page._set_service_config_value_with_ui_sync(service.name, "cache_path", constants.SUPERTONIC_CACHE_DIR)
    if os.path.exists(constants.SUPERTONIC_CUSTOM_VOICES_DIR):
        page._set_service_config_value_with_ui_sync(service.name, "custom_voices_path", constants.SUPERTONIC_CUSTOM_VOICES_DIR)


# Tên engine -> hàm mở hộp thoại cài. Bảng này lấy khoá từ
# engine_registry.EXPENSIVE_SERVICES để chỉ có một nơi quyết định engine
# nào cần cài; thiếu hàm cho một tên trong danh sách sẽ làm import báo lỗi ngay.
_SETUP_HANDLERS = {
    "KokoroTTS": _open_kokoro_setup_dialog,
    "MmsTTS": _open_mms_setup_dialog,
    "PiperTTS": _open_piper_setup_dialog,
    "SupertonicTTS": _open_supertonic_setup_dialog,
}

SETUP_DIALOGS = {
    service_name: _SETUP_HANDLERS[service_name]
    for service_name in sorted(engine_registry.EXPENSIVE_SERVICES)
}


def get_setup_dialog(service_name):
    """Trả hàm mở hộp thoại của engine, hoặc None nếu tên lạ."""
    return SETUP_DIALOGS.get(service_name)


# Nút cài/hộp thoại cho từng ô tuỳ chọn kiểu 'file'.
def _add_kokoro_install_button(page, service, h_layout, lineedit, lang):
    install_btn = aqt.qt.QPushButton(i18n.get_text("button_install_kokoro", lang))

    def open_kokoro_manager(le=lineedit):
        dlg = component_kokoro_manager.KokoroInstallManager(page.dialog)
        if dlg.exec():
            default_path = component_kokoro_manager._get_python_exe()
            if os.path.exists(default_path):
                le.setText(default_path)

    install_btn.clicked.connect(lambda checked=False, le=lineedit: open_kokoro_manager(le))
    gui_utils.configure_primary_button(install_btn)
    h_layout.addWidget(install_btn)


def _add_mms_install_button(page, service, h_layout, lineedit, lang):
    install_mms_btn = aqt.qt.QPushButton(i18n.get_text("button_install_mms", lang))

    def open_mms_manager_inline(le=lineedit):
        from .. import component_mms_manager
        dlg = component_mms_manager.MmsInstallManager(page.dialog)
        dlg.exec()
        page.hypertts.service_manager.clear_voice_list_cache()
        page.model_change()
        from .mms_engine_manager import MmsEngineManager
        engine_path = MmsEngineManager.get_python_exe()
        if os.path.exists(engine_path):
            page._set_service_config_value_with_ui_sync(service.name, "engine_path", engine_path)

    install_mms_btn.clicked.connect(lambda checked=False, le=lineedit: open_mms_manager_inline(le))
    gui_utils.configure_primary_button(install_mms_btn)
    h_layout.addWidget(install_mms_btn)


def _add_piper_setup_button(page, service, h_layout, lineedit, lang):
    setup_btn = aqt.qt.QPushButton(i18n.get_text("button_setup_piper", lang))

    def open_piper_setup(le=lineedit):
        from . import component_piper_setup
        dlg = component_piper_setup.PiperSetupDialog(page.dialog)
        dlg.exec()
        if os.path.exists(constants.PIPER_ENGINE_DIR):
            le.setText(constants.PIPER_ENGINE_DIR)

    setup_btn.clicked.connect(lambda checked=False, le=lineedit: open_piper_setup(le))
    gui_utils.configure_primary_button(setup_btn)
    h_layout.addWidget(setup_btn)


def _add_supertonic_setup_button(page, service, h_layout, lineedit, lang):
    setup_btn = aqt.qt.QPushButton(i18n.get_text("button_setup_supertonic", lang))

    def open_supertonic_setup(le=lineedit):
        dlg = component_supertonic_setup.SupertonicSetupDialog(page.dialog)
        dlg.exec()
        from ..engine_manager import EngineManager
        engine_path = EngineManager.get_python_exe()
        if os.path.exists(engine_path):
            le.setText(engine_path)
        page.hypertts.service_manager.clear_voice_list_cache()
        page.model_change()

    setup_btn.clicked.connect(lambda checked=False, le=lineedit: open_supertonic_setup(le))
    gui_utils.configure_primary_button(setup_btn)
    h_layout.addWidget(setup_btn)


# Nút cài/hộp thoại cho từng ô tuỳ chọn kiểu 'directory'.
def _add_piper_model_buttons(page, service, h_layout, lineedit, lang):
    dl_btn = aqt.qt.QPushButton(i18n.get_text("button_manage_voices", lang))

    def open_downloader(le=lineedit):
        dest_dir = le.text()
        if not dest_dir:
            dest_dir = constants.PIPER_MODELS_DIR
            os.makedirs(dest_dir, exist_ok=True)
            le.setText(dest_dir)

        from .. import component_piper_manager
        dlg = component_piper_manager.PiperManagerDialog(page.dialog, dest_dir)
        dlg.exec()
        page.hypertts.service_manager.clear_voice_list_cache()

        page.model.set_service_enabled("PiperTTS", True)
        piper_cb = page.service_checkbox_map.get("PiperTTS")
        if piper_cb:
            piper_cb.setChecked(True)
        page.model_change()

    dl_btn.clicked.connect(lambda checked=False, le=lineedit: open_downloader(le))
    gui_utils.configure_secondary_button(dl_btn)

    setup_btn = aqt.qt.QPushButton(i18n.get_text("button_setup_piper", lang))

    def open_setup(le=lineedit):
        from . import component_piper_setup
        dlg = component_piper_setup.PiperSetupDialog(page.dialog)
        dlg.exec()
        if not le.text():
            le.setText(constants.PIPER_MODELS_DIR)
        page.hypertts.service_manager.clear_voice_list_cache()

        if os.path.exists(constants.PIPER_EXE_PATH):
            page.model.set_service_enabled("PiperTTS", True)
            piper_cb = page.service_checkbox_map.get("PiperTTS")
            if piper_cb:
                piper_cb.setChecked(True)
            page.model_change()

    setup_btn.clicked.connect(lambda checked=False, le=lineedit: open_setup(le))
    gui_utils.configure_primary_button(setup_btn)

    h_layout.addWidget(dl_btn)
    h_layout.addWidget(setup_btn)


def _add_supertonic_voice_button(page, service, h_layout, lineedit, lang):
    manage_btn = aqt.qt.QPushButton(i18n.get_text("button_manage_supertonic_voices", lang))

    def open_supertonic_voice_manager(le=lineedit):
        dest_dir = le.text() or constants.SUPERTONIC_CUSTOM_VOICES_DIR
        os.makedirs(dest_dir, exist_ok=True)
        le.setText(dest_dir)
        from .component_supertonic_voice_manager import SupertonicVoiceManagerDialog
        dlg = SupertonicVoiceManagerDialog(page.dialog, dest_dir)
        dlg.exec()
        page.hypertts.service_manager.clear_voice_list_cache()
        page.model_change()

    manage_btn.clicked.connect(lambda checked=False, le=lineedit: open_supertonic_voice_manager(le))
    gui_utils.configure_secondary_button(manage_btn)
    h_layout.addWidget(manage_btn)


FILE_SETUP_BUTTONS = {
    ("KokoroTTS", "engine_path"): _add_kokoro_install_button,
    ("MmsTTS", "engine_path"): _add_mms_install_button,
    ("PiperTTS", "executable_path"): _add_piper_setup_button,
    ("SupertonicTTS", "engine_path"): _add_supertonic_setup_button,
}

DIRECTORY_SETUP_BUTTONS = {
    ("PiperTTS", "models_path"): _add_piper_model_buttons,
    ("SupertonicTTS", "custom_voices_path"): _add_supertonic_voice_button,
}


class ServiceSetupMixin:

    def _open_setup_dialog_for_service(self, service):
        handler = get_setup_dialog(service.name)
        if handler is not None:
            handler(self, service)

    def _add_file_setup_button(self, service, key, h_layout, lineedit, lang):
        builder = FILE_SETUP_BUTTONS.get((service.name, key))
        if builder is not None:
            builder(self, service, h_layout, lineedit, lang)

    def _add_directory_setup_buttons(self, service, key, h_layout, lineedit, lang):
        builder = DIRECTORY_SETUP_BUTTONS.get((service.name, key))
        if builder is not None:
            builder(self, service, h_layout, lineedit, lang)
