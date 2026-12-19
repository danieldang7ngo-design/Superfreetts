# Architecture — SuperFreeTTS

## 1. Feature map

| Feature | Files | Single registration point |
|---|---|---|
| Startup / Anki hooks | `__init__.py`, `gui.py` | `__init__.py:148-175` (`ServiceManager` + `SuperFreeTTS` + `gui.init`), `gui.init` (`gui.py:196`) |
| Settings dialog shell | `component_settings.py` | `SETTINGS_TABS` (`component_settings.py:32-87`) |
| Services page | `component_services.py` | `component_service_setup.py` (setup buttons/dialogs) + `engine_registry.py` |
| Local engine install | `engine_manager.py`, `mms_engine_manager.py`, `component_*_manager.py`, `component_*_setup.py`, `component_service_setup.py` | `component_service_setup.py` + `engine_registry.py` |
| TTS engines (services) | `services/service_*.py`, `services/*_runner.py`, `services/process_pool.py` | filename `services/service_*.py` (`ServiceManager.discover_services`, `servicemanager.py:114-134`) + class cache (`servicemanager.py:301-336`) + `engine_registry.py` |
| Batch | `batch_orchestrator.py`, `batch_executor.py`, `batch_status.py`, `batch_progress_ui.py`, `batch_constants.py`, `tts_orchestrator.py` | `engine_registry.py` for every per-engine number |
| Audio / disk cache | `audio_generator.py`, `audio_file_store.py`, `audio_transcode.py`, `edgetts_metrics.py`, `edgetts_pacer.py` | `audio_file_store.py` |
| Configuration | `config_models.py`, `config_store.py` | `config_models.migrate_configuration` |
| Realtime | `realtime_manager.py`, `ttsplayer.py`, `component_realtime.py`, `component_realtime_side.py`, `component_realtime_source.py` | `gui.py` menu + `__init__.py:154-155` |
| Editor / mapping rules | `editor_manager.py`, `preset_rules_status.py`, `note_audio_updater.py`, `component_presetmappingrules.py`, `component_mappingrule.py`, `component_choosepreset.py` | `gui.py` editor buttons (`setup_editor_buttons`) |
| Usage statistics | `usage_tracker.py`, `component_usage.py` | row in `SETTINGS_TABS` (`component_settings.py:79-86`) + `superfreetts.py` |
| Shared helpers | `constants.py`, `logging_utils.py`, `i18n.py`, `errors.py`, `voice.py`, `voice_cache.py`, `languages.py`, `options.py`, `http_utils.py`, `system_utils.py`, `text_utils.py`, `archive_utils.py`, `downloader.py`, `download_sources.py`, `resource_manager.py`, `service_logger.py`, `context.py`, `stats.py`, `performance_tracker.py`, `backup_guard.py`, `version.py`, `service.py` | none |
| Shared UI | `gui_utils.py`, `gui_theme.py`, `component_common.py` | `gui_utils.py` re-exports the `gui_theme.py` names (`gui_utils.py:10-30`) |
| Engine registry | `engine_registry.py` | itself (see §3) |

To find feature X, open the file in the Files column first; its single
registration point is where you add or remove it.

## 2. Dependency direction

```
__init__.py (loaded by Anki)
  ├─ servicemanager.py ──► services/service_*.py ──► service.py, services/process_pool.py
  ├─ superfreetts.py (facade)
  │     ├─ config_store.py ──► config_models.py
  │     ├─ batch_orchestrator.py ──► batch_executor.py, batch_status.py,
  │     │                            batch_progress_ui.py, audio_file_store.py,
  │     │                            source_text_resolver.py, tts_orchestrator.py
  │     ├─ audio_generator.py ──► audio_file_store.py, audio_transcode.py, note_audio_updater.py
  │     ├─ realtime_manager.py
  │     ├─ editor_manager.py ──► config_models.py, preset_rules_status.py
  │     └─ usage_tracker.py
  ├─ gui.py ──► component_*.py (call back into the facade)
  └─ ttsplayer.py ──► realtime_manager.py
```

The intended direction is UI → business → service → shared helpers.
`engine_registry.py` is read by `tts_orchestrator.py`, `servicemanager.py`,
`batch_executor.py`, `batch_orchestrator.py`, `component_services.py`, and
`component_service_setup.py`. `gui_theme.py` holds only colour tokens and CSS
builders (no Qt import, no `gui_utils` import).

Three places still go against the layering — do not copy them into new code:

1. `superfreetts.py:25-26` imports `gui`/`gui_utils`, calls
   `gui_utils.set_active_theme` at `:81` and `:744`, and `gui.update_menu_language`
   at `:745`.
2. `config_store.py:31` imports `gui_utils`; it uses `gui_utils.VALID_THEMES`
   at `:376`.
3. `editor_manager.py:211-212` imports `component_choosepreset` inside a function.

Note: the three local services (`service_kokoro.py:17`, `service_piper.py:15`,
`service_supertonic.py:14`) currently take their names from `service_mms.py`
(which re-exports `process_pool` at `:15`). Do not delete `service_mms.py`
before fixing those three files.

## 3. Registration points (edit here, not the callers)

| Registry | Where | What to edit |
|---|---|---|
| `engine_registry.py` | `engine_registry.py:8-43` and `:46-48` | 5 tables: `SERVICE_POOL_MAP` (`:8-14`), `RAM_PER_PROCESS_MB_ESTIMATE` (`:17-22`), `EXPENSIVE_SERVICES` (`:25`), `SERVICE_PRIORITY_ORDER` (`:30`), `CHUNK_BATCH_SIZE_BY_ENGINE` (`:33-43`), and the `is_managed_service` function (`:46-48`). Edit engine numbers here, not in callers. |
| `SETTINGS_TABS` | `component_settings.py:32-87` (key description at `:24-31`) | Each tab is one dict with `name`, `label_key`, `label`, `page_class`, `needs_dialog`, `model_getter`, `draw_kwargs`. The loops reading the table are at `:101-110`, `:160-166`, `:180-184`, `:203-207`, `:231-238`. Alias `UnifiedSettingsDialog = SettingsDialog` at `:301`. |
| `component_service_setup.py` | `:66-71` `_SETUP_HANDLERS`, `:73-76` `SETUP_DIALOGS` (keys taken from `sorted(engine_registry.EXPENSIVE_SERVICES)`), `:79-81` `get_setup_dialog`, `:219-224` `FILE_SETUP_BUTTONS`, `:226-229` `DIRECTORY_SETUP_BUTTONS`, `:232-247` `ServiceSetupMixin` | Add one row for a new local engine. `ServicesPage` inherits the mixin at `component_services.py:19`, calls it at `:330`, `:360`, `:605-608`; `_supports_setup_shortcut` at `component_services.py:194-195` reads `engine_registry.EXPENSIVE_SERVICES`. |
| `ServiceManager` auto-discovery | `servicemanager.py:114-134` (`discover_services`: every `service_*.py` file), `:301-336` (`_cache_service_classes`: every `ServiceBase` subclass, skipping paid/test services) | Service name = class name; there is no hand-written list. |
| `gui_theme.py` | `gui_theme.py:13` `_SERVICES_TOKENS`, `:554` `_THEME_TEMPLATE`, `:742` `_PASTEL_CHIP_TEMPLATE`, `:762` `_VIBRANT_PASTEL_TEMPLATE`, `:776-842` builders; `gui_utils.py:10-30` re-exports them. Theme state stays in `gui_utils.py`: `VALID_THEMES` `:246`, `set_active_theme` `:249`, `get_active_theme` `:255`, `get_dynamic_stylesheet` `:259`, `is_night_mode` `:235`; `_active_theme` `:244`. | Colour tokens and stylesheet builders only. |

## 4. How to add or remove a feature

### 4.1 Remote TTS service (network only)

Create `superfreetts_addon/services/service_<name>.py`. The class inherits
`ServiceBase` (`service.py`), sets `service_fee = constants.ServiceFee.free`
and `service_type`, and implements `voice_list()` and `get_tts_audio(...)`.
No registration edit: `servicemanager.py:114-134` picks up the file itself and
`:301-336` picks up the class. Run `tests/test_service_imports.py`.
(A separate piece: the `service_description_<ClassName>` key in
`locales/*.json` — outside this refactor's scope.)

### 4.2 Local TTS engine (subprocess + install)

Do step 4.1, and import `SherpaProcessPool` directly from
`services/process_pool.py` (not via `service_mms.py`); add a runner file in
`services/`. Add **one row** to each relevant table in
`engine_registry.py:8-43` (pool, RAM MB, `CHUNK_BATCH_SIZE_BY_ENGINE` size,
`EXPENSIVE_SERVICES` if it needs setup/deferred startup, and
`SERVICE_PRIORITY_ORDER` if it needs a priority; a name with no row sorts
last at 999). Add **one row** to `_SETUP_HANDLERS`
(`component_service_setup.py:66-71`; `SETUP_DIALOGS` at `:73-76` is generated
from it) plus a button row in `FILE_SETUP_BUTTONS`/`DIRECTORY_SETUP_BUTTONS`
(`:219-229`) plus an opener function and its own install-dialog module
(`component_*_manager.py` or `component_*_setup.py`). Run
`tests/test_engine_registry.py`, `tests/test_service_setup_dispatch.py`,
`tests/test_service_imports.py`, then the full pytest suite.

### 4.3 Remove a local engine

Delete `services/service_<name>.py` (+ runner) and the install-dialog files;
delete the rows in `engine_registry.py:8-43`; delete the `_SETUP_HANDLERS`
row and the buttons in `component_service_setup.py:66-71`, `:219-229`. Run
`grep -rn "<ClassName>" superfreetts_addon tests` — if anything remains beyond
i18n keys/notes, STOP and report (a table was missed). Then run the full
pytest suite and the i18n audit.

### 4.4 Add a Settings tab

Create `component_<name>.py` with a page class exposing `draw(layout)` (and
`get_model`/`load_model` if it is a config page). Add **one dict** to
`SETTINGS_TABS` (`component_settings.py:32-87`) using exactly the keys
described at `:24-31`; add the `tab_<name>` key to `locales/*.json`
(outside this refactor's scope). No changes needed in the loops at
`:101-110`, `:160-166`, `:180-184`, `:203-207`, `:231-238`.

### 4.5 Remove a Settings tab

Delete the dict in `SETTINGS_TABS` (`component_settings.py:32-87`), delete
`component_<name>.py`, delete the `tab_<name>` text key. Three places only.

### 4.6 Add a non-engine feature

Name the file by feature prefix (`<feature>_*.py`), add one row to §1 and §3
of this document in the same change; if it needs a button/menu, add one line
in `gui.py` (`browerMenusInit`, `gui.py:199` / `setup_editor_buttons`, `gui.py:311`).

## 5. Files outside this map

Do not edit these when adding a feature:

- `external/` (vendored libraries)
- `superfreetts_addon/data/` (static data)
- `superfreetts_addon/locales/*.json` (translations — add keys in a separate pass)
- `superfreetts_addon/release_notes.py` (release-notes text)
- `superfreetts_addon/version.py`, `manifest.json`, `CHANGELOG.md`
- `superfreetts_addon/services/voicelist.py` (legacy empty list, locked by
  `tests/test_service_imports.py:49-53`)
- `build_share.py`, `scripts/`, `tests/` (do not edit existing tests to make
  them pass)

Note: `release_notes.py` and `services/voicelist.py` did not change in this
refactor.

## 6. Hidden state to be aware of

| State | Where | What to do when changing it |
|---|---|---|
| Data paths | `constants.py:119-135` (`update_paths` reassigns 10 module globals), called from `__init__.py:202` | Always read `constants.X` at use time; never `from .constants import X`. |
| Active theme | `gui_utils.py:244` (`_active_theme`), changed via `set_active_theme` `:249` | `get_dynamic_stylesheet` `:259` is what picks the change up. |
| Shared executors | `batch_executor.py:595-615` (`_fallback_executor`/`get_batch_executor`), `:619-663` (`_multi_executor`/`get_multi_engine_executor`), `reset_multi_engine_executor` `:665` | Call the reset when engine configuration changes. |
| Per-service process pools | `service_kokoro.py:23`, `service_piper.py:21`, `service_mms.py:26`, `service_supertonic.py:23` | Each service file creates its own pool at module level; register cleanup via `process_pool`. |
| Cached voices | `servicemanager.py:655-670` (`lru_cache` on `get_service_voice_list`/`locate_voice`, `clear_voice_list_cache` `:661`) | After adding/removing voices, call `clear_voice_list_cache()`. |
| Menu globals | `gui.py:188`, `:356` (`global ankivn_menu, action_unified_settings`) | Clean up the old menu when the module is reloaded. |
| EdgeTTS module state | `services/service_edgetts.py:44-47` (`_request_gate*`, `_edge_connectivity_failure_until`), `:64-66` (`_background_loop*`) | — |
| Backup guard | `backup_guard.py:41-49` (`_active_count`, `_original_create_backup`, `_backup_timer_handle`) | — |

## 7. Test map

| Command | What it guards |
|---|---|
| `.venv/bin/python -m pytest tests/ -q --tb=short` | Whole suite (baseline 1190 passed, 1 skipped, measured 2026-12-19) |
| `.venv/bin/ruff check superfreetts_addon build_share.py scripts tests` | Lint (skips `external/`) |
| `.venv/bin/bandit -ll -r superfreetts_addon` | Security; the gate is severity `High: 0`, `Medium: 0` |
| `.venv/bin/python scripts/i18n_audit.py --check` | en/vi text keys 405/405 |
| `.venv/bin/python -m pytest tests/test_line_endings.py -q` | `.py` in `superfreetts_addon/` CRLF, in `tests/` LF |
| `tests/test_dead_code_guard.py` | Code deleted in 26.12.2 must not come back |
| `tests/test_ui_smoke.py` | Builds the dialogs/pages, including all 6 Settings tabs |
| `tests/test_service_imports.py` | Imports every `services/service_*.py` and runner |
| `tests/test_engine_registry.py` | The 5 `engine_registry.py` tables match the old values + `is_managed_service` |
| `tests/test_settings_tabs.py` | `SETTINGS_TABS` has exactly 6 rows in order, label keys present in en/vi |
| `tests/test_service_setup_dispatch.py` | `SETUP_DIALOGS` keys match `engine_registry.EXPENSIVE_SERVICES`; unknown service returns `None` |
| `tests/test_gui_theme_module.py` + `tests/test_gui_utils_themes.py` | `gui_utils` still re-exports the same objects from `gui_theme`; the 7 theme CSS blocks are unchanged |
| `tests/test_component_services_unit.py` | Services page behaviour after the mixin split |
