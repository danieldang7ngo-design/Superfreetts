# REFERENCE.md — Architecture, API, Deps, Tests

## 1. Architecture Layers

```
Anki UI (Qt/WebView) — Browser menu, Editor buttons, Player
  |  ui/gui.py + component_*.py
  |  GUI / Dialog Layer
  |
  v  SuperFreeTTS (superfreetts.py) — Facade
 /|\
ConfigStore  BatchOrchestrator  AudioGenerator  Realtime  Editor
  |              |                   |          Manager   Manager
  v              v                   v
config/config_models  batch_executor    audio/audio_file_store
                   |
              ServiceManager
                   |
            +------+------+------+
            v      v      v      v
         EdgeTTS  Piper  Kokoro  MMS …
```

Per-engine tables live in `engines/engine_registry.py`. The Settings dialog is driven
by `SETTINGS_TABS` in `ui/component_settings.py`. Engine setup buttons and dialogs
live in `engines/component_service_setup.py`. Theme CSS and colour tokens live in
`ui/gui_theme.py` (re-exported by `gui_utils.py`).

## 2. Data Flows

### Batch
```
batch/component_batch_preview.py → SuperFreeTTS.prepare_batch_audio_generation() /
  generate_prepared_batch_audio() / apply_generated_batch_audio_chunk()
  → BatchOrchestrator
    Phase 1: extract field text (batch/source_text_resolver), clean
             (core/text_utils), resolve voice (audio/audio_generator)
    Phase 2: dedup by (text+voice+format)
    Phase 3: submit to MultiEngineExecutor → check audio/audio_file_store
             → miss: service.get_tts_audio_batch()
    Phase 4: write [sound:...] tags, commit chunks
```
### Editor "Add Audio"
```
Speaker icon → AudioGenerator.process_note_audio()
  → resolve text, select voice, check cache/generate → write tag
```
Editor button icons (`icon_speaker`, `icon_play`, `icon_settings`) live in
`graphics/` and are Lucide SVGs (ISC license, attribution in `graphics/NOTICE`).
Registered in `constants.py` (`GRAPHICS_ICON_*`), wired to buttons in
`ui/gui.py` `setup_editor_buttons()`. Other Lucide icons: `icon_chevron_down`/
`icon_chevron_right` (Advanced/collapse toggles in `engines/component_services.py`,
`realtime/component_realtime_side.py`), `icon_headphones` (AnkiVN Settings menu action,
`ui/gui.py`). No runtime dependency — icons are static SVGs loaded via
`gui_utils.get_graphics_path()`.
### Realtime Card Review
```
{{tts superfreetts_preset=X}} → RealtimeManager.get_audio_filename_tts_tag()
  → parse preset, fetch config, AudioGenerator.get_audio_file()
```

## 3. Concurrency
- `MultiEngineExecutor` routes to per-engine thread pools (EdgeTTS/Piper/Kokoro/MMS)
- EdgeTTS pool: `EDGETTS_MAX_WORKERS=3`, uses `asyncio.run()+asyncio.gather()`
- Local neural engines: `SherpaProcessPool` (persistent subprocess, JSON stdin/stdout)
- `BoundedThreadPoolExecutor`: semaphore-capped queue
- `SimpleResourceMonitor`: GC trigger on RAM threshold

## 4. Vendored Deps (`external/`)

| Purpose | Vendored libs |
|---------|--------------|
| EdgeTTS | `edge_tts`, `edge_playback`, `aiohttp` + deps (`aiohappyeyeballs`, `aiosignal`, `frozenlist`, `multidict`, `propcache`, `yarl`, `attrs`) |
| Google TTS | `gtts`, `click` |
| Windows SAPI | `comtypes`, `win32com` helpers |
| eSpeak-ng | `espeakng` |
| HTTP/general | `requests==2.32.4`, `urllib3==2.5.0`, `certifi==2025.7.9`, `idna==3.10`, `charset-normalizer==3.4.2`, `tabulate`, `typing_extensions` |

`psutil` and compiled/C-extension binaries are deliberately **not** vendored.
`requirements-vendor.txt` is the version record for the repaired packages;
`python scripts/vendor_deps.py --check` verifies metadata and module versions.

## 5. Test Suite

```powershell
python -m pytest tests/ -q --tb=short                  # all (1149 passed, 1 skipped, 1150 collected, ~13s; 2026-12-19)
python -m pytest tests/batch/test_batch_cache_dedup.py -v     # single file
# use the venv on this box: system python lacks pytest-cov
.venv/bin/python -m pytest tests/ -q --cov=superfreetts_addon --cov-report=json:coverage.json
python scripts/check_critical_coverage.py coverage.json
```

CI (`.github/workflows/python-test.yml`) runs Ruff, Bandit (`-ll`), Python
3.9/3.11/3.13/3.14, Windows/macOS smoke tests, the coverage floor, the
critical-module 70% gate, and package build/import verification. The test
suite uses `conftest.py` → `mock_anki.mock_all()`; no Anki install is needed.
Runner modules are import-smoke-tested without loading their heavy runtime
dependencies. `rtk pytest` swallows stdout on Windows; use `python -m pytest`
directly.

## 6. API Index (core classes, 1-line)

| Class | File | Purpose |
|-------|------|---------|
| `SuperFreeTTS` | `superfreetts.py` | Central facade, wires all managers |
| `ConfigStore` | `config/config_store.py` | Read/write Anki profile config + migrations |
| `ServiceManager` | `servicemanager.py` | Lazy-load TTS engines |
| `ServiceBase` (ABC) | `core/service.py` | Contract for all TTS engines |
| `BatchOrchestrator` | `batch/batch_orchestrator.py` | Batch pipeline: prepare→dedup→generate→save |
| `AudioGenerator` | `audio/audio_generator.py` | Single-note generation, voice fallback |
| `RealtimeManager` | `realtime/realtime_manager.py` | `{{tts}}` tag handling |
| `EditorManager` | `editor/editor_manager.py` | Note editor ↔ TTS bridge |
| `MultiEngineExecutor` | `batch_executor.py` | Per-engine thread pool router |
| `AnkiUtils` | `anki_utils.py` | Isolates all anki/aqt API calls |
| `AudioFileStore` | `audio/audio_file_store.py` | Content-addressed disk cache (SHA-224) |
| `BatchStatus` | `batch/batch_status.py` | Batch state + progress, notifies GUI |

## 7. Module Index

| File | What |
|------|------|
| `batch_constants.py` | Worker caps, timeouts, GC |
| `batch/batch_progress_ui.py` | Batch progress/status UI |
| `services/process_pool.py` | Local-engine process pool, IPC deadlines, kill/retry |
| `system_utils.py` | CPU detection, available-RAM detection, thread budget |
| `core/performance_tracker.py` | Latency tracking |
| `logging_utils.py` | NullLogger, SentryLogger |
| `constants.py` | Enums, paths, stylesheets |
| `core/voice.py / core/voice_cache.py` | Voice models + cache |
| `audio/note_audio_updater.py` | Note field update helpers |
| `batch/source_text_resolver.py` | Template expansion |
| `core/text_utils.py` | HTML/cloze/bracket strip |
| `engine_manager.py` / `engines/mms_engine_manager.py` | Engine lifecycle (general/MMS) |
| `core/downloader.py / core/resource_manager.py` | Model downloads |
| `core/download_sources.py` | Pinned URLs, sizes and integrity fingerprints |
| `core/http_utils.py` | Shared HTTP timeout / `AudioNotFoundError` mapping |
| `core/languages.py` | AudioLanguage enum |
| `core/options.py` | AudioFormat enum |
| `core/errors.py` | Exception hierarchy + ErrorManager |
| `batch/tts_orchestrator.py` | Engine config, pool scaling |
| `engines/engine_registry.py` | Single source for per-engine tables: pools, RAM, chunk size, setup set, priority |
| `ui/gui_theme.py` | Theme colour tokens and QSS stylesheet builders (re-exported by `gui_utils.py`) |
| `realtime/ttsplayer.py` | Realtime TTS player |
| `release_notes.py` | Release notes |
| `version.py` | Version constant |

## 8. UI Components (`component_*.py`)

| Group | Files |
|-------|-------|
| Batch | `batch/component_batch.py`, `batch/component_batch_preview.py` |
| Settings | `ui/component_settings.py`, `engines/component_services.py`, `ui/component_preferences.py` |
| Engine setup | `engines/component_piper_setup.py`, `component_piper_manager.py`, `engines/component_kokoro_manager.py`, `component_mms_manager.py`, `engines/component_supertonic_setup.py`, `engines/component_supertonic_voice_manager.py`, `engines/component_service_setup.py` |
| Voice/realtime | `ui/component_voiceselection.py`, `realtime/component_realtime.py`, `realtime/component_realtime_source.py`, `realtime/component_realtime_side.py` |
| Mapping | `editor/component_presetmappingrules.py`, `editor/component_mappingrule.py`, `editor/component_choosepreset.py` |
| Note fields | `batch/component_source.py`, `batch/component_target.py`, `batch/component_text_processing.py`, `ui/component_label_preview.py` |
| Misc | `ui/component_about.py`, `ui/component_shortcuts.py`, `ui/component_common.py`, `ui/component_changes.py`, `ui/component_donation.py`, `ui/component_failure_report.py`, `ui/component_release_notes.py`, `ui/component_troubleshooting.py`, `ui/component_welcome.py`, `batch/component_workflow.py` |
