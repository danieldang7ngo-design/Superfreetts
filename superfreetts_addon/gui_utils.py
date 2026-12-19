import os

import aqt
import aqt.qt

from . import version
from . import constants
from .core import errors

from .ui.gui_theme import (  # noqa: F401 - re-exported so callers and tests keep using gui_utils
    _PASTEL_CHIP_TEMPLATE,
    _SERVICES_TOKENS,
    _THEME_METRICS,
    _THEME_TEMPLATE,
    _THEME_TOKENS,
    _VIBRANT_PASTELS,
    _VIBRANT_PASTEL_TEMPLATE,
    _build_apple_stylesheet,
    _build_binance_stylesheet,
    _build_claude_stylesheet,
    _build_clay_stylesheet,
    _build_nintendo_stylesheet,
    _build_ollama_stylesheet,
    _build_services_extra_css,
    _build_theme_stylesheet,
    _build_vibrant_pastel_block,
    _build_vibrant_stylesheet,
    _theme_tokens,
)


_global_wheel_filter = None


class _NoWheelValueChangeFilter(aqt.qt.QObject):
    def eventFilter(self, obj, event):
        try:
            wheel_event_type = getattr(getattr(aqt.qt.QEvent, "Type", aqt.qt.QEvent), "Wheel")
            if event.type() != wheel_event_type:
                return False

            if isinstance(obj, aqt.qt.QComboBox):
                view = obj.view()
                if view is not None and view.isVisible():
                    return False
                event.ignore()
                return True

            abstract_spinbox = getattr(aqt.qt, "QAbstractSpinBox", None)
            if abstract_spinbox is not None and isinstance(obj, abstract_spinbox):
                event.ignore()
                return True
        except Exception:
            return False
        return False


def install_global_wheel_filter():
    """Prevent mouse-wheel scrolling from accidentally changing combo/spin values."""
    global _global_wheel_filter
    app = aqt.qt.QApplication.instance()
    if app is None or _global_wheel_filter is not None:
        return
    _global_wheel_filter = _NoWheelValueChangeFilter(app)
    app.installEventFilter(_global_wheel_filter)


def make_scroll_area(widget):
    scroll_area = aqt.qt.QScrollArea()
    scroll_area.setWidgetResizable(True)
    scroll_area.setFrameShape(aqt.qt.QFrame.Shape.NoFrame)
    scroll_area.setHorizontalScrollBarPolicy(aqt.qt.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll_area.setVerticalScrollBarPolicy(aqt.qt.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll_area.setWidget(widget)
    return scroll_area


class NonAliasedImage(aqt.qt.QWidget):
    def __init__(self, pixmap):
        aqt.qt.QWidget.__init__(self)
        self._pixmap = pixmap
        # self.setMinimumSize(self._pixmap.width(), self._pixmap.height())
        self.setFixedWidth(self._pixmap.width())
        self.setFixedHeight(self._pixmap.height())

    def paintEvent(self,event):
        painter = aqt.qt.QPainter(self)
        painter.setRenderHint(aqt.qt.QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(aqt.qt.QPainter.RenderHint.Antialiasing)
        painter.drawPixmap(self.rect(), self._pixmap)

def get_graphic(graphic_name):
    return NonAliasedImage(aqt.qt.QPixmap(get_graphics_path(graphic_name)))

def get_service_header_label(text):
    header = aqt.qt.QLabel(text)
    font = aqt.qt.QFont()
    font.setWeight(aqt.qt.QFont.Weight.DemiBold)
    font.setPointSize(11)
    header.setFont(font)
    return header


def get_large_checkbox_font():
    font2 = aqt.qt.QFont()
    font2.setPointSize(12)
    return font2

def get_large_combobox_font():
    font2 = aqt.qt.QFont()
    font2.setPointSize(10)
    return font2

def get_version_font():
    font2 = aqt.qt.QFont()
    font2.setPointSize(10)
    font2.setItalic(True)
    return font2        

def process_label_text(text):
    return text.replace('\n', '<br/>')


def get_graphics_path(filename):
    current_dir = os.path.dirname(__file__)
    root_dir = os.path.join(current_dir, os.pardir)
    
    is_dark = aqt.theme.is_dark() if hasattr(aqt, 'theme') and hasattr(aqt.theme, 'is_dark') else False
    
    full_path = os.path.join(root_dir, 'graphics', filename)
    
    if is_dark:
        # Check if a dark version exists (e.g., logo_dark.svg)
        base, ext = os.path.splitext(filename)
        dark_filename = f"{base}_dark{ext}"
        dark_path = os.path.join(root_dir, 'graphics', dark_filename)
        if os.path.exists(dark_path):
            full_path = dark_path
    
    # Check if the file exists
    if not os.path.exists(full_path):
        raise errors.MissingGraphicsFile(filename)
    
    return full_path

def configure_primary_button(button, min_height=32, min_width=100, font_size=9):
    button.setProperty("cssClass", "primaryButton")
    button.setMinimumHeight(min_height)
    button.setMinimumWidth(min_width)
    font_large = aqt.qt.QFont()
    font_large.setBold(True)
    font_large.setPointSize(font_size)
    button.setFont(font_large)


def configure_secondary_button(button, min_height=30, min_width=80, font_size=9):
    button.setProperty("cssClass", "secondaryButton")
    button.setMinimumHeight(min_height)
    button.setMinimumWidth(min_width)
    font_btn = aqt.qt.QFont()
    font_btn.setPointSize(font_size)
    button.setFont(font_btn)

def configure_pastel_button(button, style_name="emerald", min_height=34, min_width=80, font_size=10, is_primary=False):
    """
    Apply a pastel vibrant block style to a button.
    Available styles: 'emerald', 'blue', 'rose', 'amber', 'purple'.
    """
    css_class = f"btnPastel{style_name.capitalize()}"
    button.setProperty("cssClass", css_class)
    button.setMinimumHeight(min_height)
    button.setMinimumWidth(min_width)
    font_btn = aqt.qt.QFont()
    if is_primary:
        font_btn.setBold(True)
    font_btn.setPointSize(font_size)
    button.setFont(font_btn)
    button.style().unpolish(button)
    button.style().polish(button)


def get_status_badge(text, bg_color=None, text_color=None, css_class=None):
    """Return a compact rounded QLabel suitable for 'Free', 'Recommended', etc.

    Prefer ``css_class`` (a themed selector defined in the active theme's
    stylesheet) over raw ``bg_color``/``text_color`` so the badge follows the
    selected UI theme. The raw colors remain as a fallback for callers that do
    not pass a css_class.
    """
    label = aqt.qt.QLabel(text)
    if css_class is not None:
        label.setProperty("cssClass", css_class)
    else:
        # Use Emerald theme for success/positive badges by default
        bg = bg_color or constants.COLOR_ACCENT_LIGHT
        fg = text_color or constants.COLOR_ACCENT_DARK
        label.setStyleSheet(f"""
            QLabel {{
                background-color: {bg};
                color: {fg};
                border-radius: 10px;
                padding: 2px 10px;
                font-size: 10px;
                font-weight: 600;
            }}
        """)
    label.setFixedHeight(20)
    label.setContentsMargins(0, 0, 0, 0)
    label.setAlignment(aqt.qt.Qt.AlignmentFlag.AlignCenter)
    return label

def get_superfreetts_label_header(superfreetts_pro_enabled, variant='adaptive'):
    hlayout = aqt.qt.QHBoxLayout()

    # Determine text color based on variant
    if variant == 'white':
        text_color = 'white'
    # Use the new SVG logo instead of text
    logo_widget = get_graphic(constants.GRAPHICS_LITE_BANNER)

    version_label = aqt.qt.QLabel('v' + version.ANKI_SUPER_FREE_TTS_VERSION)
    version_label.setFont(get_version_font())
    
    # Adaptive text color for version label
    is_dark = aqt.theme.is_dark() if hasattr(aqt, 'theme') and hasattr(aqt.theme, 'is_dark') else False
    text_color = "#F8FAFC" if is_dark else "#0F172A"
    version_label.setStyleSheet(f'color: {text_color}; background: transparent; border: none;')

    hlayout.addWidget(logo_widget)
    hlayout.addWidget(version_label)
    hlayout.addStretch()
    return hlayout


def is_night_mode() -> bool:
    """Helper to check if Anki is currently in night mode."""
    if hasattr(aqt, 'theme') and hasattr(aqt.theme, 'theme_manager'):
        return getattr(aqt.theme.theme_manager, 'night_mode', False)
    elif hasattr(aqt, 'theme') and hasattr(aqt.theme, 'is_dark'):
        return aqt.theme.is_dark()
    return False

# Current active UI theme. Set at addon startup and whenever preferences are saved.
_active_theme = "vibrant"

VALID_THEMES = ("vibrant", "ollama", "apple", "nintendo", "binance", "clay", "claude")


def set_active_theme(theme: str) -> None:
    """Set the active UI theme. Invalid values fall back to vibrant."""
    global _active_theme
    _active_theme = theme if theme in VALID_THEMES else "vibrant"


def get_active_theme() -> str:
    return _active_theme


def get_dynamic_stylesheet() -> str:
    """Returns the unified stylesheet for the active theme."""
    dark = is_night_mode()
    return _build_theme_stylesheet(_active_theme, dark) + _build_services_extra_css(_active_theme, dark)
