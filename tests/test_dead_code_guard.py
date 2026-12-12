"""Regression guard for the 26.12.2 dead-code cleanup.

The 26.12.2 release removed seven vendored packages, 52 ``constants.py``
constants, 14 ``batch_constants.py`` constants and a batch of functions,
classes and methods that nothing called. These tests fail if any of them
come back, so the cleanup cannot silently regress.

Only ``pathlib`` and ``re`` are used on purpose: the guard reads the source
tree as text and never imports the add-on, so it stays independent of the
Anki mock and of the modules it is guarding.

Note on string-composed names: some helpers are looked up by a name built at
run time (``_build_{theme}_stylesheet`` in ``gui_utils.py``), so a fresh
"nothing references this name" grep can be wrong. Those composed helpers were
kept; when declaring a name as unused, grep the composed prefix too.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ADDON_DIR = REPO_ROOT / "superfreetts_addon"
EXTERNAL_DIR = REPO_ROOT / "external"

# Vendored packages deleted in 26.12.2.
REMOVED_VENDORED = [
    "databind",
    "nr",
    "typeapi",
    "dateutil",
    "deprecated",
    "wrapt",
    "six.py",
]

# Same list expressed as importable module names ("six.py" -> "six").
REMOVED_MODULES = ["databind", "nr", "typeapi", "dateutil", "deprecated", "wrapt", "six"]

# Constants deleted from constants.py (52).
REMOVED_CONSTANTS = [
    "BATCH_CONFIG_NEW",
    "CLIENT_NAME",
    "CLOUDLANGUAGETOOLS_API_BASE_URL",
    "COLOR_GRADIENT_PURPLE_HOVER_END",
    "COLOR_GRADIENT_PURPLE_PRESSED_START",
    "COLOR_GRADIENT_PURPLE_START",
    "COLOR_PRIMARY_DISABLED",
    "COLOR_PRIMARY_LIGHT",
    "CONFIG_DEFAULT_PRESETS",
    "CONFIG_KEYBOARD_SHORTCUTS",
    "CONFIG_LAST_USED_BATCH",
    "DIALOG_ID_CHDOOSE_EASY_ADVANCED",
    "DIALOG_ID_EASY",
    "DIALOG_ID_SERVICES_CONFIGURATION",
    "ENABLE_SENTRY_CRASH_REPORTING",
    "GRAPHICS_PRO_BANNER",
    "GRAPHICS_SERVICE_COMPATIBLE",
    "GRAPHICS_SERVICE_ENABLED",
    "GUI_COLLECTION_DIALOG_TITLE",
    "GUI_CONFIGURATION_DIALOG_TITLE",
    "GUI_EASY_DIALOG_TITLE",
    "GUI_PREFERENCES_DIALOG_TITLE",
    "GUI_REALTIME_DIALOG_TITLE",
    "GUI_TEXT_CHOICE_ADVANCED_MODE",
    "GUI_TEXT_CHOICE_EASY_ADVANCED_BOTTOM",
    "GUI_TEXT_CHOICE_EASY_ADVANCED_EXPLANATION",
    "GUI_TEXT_CHOICE_EASY_MODE",
    "GUI_TEXT_EASY_BUTTON_HIDE_MORE_SETTINGS",
    "GUI_TEXT_EASY_BUTTON_MORE_SETTINGS",
    "GUI_TEXT_EASY_SOURCE_CLIPBOARD_NO_TEXT",
    "GUI_TEXT_EASY_SOURCE_FIELD",
    "GUI_TEXT_EASY_SOURCE_FIELD_EMPTY",
    "GUI_TEXT_EASY_SOURCE_SELECTION_NO_TEXT",
    "GUI_TEXT_EASY_TARGET",
    "GUI_TEXT_EASY_VOICE_SELECTION",
    "GUI_TEXT_ERROR_HANDLING_REALTIME_TTS",
    "GUI_TEXT_SERVICES_CONFIG_ENHANCED_DESCRIPTION",
    "GUI_TEXT_SERVICES_CONFIG_ENHANCED_MANUAL_DESCRIPTION",
    "GUI_TEXT_SERVICES_CONFIG_ENHANCED_MANUAL_RECOMMENDED",
    "GUI_TEXT_SERVICES_CONFIG_ENHANCED_MANUAL_TITLE",
    "GUI_TEXT_SERVICES_CONFIG_ENHANCED_TITLE",
    "GUI_TEXT_SERVICES_CONFIG_ENHANCED_TRIAL_DESCRIPTION",
    "GUI_TEXT_SERVICES_CONFIG_ENHANCED_TRIAL_RECOMMENDED",
    "GUI_TEXT_SERVICES_CONFIG_ENHANCED_TRIAL_TITLE",
    "GUI_TEXT_SHORTCUTS_ANKI_RESTART",
    "GUI_TEXT_SHORTCUTS_EDITOR_ADD_AUDIO",
    "GUI_TEXT_SHORTCUTS_EDITOR_PREVIEW_AUDIO",
    "GUI_TEXT_SOURCE_USE_SELECTION",
    "LABEL_FILTER_ALL",
    "PYCMD_ADD_AUDIO_PREFIX",
    "PYCMD_PREVIEW_AUDIO_PREFIX",
    "VOCABAI_API_BASE_URL",
    # Re-exported aliases that lived in constants.py.
    "ReplaceType",
    "RequestTimeoutShort",
    "RequestTimeout",
]

# Constants deleted from batch_constants.py (14).
REMOVED_BATCH_CONSTANTS = [
    "CHECKPOINT_APPLY_COMMIT_EVERY",
    "DEFAULT_BATCH_CONCURRENCY",
    "DEFAULT_CACHE_RETENTION_DAYS",
    "EXECUTOR_SHUTDOWN_TIMEOUT_SECONDS",
    "GC_FREQUENCY_APPLICATION",
    "GC_FREQUENCY_GENERATION",
    "GC_FREQUENCY_PREPARATION",
    "GC_FREQUENCY_UPDATE",
    "MAX_CACHE_RETENTION_DAYS",
    "MAX_WORKER_THREADS",
    "MEMORY_THROTTLE_THRESHOLD",
    "QT_EVENT_FREQUENCY",
    "STATUS_MESSAGE_DISPLAY_DELAY_SECONDS",
    "TASK_TIMEOUT_SECONDS",
]

# Functions, classes, variables and methods deleted in 26.12.2.
REMOVED_SYMBOLS = [
    "configure_purple_button",
    "CommonLanguage",
    "NoResultVar",
    "BLANK_TEXT",
    "FEATURE_FLAG_DEFAULT_VALUE",
    "COUNT_BY_BATCH_UUID",
    "_WAV_NATIVE_SERVICES",
    "_get_kokoro_engine_dir",
    "extract_template_regexp",
    "REGEXP_REALTIME_ADVANCED_TEMPLATE",
    "REGEXP_REALTIME_SIMPLE_TEMPLATE",
    "TrialRequestReponse",
    "ServicesConfigurationMode",
    "EasyAdvancedMode",
    "SourceTextOrigin",
    "get_easy_mode_source_default_text_processing",
    "get_test_child_logger",
    "show_mms_install_dialog",
    "_legacy_report",
    "print_report",
    "add_batch_duration",
    "apply_audio_to_notes",
    "show_completed_stack",
    "update_batch_status_task",
    "remove_voice",
    "clear_voice_list",
    "deserialize_voice",
    "instantiate_services",
    "get_batch_error_manager",
    "display_stats",
    "get_batch_action_context",
    "get_failed_note_ids",
    "get_processing_count",
    "get_batch_running_action_context",
    "extend_note_ids",
    "get_audio_request_reason_tag",
    "get_request_mode",
    "get_configuration_value_mandatory",
    "init_load",
    "get_feature_flag_enabled",
    "get_feature_flag_value",
    "report_feature_flags",
    "load_feature_flags",
    "publish_event",
    "save_superfreetts_pro_api_key",
    "get_hash_for_audio_request",
    "load_batch",
    "max_value",
]

REMOVED_NAMES = REMOVED_CONSTANTS + REMOVED_BATCH_CONSTANTS + REMOVED_SYMBOLS

IMPORT_LINE = re.compile(r"^\s*(?:from|import)\s")


def _word_regex(name):
    """Match ``name`` only as a whole identifier (no prefix/suffix overlap)."""
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])")


def _addon_python_files():
    return sorted(ADDON_DIR.rglob("*.py"))


def _scan(pattern, only_import_lines=False):
    hits = []
    for path in _addon_python_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), start=1):
            if only_import_lines and not IMPORT_LINE.match(line):
                continue
            if pattern.search(line):
                hits.append(
                    "{}:{}: {}".format(
                        path.relative_to(REPO_ROOT), lineno, line.strip()
                    )
                )
    return hits


def test_removed_vendored_packages_are_not_reintroduced():
    present = [name for name in REMOVED_VENDORED if (EXTERNAL_DIR / name).exists()]
    assert present == [], "vendored packages deleted in 26.12.2 came back: {}".format(
        present
    )


def test_addon_does_not_import_removed_vendored_packages():
    hits = []
    for module in REMOVED_MODULES:
        # ``package`` or ``package.submodule``, never a longer identifier.
        pattern = re.compile(
            r"(?<![A-Za-z0-9_.])" + re.escape(module) + r"(?![A-Za-z0-9_])"
        )
        hits.extend(_scan(pattern, only_import_lines=True))
    assert hits == [], "imports of removed vendored packages:\n" + "\n".join(hits)


def test_removed_names_do_not_reappear_in_addon_sources():
    hits = []
    for name in REMOVED_NAMES:
        hits.extend(_scan(_word_regex(name)))
    assert hits == [], "names deleted in 26.12.2 reappeared:\n" + "\n".join(hits)
