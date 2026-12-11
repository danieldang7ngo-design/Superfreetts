"""
Centralized Service Logger for TTS services.
Provides per-service install and runtime log files with consistent formatting.

Log files are stored in: <addon_root>/user_files/log/ (next to usage_log.json)
Each service gets two files:
    - {service}_install.log  (always writes — installation events)
    - {service}_runtime.log  (controlled by debug_logging config — TTS events)
"""

import os
import shutil
import time
import threading

from . import logging_utils

logger = logging_utils.get_child_logger(__name__)

# Log directory: the addon root, next to usage_log.json and the config
# backups, NOT inside the package - an update replaces the package directory.
_ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(os.path.dirname(_ADDON_DIR), 'user_files', 'log')
# Older versions wrote inside the package.  Those files are copied forward
# once (never moved, never deleted) so a file-copy update keeps the history.
# A real `.ankiaddon` update replaces the package directory and deletes the
# old files before this ever runs - there is nothing to copy in that case.
_LEGACY_LOG_DIR = os.path.join(_ADDON_DIR, 'user_files', 'log')
_legacy_migrated = False

# Maximum log file size before rotation (5 MB)
_MAX_LOG_SIZE = 5 * 1024 * 1024

# Thread lock for file writes
_write_lock = threading.Lock()


def _ensure_log_dir():
    """Create log directory if it doesn't exist, then import legacy logs once."""
    global _legacy_migrated
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR, exist_ok=True)
    if not _legacy_migrated:
        # Only mark it done once the copy actually succeeded: a transient
        # failure must be retried on the next write, not lost forever.
        if _migrate_legacy_logs():
            _legacy_migrated = True


def _migrate_legacy_logs():
    """Copy ``*.log`` from the old in-package directory into :data:`LOG_DIR`.

    Returns True when the migration may be considered done (including "there
    was nothing to copy"), False when it failed and should be retried.  Copy,
    never move or delete: the legacy directory stays valid for anyone still
    reading it, and a failed copy must not lose the only history.
    """
    try:
        if os.path.abspath(_LEGACY_LOG_DIR) == os.path.abspath(LOG_DIR):
            return True
        if not os.path.isdir(_LEGACY_LOG_DIR):
            return True
        for name in os.listdir(_LEGACY_LOG_DIR):
            if not name.endswith('.log'):
                continue
            source = os.path.join(_LEGACY_LOG_DIR, name)
            target = os.path.join(LOG_DIR, name)
            if not os.path.isfile(source) or os.path.exists(target):
                continue
            shutil.copy2(source, target)
        return True
    except Exception as e:
        # Warning, not debug: a user who expected yesterday's log to survive
        # the update needs to see why it did not, and the next write retries.
        logger.warning(f'Legacy log migration failed (will retry): {e}', exc_info=True)
        return False


def _rotate_if_needed(filepath):
    """Rotate log file if it exceeds _MAX_LOG_SIZE."""
    try:
        if os.path.exists(filepath) and os.path.getsize(filepath) > _MAX_LOG_SIZE:
            backup = filepath + '.old'
            if os.path.exists(backup):
                os.remove(backup)
            os.rename(filepath, backup)
    except Exception as e:
        logger.debug(f'Log rotation failed for {filepath}: {e}', exc_info=True)


def _get_log_path(service_name, log_type):
    """Get the log file path for a service.
    
    Args:
        service_name: e.g. 'mms', 'edgetts', 'piper', 'kokoro'
        log_type: 'install' or 'runtime'
    """
    return os.path.join(LOG_DIR, f'{service_name}_{log_type}.log')


def write_log(service_name, log_type, level, message, details=None):
    """Write a formatted log entry to the appropriate service log file.
    
    Args:
        service_name: e.g. 'mms', 'edgetts', 'piper', 'kokoro'
        log_type: 'install' or 'runtime'
        level: 'INFO', 'OK', 'WARN', 'ERROR'
        message: Main log message
        details: Optional dict of key-value pairs to include
    """
    try:
        _ensure_log_dir()
        filepath = _get_log_path(service_name, log_type)
        _rotate_if_needed(filepath)

        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        
        lines = []
        lines.append(f'[{timestamp}] [{level}] {message}')
        
        if details:
            for key, value in details.items():
                lines.append(f'    {key}: {value}')
        
        lines.append('')  # Empty line for spacing between entries
        
        entry = '\n'.join(lines) + '\n'
        
        with _write_lock:
            with open(filepath, 'a', encoding='utf-8') as f:
                f.write(entry)
    except Exception as e:
        # Never crash the addon due to logging, but leave a trace when debugging.
        logger.debug(f'Could not append to service log {_get_log_path(service_name, log_type)}: {e}', exc_info=True)


def write_install_separator(service_name, command_text):
    """Write a separator block for install commands (matches existing MMS format).
    
    Args:
        service_name: e.g. 'mms', 'piper', 'kokoro'
        command_text: The command being run
    """
    try:
        _ensure_log_dir()
        filepath = _get_log_path(service_name, 'install')
        _rotate_if_needed(filepath)

        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        
        block = (
            f'\n{"=" * 60}\n'
            f'[{timestamp}] Command: {command_text}\n'
        )
        
        with _write_lock:
            with open(filepath, 'a', encoding='utf-8') as f:
                f.write(block)
    except Exception as e:
        logger.debug(f'Could not write install separator to {_get_log_path(service_name, "install")}: {e}', exc_info=True)


def write_install_result(service_name, exit_code, stdout=None, stderr=None):
    """Write command result to install log.
    
    Args:
        service_name: e.g. 'mms', 'piper', 'kokoro'
        exit_code: Process return code
        stdout: Standard output text
        stderr: Standard error text
    """
    try:
        filepath = _get_log_path(service_name, 'install')
        
        lines = [f'Exit code: {exit_code}']
        if stdout:
            lines.append(f'--- STDOUT ---\n{stdout}')
        if stderr:
            lines.append(f'--- STDERR ---\n{stderr}')
        lines.append('')
        
        with _write_lock:
            with open(filepath, 'a', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
    except Exception as e:
        logger.debug(f'Could not write install result to {_get_log_path(service_name, "install")}: {e}', exc_info=True)


def get_log_dir():
    """Return the log directory path (for UI 'Open Log Folder' buttons)."""
    _ensure_log_dir()
    return LOG_DIR
