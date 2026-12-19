"""
Settings dialog for Super Free TTS.

Layout:
  - Sidebar navigation: Services, Preferences, Changes, Donation, About
  - Shared Save/Cancel buttons
"""

import aqt.qt

from . import component_about
from . import component_changes
from . import component_donation
from . import component_preferences
from ..engines import component_services
from . import component_usage
from ..config import config_models
from .. import gui_utils
from .. import i18n
from .. import logging_utils

logger = logging_utils.get_child_logger(__name__)

# One row per sidebar tab, in display order.
# name:       attribute prefix (btn_<name>, <name>_container, <name>_page)
# label_key:  i18n key name for the sidebar button text (read by tests)
# label:      callable(lang) -> button text; keeps get_text("...") literal for i18n_audit
# needs_dialog: True -> page_class(hypertts, self), False -> page_class(hypertts)
# model_getter: method on hypertts whose return value goes to page.load_model(),
#               or None when the page does not load a model
# draw_kwargs: keyword arguments passed to page.draw()
SETTINGS_TABS = (
    {
        "name": "services",
        "label_key": "tab_services",
        "label": lambda lang: i18n.get_text("tab_services", lang),
        "page_class": component_services.ServicesPage,
        "needs_dialog": True,
        "model_getter": "get_configuration",
        "draw_kwargs": {"show_action_buttons": False},
    },
    {
        "name": "preferences",
        "label_key": "tab_preferences",
        "label": lambda lang: i18n.get_text("tab_preferences", lang),
        "page_class": component_preferences.PreferencesPage,
        "needs_dialog": True,
        "model_getter": "get_preferences",
        "draw_kwargs": {"show_action_buttons": False},
    },
    {
        "name": "changes",
        "label_key": "tab_changes",
        "label": lambda lang: i18n.get_text("tab_changes", lang),
        "page_class": component_changes.ChangesPage,
        "needs_dialog": False,
        "model_getter": None,
        "draw_kwargs": {},
    },
    {
        "name": "donation",
        "label_key": "tab_donation",
        "label": lambda lang: i18n.get_text("tab_donation", lang),
        "page_class": component_donation.DonationPage,
        "needs_dialog": False,
        "model_getter": None,
        "draw_kwargs": {},
    },
    {
        "name": "about",
        "label_key": "tab_about",
        "label": lambda lang: i18n.get_text("tab_about", lang),
        "page_class": component_about.AboutPage,
        "needs_dialog": False,
        "model_getter": None,
        "draw_kwargs": {},
    },
    {
        "name": "usage",
        "label_key": "tab_usage",
        "label": lambda lang: i18n.get_text("tab_usage", lang),
        "page_class": component_usage.UsagePage,
        "needs_dialog": False,
        "model_getter": None,
        "draw_kwargs": {},
    },
)


class SettingsDialog(aqt.qt.QDialog):
    def __init__(self, hypertts, initial_tab=0, parent=None):
        super().__init__(parent)
        self.hypertts = hypertts
        self.initial_tab = initial_tab if initial_tab in range(len(SETTINGS_TABS)) else 0
        self._saved_once = False
        self._initial_snapshot = None

        self.setUpdatesEnabled(False)
        self.setWindowFlag(aqt.qt.Qt.WindowType.WindowMinMaxButtonsHint, True)

        for tab in SETTINGS_TABS:
            page_class = tab["page_class"]
            if tab["needs_dialog"]:
                page = page_class(hypertts, self)
            else:
                page = page_class(hypertts)
            model_getter = tab["model_getter"]
            if model_getter is not None:
                page.load_model(getattr(hypertts, model_getter)())
            setattr(self, f"{tab['name']}_page", page)

        self._page_buttons = []
        self._page_built = set()

        self.setupUi()
        self.setStyleSheet(self._get_stylesheet())
        self.setUpdatesEnabled(True)
        aqt.qt.QTimer.singleShot(0, self._deferred_snapshot)

    def _get_stylesheet(self):
        from .. import gui_utils
        return gui_utils.get_dynamic_stylesheet()

    def refresh_stylesheet(self):
        """Re-apply the stylesheet so theme changes appear immediately."""
        self.setUpdatesEnabled(False)
        self.setStyleSheet(self._get_stylesheet())
        # Force style re-evaluation on the whole dialog so cached widget
        # styles from the previous theme are replaced.
        style = self.style()
        for widget in self.findChildren(aqt.qt.QWidget):
            style.unpolish(widget)
            style.polish(widget)
        self.setUpdatesEnabled(True)

    def _deferred_snapshot(self):
        self._initial_snapshot = self._capture_snapshot()

    def setupUi(self):
        lang = self.hypertts.get_ui_language()
        self.setWindowTitle(i18n.get_text("unified_settings_title", lang))
        self.setMinimumSize(420, 360)
        self.resize(900, 700)

        main_layout = aqt.qt.QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(12)

        body_layout = aqt.qt.QHBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(14)

        sidebar = aqt.qt.QWidget()
        sidebar.setProperty("cssClass", "sidebarPanel")
        sidebar_layout = aqt.qt.QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(8, 18, 8, 8)
        sidebar_layout.setSpacing(8)

        self._page_buttons = []
        for tab in SETTINGS_TABS:
            button = self._create_sidebar_button(tab["label"](lang))
            setattr(self, f"btn_{tab['name']}", button)
            self._page_buttons.append(button)

        for btn in self._page_buttons:
            sidebar_layout.addWidget(btn)
        sidebar_layout.addStretch()

        sidebar_scroll = aqt.qt.QScrollArea()
        sidebar_scroll.setWidgetResizable(True)
        sidebar_scroll.setFrameShape(aqt.qt.QFrame.Shape.NoFrame)
        sidebar_scroll.setHorizontalScrollBarPolicy(aqt.qt.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sidebar_scroll.setWidget(sidebar)
        sidebar_scroll.setMinimumWidth(130)
        sidebar_scroll.setMaximumWidth(220)

        body_layout.addWidget(sidebar_scroll)

        self.pages = aqt.qt.QStackedWidget()
        for tab in SETTINGS_TABS:
            container = self._build_page_container()
            setattr(self, f"{tab['name']}_container", container)
            self.pages.addWidget(container)
        body_layout.addWidget(self.pages, 1)

        main_layout.addLayout(body_layout, 1)

        button_layout = aqt.qt.QHBoxLayout()
        button_layout.setContentsMargins(0, 6, 0, 0)
        button_layout.setSpacing(8)

        self.save_button = aqt.qt.QPushButton(i18n.get_text("button_save", lang))
        self.cancel_button = aqt.qt.QPushButton(i18n.get_text("button_cancel", lang))
        gui_utils.configure_primary_button(self.save_button, min_height=40, min_width=100, font_size=11)
        gui_utils.configure_secondary_button(self.cancel_button, min_height=40, min_width=100, font_size=11)
        self.save_button.clicked.connect(self.save_and_close)
        self.cancel_button.clicked.connect(self.cancel)
        button_layout.addStretch()
        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.cancel_button)
        main_layout.addLayout(button_layout)

        for index, tab in enumerate(SETTINGS_TABS):
            button = getattr(self, f"btn_{tab['name']}")
            button.clicked.connect(
                lambda _checked=False, page_index=index: self.switch_page(page_index)
            )

        self.switch_page(self.initial_tab)

    def _build_page_container(self):
        container = aqt.qt.QWidget()
        layout = aqt.qt.QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        return container

    def _create_sidebar_button(self, label):
        btn = aqt.qt.QPushButton(label)
        btn.setFlat(True)
        btn.setCursor(aqt.qt.Qt.CursorShape.PointingHandCursor)
        btn.setProperty("cssClass", "tocButtonInactive")
        return btn

    def _mark_active_button(self, active_index):
        for index, btn in enumerate(self._page_buttons):
            btn.setProperty("cssClass", "tocButtonActive" if index == active_index else "tocButtonInactive")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _ensure_page_built(self, index):
        if index in self._page_built:
            return
        if 0 <= index < len(SETTINGS_TABS):
            tab = SETTINGS_TABS[index]
            page = getattr(self, f"{tab['name']}_page")
            container = getattr(self, f"{tab['name']}_container")
            page.draw(container.layout(), **tab["draw_kwargs"])
        self._page_built.add(index)

    def switch_page(self, index):
        self._ensure_page_built(index)
        self.pages.setCurrentIndex(index)
        self._mark_active_button(index)

    def _capture_snapshot(self):
        config = self.services_page.get_model()
        prefs = self.preferences_page.get_model()
        return (
            config_models.serialize_configuration(config),
            config_models.serialize_preferences(prefs),
        )

    def _has_unsaved_changes(self):
        if self._initial_snapshot is None:
            return False
        return self._capture_snapshot() != self._initial_snapshot

    def _confirm_discard_if_needed(self):
        lang = self.hypertts.get_ui_language()
        if not self._has_unsaved_changes():
            return True
        return self.hypertts.anki_utils.ask_user(
            i18n.get_text("unified_settings_discard_changes", lang),
            self,
        )

    def save_and_close(self):
        try:
            lang = self.hypertts.get_ui_language()
            logger.info("Settings dialog: saving configuration and preferences...")

            self.hypertts.save_configuration(self.services_page.get_model())
            self.hypertts.save_preferences(self.preferences_page.get_model())

            self._saved_once = True
            self._initial_snapshot = self._capture_snapshot()
            self.hypertts.anki_utils.tooltip_message(
                i18n.get_text("unified_settings_saved_toast", lang)
            )
            self.accept()
        except Exception as e:
            logger.error(f"Error saving settings: {e}", exc_info=True)
            self.hypertts.anki_utils.critical_message(
                f"Error saving settings:\n{str(e)}",
                self,
            )

    def cancel(self):
        if self._confirm_discard_if_needed():
            self.reject()

    def closeEvent(self, event):
        if self._confirm_discard_if_needed():
            event.accept()
        else:
            event.ignore()


# Backward-compatible alias for older imports.
UnifiedSettingsDialog = SettingsDialog
