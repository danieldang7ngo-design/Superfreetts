"""One place for per-engine tables.

Pool names, RAM estimates, chunk sizes, the engines that need installing and
the service creation order live here.  Edit these tables, not the callers.
"""

# Service name -> worker pool name.
SERVICE_POOL_MAP = {
    'PiperTTS': 'Piper',
    'KokoroTTS': 'Kokoro',
    'EdgeTTS': 'EdgeTTS',
    'MmsTTS': 'MMS',
    'SupertonicTTS': 'Supertonic',
}

# Best-effort per-process RAM estimates (MB) for local engine pools.
RAM_PER_PROCESS_MB_ESTIMATE = {
    'PiperTTS': 200,
    'KokoroTTS': 2400,
    'MmsTTS': 500,
    'SupertonicTTS': 700,
}

# Slow-starting engines: startup defers them, and they own the setup buttons.
EXPENSIVE_SERVICES = {'PiperTTS', 'KokoroTTS', 'MmsTTS', 'SupertonicTTS'}

# Order services are created in; a name not in this list sorts last (999).
# Keep this a list: callers use `.index()`.  SupertonicTTS is intentionally
# absent so it keeps sorting last.
SERVICE_PRIORITY_ORDER = ["EdgeTTS", "PiperTTS", "KokoroTTS", "MmsTTS"]

# Maximum number of texts in one engine call, keyed by service or pool name.
CHUNK_BATCH_SIZE_BY_ENGINE = {
    'EdgeTTS': 3,
    'PiperTTS': 5,
    'KokoroTTS': 5,
    'MmsTTS': 5,
    'Piper': 5,
    'Kokoro': 5,
    'MMS': 5,
    'SupertonicTTS': 5,
    'Supertonic': 5,
}


def is_managed_service(name):
    """Return True when ``name`` is a key in SERVICE_POOL_MAP."""
    return name in SERVICE_POOL_MAP
