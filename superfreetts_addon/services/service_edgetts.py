import aiohttp
import asyncio
import random
import re
import socket
import threading
import time
import unicodedata
import edge_tts
from typing import List, Optional

from ..core import voice
from ..core import service
from ..core import errors
from .. import constants
from ..core import languages
from .. import logging_utils
from .. import batch_constants
from .. import edgetts_metrics
from ..audio import edgetts_pacer

logger = logging_utils.get_child_logger(__name__)

DEFAULT_MAX_RETRIES = 3
DEFAULT_INITIAL_DELAY_MIN_MS = 0
DEFAULT_INITIAL_DELAY_MAX_MS = 250
DEFAULT_WAVE_START_STAGGER_MS = 150
DEFAULT_RETRY_BACKOFF_SECONDS = 5
DEFAULT_EDGE_CONNECTIVITY_BACKOFF_SECONDS = 60
# A 429/503 is answered with a per-request pause, never with the batch-wide
# cooldown. Retry-After is honoured when the server sends it, but capped: the
# service sometimes answers with minutes, and waiting that long per text costs
# more than one more attempt later (the second pass retries failures anyway).
DEFAULT_EDGE_RATE_LIMIT_MAX_DELAY_SECONDS = 15
# One WebSocket attempt is bounded well below EDGETTS_TASK_TIMEOUT_SECONDS, so
# a silent server cannot eat the whole per-text budget on a single attempt.
DEFAULT_EDGE_ATTEMPT_TIMEOUT_SECONDS = 60
# Tail recovery: retry the texts that produced no audio, sequentially, a few
# seconds apart, inside this total allowance.
DEFAULT_EDGE_SECOND_PASS_DELAY_MIN_SECONDS = 2.0
DEFAULT_EDGE_SECOND_PASS_DELAY_MAX_SECONDS = 5.0
DEFAULT_EDGE_SECOND_PASS_TOTAL_SECONDS = 90

_request_gate_lock = threading.Lock()
_request_gate = None
_request_gate_size = None
_edge_connectivity_failure_until = 0.0

# Root cause 2.1 (see superfreetts_macos_crash_fix_plan.md, section 2.1 /
# Phase 4): run_async_safe() used to create a brand new
# concurrent.futures.ThreadPoolExecutor + a brand new event loop (via
# asyncio.run(), which creates AND closes a fresh loop every call) for
# every single request made from a thread that already had its own running
# event loop. That is exactly the situation Anki's realtime TTS playback
# runs in (ttsplayer.py's background thread), so every card flip that
# needed fresh (non-cached) audio paid the full cost of spinning up a new
# thread + event loop + aiohttp/TLS setup, and tore it all down again right
# after - wasted CPU/RAM on every call, and more threads/loops in flight
# than necessary if several calls overlapped. This singleton background
# loop is created once (lazily, on first use) and reused for every
# subsequent call via asyncio.run_coroutine_threadsafe(), which is the
# standard, thread-safe way to submit work to a loop running in another
# thread - multiple calling threads may safely share it concurrently.
_background_loop = None
_background_loop_thread = None
_background_loop_lock = threading.Lock()

# ShortName shape of an EdgeTTS voice: language[-Script][-Region]-Name, e.g.
# en-GB-SoniaNeural, zh-CN-liaoning-XiaobeiNeural, iu-Latn-CA-SiqiniqNeural.
_UNLISTED_VOICE_KEY_RE = re.compile(r'^[A-Za-z]{2,3}(?:-[A-Za-z]{2,4})(?:-[A-Za-z0-9]+){1,2}$')


def _audio_language_for_locale(locale: str, allow_fuzzy: bool = True):
    """Map an EdgeTTS Locale string ('en-GB') onto an AudioLanguage."""
    if not locale:
        return None
    try:
        return languages.AudioLanguage[locale.replace('-', '_')]
    except KeyError:
        pass
    if not allow_fuzzy:
        return None
    # Fuzzy matching on the primary language.
    for al in languages.AudioLanguage:
        if al.name.startswith(locale.split('-')[0]):
            return al
    return None


def _audio_language_for_voice_key(voice_key: str):
    """Pick the most specific AudioLanguage the ShortName spells out.

    Tries the three-part locale first (zh-CN-liaoning, iu-Latn-CA), then the
    two-part one (en-GB), and only then falls back to fuzzy matching.
    """
    parts = voice_key.split('-')
    for length in (3, 2):
        if len(parts) > length:
            audio_language = _audio_language_for_locale('-'.join(parts[:length]), allow_fuzzy=False)
            if audio_language is not None:
                return audio_language
    return _audio_language_for_locale('-'.join(parts[:2]))


def _edge_voice_options() -> dict:
    """Build a fresh EdgeTTS option schema (never share one dict)."""
    return {
        'speed': {
            'type': 'number_int', 'default': 0, 'min': -50, 'max': 50,
            'label': 'Speed %',
            'tooltip': 'Speaking rate adjustment. 0 = normal, +50 = 50% faster, -50 = 50% slower'
        },
        'pitch': {
            'type': 'number_int', 'default': 0, 'min': -50, 'max': 50,
            'label': 'Pitch (Hz)',
            'tooltip': 'Voice pitch adjustment in Hz. 0 = normal, +50 = higher pitch, -50 = lower pitch'
        },
        'volume': {
            'type': 'number_int', 'default': 0, 'min': -50, 'max': 50,
            'label': 'Volume %',
            'tooltip': 'Volume adjustment. 0 = normal, +50 = 50% louder, -50 = 50% quieter'
        },
    }


def _get_background_loop():
    """
    Returns a singleton asyncio event loop running forever in its own
    daemon thread, starting it on first use. Returns None if the loop
    thread failed to start in time, so callers can fall back to the
    old (slower but always-correct) per-call approach rather than crash.
    """
    global _background_loop, _background_loop_thread
    with _background_loop_lock:
        if _background_loop is not None and _background_loop.is_running():
            return _background_loop

        loop_ready = threading.Event()
        loop_holder = {}

        def _run_loop():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop_holder['loop'] = loop
            loop_ready.set()
            loop.run_forever()

        thread = threading.Thread(target=_run_loop, name='sftts-edgetts-loop', daemon=True)
        thread.start()

        if not loop_ready.wait(timeout=10):
            logger.warning("EdgeTTS: background event loop failed to start within 10s")
            return None

        _background_loop = loop_holder.get('loop')
        _background_loop_thread = thread
        return _background_loop


def _get_request_gate(size):
    global _request_gate, _request_gate_size
    size = max(1, int(size or 1))
    with _request_gate_lock:
        if _request_gate is None or _request_gate_size != size:
            _request_gate = threading.BoundedSemaphore(size)
            _request_gate_size = size
        return _request_gate


def _is_recent_connectivity_failure():
    return time.time() < _edge_connectivity_failure_until


def _connectivity_cooldown_remaining():
    """Seconds left in the batch-wide pause (0.0 when none is active)."""
    return max(0.0, _edge_connectivity_failure_until - time.time())


def _mark_edge_connectivity_failure():
    """Pause ALL EdgeTTS requests for DEFAULT_EDGE_CONNECTIVITY_BACKOFF_SECONDS.

    Purpose, and the only reason this global exists: a *hard* connection
    failure (DNS, refused/reset TCP, TLS, dead proxy) means the machine is
    offline, so every other queued request would burn its retries on the same
    dead link.  A short batch-wide pause is cheaper than 3 000 failed attempts.

    HTTP 429/503 are NOT connectivity failures: the link is healthy and only
    this request was throttled, so they get their own per-request backoff and
    never touch this deadline (otherwise one throttle froze all three workers
    for a minute - the measured cause of the 63 s / 54 s gaps in a 50-note run).
    """
    global _edge_connectivity_failure_until
    _edge_connectivity_failure_until = time.time() + DEFAULT_EDGE_CONNECTIVITY_BACKOFF_SECONDS


async def _sleep(seconds):
    """Indirection so tests can neutralise retry waits (patch this name)."""
    await asyncio.sleep(seconds)


def _release_abandoned_slot(gate):
    """Release one permit if an abandoned acquire eventually takes it."""

    def _release(future):
        try:
            if not future.cancelled() and future.result():
                gate.release()
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug(f"EdgeTTS: could not release an abandoned request slot: {exc}")

    return _release


async def _acquire_request_slot(gate, deadline):
    """Take one permit, bounded by this text's deadline.

    ``asyncio.to_thread`` cannot be cancelled: cancelling the await leaves the
    worker thread blocked in ``acquire()``.  It can then take a permit after the
    caller is gone and nobody releases it - one cancellation used to leak a slot
    for the rest of the process, and every later chunk then blocked forever.
    A shield keeps the acquire alive through cancellation and a done-callback
    returns any permit that abandoned thread eventually takes.
    """
    timeout = max(0.5, deadline - time.monotonic())
    slot = asyncio.ensure_future(asyncio.to_thread(gate.acquire))
    try:
        acquired = await asyncio.wait_for(asyncio.shield(slot), timeout=timeout)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        slot.add_done_callback(_release_abandoned_slot(gate))
        raise
    return bool(acquired)


def _header_value(exception, name):
    """Read one header off an exception without assuming its type."""
    headers = getattr(exception, 'headers', None)
    if not headers:
        return None
    try:
        return headers.get(name)
    except Exception:
        return None


def _parse_retry_after(value):
    """Seconds from a Retry-After header; ``None`` when absent/unparseable."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        seconds = float(text)
    except (TypeError, ValueError):
        try:
            from email.utils import parsedate_to_datetime
            target = parsedate_to_datetime(text)
            if target is None:
                return None
            seconds = target.timestamp() - time.time()
        except (TypeError, ValueError, IndexError, OverflowError):
            return None
    if seconds < 0:
        return None
    return seconds


def _retry_delay_seconds(outcome, attempt, backoff_step, retry_after=None,
                         cooldown_remaining=0.0, remaining_budget=0.0):
    """Delay before the next attempt for one text.

    * ``rate_limited`` (429/503): ``Retry-After`` when the server sends it,
      otherwise the usual stepped backoff, always capped at
      DEFAULT_EDGE_RATE_LIMIT_MAX_DELAY_SECONDS.  Other texts keep running.
    * ``connectivity`` (hard): honour the batch-wide pause, but never past this
      text's own budget.
    * anything else: stepped backoff with jitter.

    Every delay is clipped to the text's remaining budget so a retry can never
    outlive it.
    """
    step = max(1, int(backoff_step or DEFAULT_RETRY_BACKOFF_SECONDS))
    base = max(1, attempt) * step * random.uniform(0.75, 1.25)
    if outcome == 'rate_limited':
        hint = retry_after if retry_after and retry_after > 0 else base
        delay = min(hint, DEFAULT_EDGE_RATE_LIMIT_MAX_DELAY_SECONDS)
    elif outcome == 'connectivity':
        delay = max(base, min(cooldown_remaining or 0.0, DEFAULT_EDGE_CONNECTIVITY_BACKOFF_SECONDS))
    else:
        delay = base
    if remaining_budget <= 0:
        return 0.0
    return max(0.0, min(delay, remaining_budget))


# The probe targets the host that actually carries synthesis.  A probe against
# www.bing.com tested a different service, so an unrelated hiccup failed the
# probe while api.msedgeservices.com was perfectly reachable - and the old code
# turned that into [None] for the whole chunk, without a log line, a metric or
# a retry.
_PRECHECK_FALLBACK_HOST = 'api.msedgeservices.com'
DEFAULT_EDGE_PREFLIGHT_TIMEOUT_SECONDS = 5
DEFAULT_EDGE_PREFLIGHT_RETRY_DELAY_SECONDS = 1.0


def _synth_endpoint_host():
    """Host of the vendored synthesis endpoint, so the probe follows the patch."""
    try:
        from edge_tts import constants as edge_tts_constants
        base = getattr(edge_tts_constants, 'SYNTH_BASE_URL', '') or ''
        host = base.split('/')[0].strip()
        if host and ' ' not in host:
            return host.split(':')[0] or _PRECHECK_FALLBACK_HOST
    except Exception as e:
        logger.debug(f"EdgeTTS: could not read SYNTH_BASE_URL, using {_PRECHECK_FALLBACK_HOST}: {e}")
    return _PRECHECK_FALLBACK_HOST


def _probe_synth_host(host=None):
    """One TCP connect to the synthesis host. ``True`` when it accepts."""
    try:
        with socket.create_connection(
            (host or _synth_endpoint_host(), 443),
            timeout=DEFAULT_EDGE_PREFLIGHT_TIMEOUT_SECONDS,
        ):
            return True
    except Exception:
        return False


def _is_edge_connectivity_available():
    """Hard preflight gate; retried once so a socket hiccup cannot drop a chunk.

    When it fails, the caller skips every text in this chunk and records
    ``preflight_failed``, so this is not an optional optimisation.  Being
    offline is detected again per request, but the gate exists to avoid spending
    the chunk's retry budget on a dead link.
    """
    host = _synth_endpoint_host()
    for attempt in range(2):
        if _probe_synth_host(host):
            return True
        if attempt == 0 and DEFAULT_EDGE_PREFLIGHT_RETRY_DELAY_SECONDS > 0:
            time.sleep(DEFAULT_EDGE_PREFLIGHT_RETRY_DELAY_SECONDS)
    if not _is_recent_connectivity_failure():
        _mark_edge_connectivity_failure()
    return False

def run_async_safe(coro):
    """
    Safely run an asyncio coroutine from a synchronous context.
    Works whether or not an event loop is already running in the current thread.
    """
    try:
        # Check if there's a running loop in the current thread
        asyncio.get_running_loop()
        # If yes, we can't use asyncio.run() or run_until_complete() here.
        # Submit to the reused background loop instead of creating a new
        # thread + event loop for this single call (root cause 2.1 fix).
        background_loop = _get_background_loop()
        if background_loop is not None:
            return asyncio.run_coroutine_threadsafe(coro, background_loop).result()

        # Safety net: background loop failed to start - fall back to the
        # old, slower but always-correct per-call approach rather than
        # crash the caller.
        logger.warning("EdgeTTS: background loop unavailable, falling back to a one-off thread+loop for this call")
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(asyncio.run, coro).result()
    except RuntimeError:
        # No loop running in this thread, safe to use asyncio.run()
        return asyncio.run(coro)

class EdgeTTS(service.ServiceBase):
    def __init__(self):
        service.ServiceBase.__init__(self)

    @property
    def service_type(self) -> constants.ServiceType:
        return constants.ServiceType.tts

    @property
    def service_fee(self) -> constants.ServiceFee:
        return constants.ServiceFee.free

    def enabled_by_default(self):
        return True

    def configuration_options(self):
        return {}

    def advanced_configuration_options(self):
        """Advanced settings for EdgeTTS (hidden in dropdown)"""
        return {
            'concurrency_workers': ('number', f'Concurrency Workers (1-{batch_constants.EDGETTS_MAX_WORKERS})', batch_constants.EDGETTS_MAX_WORKERS, 1, batch_constants.EDGETTS_MAX_WORKERS),
            'max_retries': ('number', 'Retry Attempts', DEFAULT_MAX_RETRIES, 0, 5),
            'initial_delay_min_ms': ('number', 'Minimum Request Jitter (ms)', DEFAULT_INITIAL_DELAY_MIN_MS, 0, 10000),
            'initial_delay_max_ms': ('number', 'Maximum Request Jitter (ms)', DEFAULT_INITIAL_DELAY_MAX_MS, 0, 15000),
            'wave_start_stagger_ms': ('number', 'Wave Start Stagger (ms)', DEFAULT_WAVE_START_STAGGER_MS, 0, 2000),
            'retry_backoff_seconds': ('number', 'Retry Backoff Step (seconds)', DEFAULT_RETRY_BACKOFF_SECONDS, 1, 30),
            'pacing_enabled': ('bool', 'Adaptive pacing when Microsoft throttles (429)', False),
            'debug_logging': ('bool', 'Enable Debug Logging for EdgeTTS', False)
        }

    def _build_edge_options(self, options: dict):
        speed_val = int(options.get('speed', 0) or 0)
        pitch_val = int(options.get('pitch', 0) or 0)
        volume_val = int(options.get('volume', 0) or 0)
        rate_str = f"{'+' if speed_val >= 0 else ''}{speed_val}%"
        pitch_str = f"{'+' if pitch_val >= 0 else ''}{pitch_val}Hz"
        volume_str = f"{'+' if volume_val >= 0 else ''}{volume_val}%"
        return rate_str, pitch_str, volume_str

    def _is_rate_limit_error(self, exception: Exception) -> bool:
        """HTTP 429/503: this request was throttled; the network is fine."""
        status = getattr(exception, 'status', None)
        if status in (429, 503):
            return True
        err = str(exception).lower()
        return any(x in err for x in ['429', '503', 'too many requests', 'rate limit'])

    def _is_connectivity_error(self, exception: Exception) -> bool:
        """Hard transport failure: DNS, refused/reset TCP, TLS, dead proxy.

        Deliberately excludes 429/503.  Those mean "slow down", not "offline",
        and must never pause the whole batch (see _mark_edge_connectivity_failure).
        """
        if self._is_rate_limit_error(exception):
            return False
        if isinstance(exception, aiohttp.ClientConnectionError):
            return True
        if isinstance(exception, OSError):
            return True
        err = str(exception).lower()
        return any(x in err for x in [
            'name resolution', 'getaddrinfo', 'network is unreachable', 'no route to host',
        ])

    def _is_timeout_error(self, exception: Exception) -> bool:
        return isinstance(exception, asyncio.TimeoutError)

    def _is_truncated_audio_error(self, exception: Exception) -> bool:
        """Audio arrived but ``turn.end`` never did (raised by the vendored patch)."""
        if 'IncompleteAudio' in type(exception).__name__:
            return True
        err = str(exception).lower()
        return 'turn.end' in err or 'turn never ended' in err

    def _is_no_audio_error(self, exception: Exception):
        error_type = type(exception).__name__
        error_message = str(exception)
        return (
            'NoAudioReceived' in error_type
            or 'No audio' in error_message
            or 'no audio' in error_message.lower()
            or self._is_truncated_audio_error(exception)
        )

    @staticmethod
    def _extract_close_code(exception: Exception):
        """WebSocket close code when the exception carries one (e.g. 1006)."""
        code = getattr(exception, 'code', None)
        if isinstance(code, int) and 1000 <= code <= 4999:
            return code
        # Only a WebSocket exception's text can carry a close code.  The
        # truncation message embeds a byte count ("1024 bytes before close"),
        # which a catch-all regex recorded as close code 1024.
        name = type(exception).__name__
        if 'WebSocket' not in name and not name.startswith('WS'):
            return None
        match = re.search(r'\b(10\d\d)\b', str(exception))
        if match:
            return int(match.group(1))
        return None

    def _classify_error(self, exception: Exception, close_code=None, audio_bytes=0) -> str:
        """Map an exception to one metrics bucket, most specific first.

        ``closed_before_audio`` means the socket died before any audio arrived;
        ``incomplete_audio`` means bytes arrived but ``turn.end`` never did.  A
        1006 close is the server-side signature of both, so the byte count
        (not the code alone) decides which bucket the attempt belongs to.
        """
        if self._is_timeout_error(exception):
            return 'timeout'
        if self._is_rate_limit_error(exception):
            return 'rate_limited'
        if self._is_auth_error(exception):
            return 'auth_403'
        if self._is_truncated_audio_error(exception):
            if audio_bytes and audio_bytes > 0:
                return 'incomplete_audio'
            return 'closed_before_audio'
        if close_code == 1006:
            return 'closed_before_audio'
        if self._is_no_audio_error(exception):
            return 'no_audio'
        if self._is_connectivity_error(exception):
            return 'connectivity'
        return 'other'

    def _is_auth_error(self, exception: Exception) -> bool:
        # A present status code is authoritative: only 401/403 count as
        # auth failures. Fall back to name/message matching only when the
        # exception carries no status (e.g. plain OSError from connect()).
        # SkewAdjustmentError is deliberately NOT auth: clock skew is a
        # local-clock issue, not a credential/network-block issue.
        status = getattr(exception, 'status', None)
        if status is not None:
            return status in (401, 403)
        if type(exception).__name__ == 'WSServerHandshakeError':
            return True
        # Word-boundary match so codes embedded in longer numbers
        # (e.g. '14030') do not count.
        return bool(re.search(r'\b40[13]\b', str(exception)))

    def _describe_error(self, exception: Exception) -> str:
        detail = f"{type(exception).__name__}: {exception}"
        status = getattr(exception, 'status', None)
        if status is not None and str(status) not in detail:
            detail = f"HTTP {status} {detail}"
        return detail

    def _friendly_error_message(self, exception: Exception, text: str, voice_key: str):
        if self._is_timeout_error(exception):
            return (
                "Microsoft Edge TTS request timed out. "
                "The server took too long to respond for this text. "
                f"Voice: {voice_key}; text: {text[:120]}"
            )
        if self._is_truncated_audio_error(exception):
            return (
                "Microsoft Edge TTS closed the connection before the audio finished. "
                "The partial audio from this attempt was discarded; the request is retried. "
                f"Voice: {voice_key}; text: {text[:120]}"
            )
        if self._is_rate_limit_error(exception) or self._is_no_audio_error(exception):
            return (
                "Microsoft Edge TTS returned no audio. This usually means the service "
                "temporarily limited the connection because too many requests were made. "
                "Please wait 15-30 minutes, or reduce EdgeTTS concurrency/delay settings. "
                f"Voice: {voice_key}; text: {text[:120]}"
            )
        if self._is_connectivity_error(exception):
            return (
                "Microsoft Edge TTS could not connect to the internet. "
                "Please check your connection and try again. "
                f"Voice: {voice_key}; text: {text[:120]}"
            )
        if self._is_auth_error(exception):
            return (
                "Microsoft Edge TTS rejected the request "
                f"({self._describe_error(exception)}). "
                "This usually means the service blocked this network or client. "
                "Please check your connection and try again later. "
                f"Voice: {voice_key}; text: {text[:120]}"
            )
        return self._describe_error(exception)

    def _normalize_text(self, text: str):
        text = unicodedata.normalize('NFC', str(text or ''))
        text = re.sub(r'[\u200b\u200c\u200d\u200e\u200f\ufeff]', '', text)
        text = ''.join(ch if ch in '\n\r\t' or unicodedata.category(ch)[0] != 'C' else ' ' for ch in text)
        return re.sub(r'\s+', ' ', text).strip()

    def voice_list(self) -> List[voice.TtsVoice_v3]:
        # Use run_async_safe to avoid loop conflicts
        try:
            voices_data = run_async_safe(edge_tts.VoicesManager.create())

            voices = []
            for v in voices_data.voices:
                # Map EdgeTTS locale to AudioLanguage
                audio_lang = _audio_language_for_locale(v['Locale'])

                if audio_lang:
                    gender = constants.Gender.Male if v['Gender'] == 'Male' else constants.Gender.Female
                    voices.append(voice.build_voice_v3(
                        name=v['FriendlyName'],
                        gender=gender,
                        language=audio_lang,
                        service=self,
                        voice_key=v['ShortName'],
                        options=_edge_voice_options()
                    ))
            return voices
        except Exception as e:
            logger.error(f"EdgeTTS: Error fetching voice list: {e}")
            return []

    def resolve_unlisted_voice(self, voice_id) -> Optional[voice.TtsVoice_v3]:
        """Rebuild a voice that Microsoft removed from the published list.

        EdgeTTS still synthesizes many delisted ShortNames, so a preset saved
        before the removal keeps working.  Anything that is not a neural
        ShortName spelling a known locale is refused.
        """
        voice_key = getattr(voice_id, 'voice_key', None)
        if isinstance(voice_key, dict):
            voice_key = voice_key.get('name', voice_key.get('id'))
        if not isinstance(voice_key, str):
            return None
        key = voice_key.strip()
        if not _UNLISTED_VOICE_KEY_RE.match(key):
            return None
        # Only neural voices are worth rebuilding: the last segment names them.
        if not key.rsplit('-', 1)[-1].endswith('Neural'):
            return None
        audio_language = _audio_language_for_voice_key(key)
        if audio_language is None:
            return None
        logger.info(f"EdgeTTS: voice '{key}' is not in the published list but can still be rebuilt")
        return voice.build_voice_v3(
            name=key,
            gender=constants.Gender.Any,
            language=audio_language,
            service=self,
            voice_key=key,
            options=_edge_voice_options()
        )

    def get_tts_audio(self, source_text, voice: voice.TtsVoice_v3, options):
        # Implementation for single request
        results = self.get_tts_audio_batch([source_text], voice, options)
        if results and results[0]:
            return results[0]
        raise errors.RequestError(source_text, voice, "EdgeTTS failed to generate audio")

    def _read_batch_settings(self):
        debug_enabled = self.get_configuration_value_optional('debug_logging', False)
        max_retries = self.get_int_configuration_value('max_retries', DEFAULT_MAX_RETRIES)
        initial_delay_min_ms = self.get_int_configuration_value('initial_delay_min_ms', DEFAULT_INITIAL_DELAY_MIN_MS)
        initial_delay_max_ms = self.get_int_configuration_value('initial_delay_max_ms', DEFAULT_INITIAL_DELAY_MAX_MS)
        wave_start_stagger_ms = self.get_int_configuration_value('wave_start_stagger_ms', DEFAULT_WAVE_START_STAGGER_MS)
        retry_backoff_seconds = self.get_int_configuration_value('retry_backoff_seconds', DEFAULT_RETRY_BACKOFF_SECONDS)
        requested_workers = self.get_int_configuration_value('concurrency_workers', batch_constants.EDGETTS_MAX_WORKERS)
        concurrency_workers = min(batch_constants.EDGETTS_MAX_WORKERS, max(1, requested_workers))
        # Adaptive pacing is opt-in and only engages on a batch big enough to
        # trip the server limit; the pacer itself decides from unique_tasks.
        # Both reserve() AND note() are gated on `pacing_active`: with the
        # option off nothing is reserved or recorded, so a run's pacer_*
        # metrics stay 0/None instead of reporting a rate nobody applied.
        pacing_enabled = bool(self.get_configuration_value_optional('pacing_enabled', False))
        pacing_active = pacing_enabled and edgetts_pacer.pacer.enabled
        if not pacing_active and edgetts_pacer.pacer.enabled:
            # The pacer is process-wide.  If a previous batch (or another
            # caller) left it enabled, clear it here so this call cannot
            # inherit a rate it never asked for.
            edgetts_pacer.pacer.reset()

        if initial_delay_max_ms < initial_delay_min_ms:
            initial_delay_min_ms, initial_delay_max_ms = initial_delay_max_ms, initial_delay_min_ms

        return {
            'debug_enabled': debug_enabled,
            'max_retries': max_retries,
            'initial_delay_min_ms': initial_delay_min_ms,
            'initial_delay_max_ms': initial_delay_max_ms,
            'wave_start_stagger_ms': wave_start_stagger_ms,
            'retry_backoff_seconds': retry_backoff_seconds,
            'requested_workers': requested_workers,
            'concurrency_workers': concurrency_workers,
            'pacing_active': pacing_active,
        }

    def get_tts_audio_batch(self, source_texts: List[str], voice: voice.TtsVoice_v3, options: dict) -> List[Optional[bytes]]:
        """
        Synthesize multiple texts in one asyncio loop, at most
        ``concurrency_workers`` requests in flight (global semaphore).

        Metrics count every attempt as ``attempts``, every attempt that did
        not return audio (including a 429 that a later attempt recovered) as
        ``attempts_failed``, and every text still without audio at the end of
        the call as ``texts_failed``.

        Retry policy, per text and bounded by an absolute budget:
        * 429/503 -> per-request backoff (Retry-After honoured, capped at
          DEFAULT_EDGE_RATE_LIMIT_MAX_DELAY_SECONDS).  The global cooldown is
          NOT touched, so a throttle no longer freezes the other workers.
        * hard connection failure (DNS / refused TCP / TLS) -> the batch-wide
          pause, because then the whole machine is offline.
        * one text may spend EDGETTS_TASK_TIMEOUT_SECONDS in total across all
          attempts; a single attempt is capped at
          DEFAULT_EDGE_ATTEMPT_TIMEOUT_SECONDS (a silent server used to hold a
          permit for 180 s per attempt).
        * after the workers drain, every text still without audio gets one
          sequential retry, spaced 2-5 s, inside
          DEFAULT_EDGE_SECOND_PASS_TOTAL_SECONDS.
        """
        if not source_texts:
            return []

        settings = self._read_batch_settings()
        debug_enabled = settings['debug_enabled']
        max_retries = settings['max_retries']
        initial_delay_min_ms = settings['initial_delay_min_ms']
        initial_delay_max_ms = settings['initial_delay_max_ms']
        wave_start_stagger_ms = settings['wave_start_stagger_ms']
        retry_backoff_seconds = settings['retry_backoff_seconds']
        requested_workers = settings['requested_workers']
        concurrency_workers = settings['concurrency_workers']
        pacing_active = settings['pacing_active']

        normalized_texts = [self._normalize_text(text) for text in source_texts]
        run = edgetts_metrics.start_call(
            cap=concurrency_workers,
            requested=requested_workers,
            text_count=len(normalized_texts),
            char_count=sum(len(text) for text in normalized_texts),
        )

        if not _is_edge_connectivity_available():
            # Always logged (not gated on debug_logging) and recorded as
            # preflight_failed: this path can discard a whole chunk, so it must
            # never be silent.
            logger.warning(
                "EdgeTTS: network probe to %s:443 failed twice; skipping %d text(s) "
                "for this chunk and pausing EdgeTTS for %ds"
                % (_synth_endpoint_host(), len(normalized_texts),
                   DEFAULT_EDGE_CONNECTIVITY_BACKOFF_SECONDS)
            )
            edgetts_metrics.finish_call(
                run,
                skipped_texts=len(normalized_texts),
                skip_reason='preflight',
                audio_count=0,
                skipped_bucket='preflight_failed',
            )
            return [None] * len(source_texts)

        task_budget_seconds = float(batch_constants.EDGETTS_TASK_TIMEOUT_SECONDS)

        async def _stream_batch():
            rate_str, pitch_str, volume_str = self._build_edge_options(options)
            request_gate = _get_request_gate(concurrency_workers)
            # Last bucket seen for a text: the second pass must not retry a
            # permanent auth failure and cannot see it from ``results`` alone.
            last_outcome = {}

            async def _fetch_one(index, text, worker_index, budget_seconds, max_attempts, stagger=True):
                if stagger and worker_index > 0 and wave_start_stagger_ms > 0:
                    await _sleep((worker_index * wave_start_stagger_ms) / 1000)

                if stagger and initial_delay_max_ms > 0:
                    delay = random.uniform(initial_delay_min_ms, initial_delay_max_ms) / 1000
                    await _sleep(delay)

                deadline = time.monotonic() + budget_seconds
                attempts_made = 0

                while True:
                    acquired = False
                    attempt_started = None
                    retry_delay = None
                    received_bytes = 0
                    try:
                        if deadline - time.monotonic() <= 0.25:
                            edgetts_metrics.record_attempt(run, 'timeout', 0.0, attempt=attempts_made + 1)
                            last_outcome[index] = 'timeout'
                            logger.warning(
                                f"EdgeTTS Batch: per-text budget of {budget_seconds:.0f}s exhausted "
                                f"for '{text[:20]}...'"
                            )
                            return index, None

                        if pacing_active:
                            # Reserve before acquiring the permit: sleeping
                            # while holding one would shrink the cap to 1.
                            pace_delay = edgetts_pacer.pacer.reserve()
                            if pace_delay > 0:
                                await _sleep(pace_delay)

                        acquired = await _acquire_request_slot(request_gate, deadline)
                        if not acquired:
                            edgetts_metrics.record_attempt(run, 'timeout', 0.0, attempt=attempts_made + 1)
                            last_outcome[index] = 'timeout'
                            return index, None
                        # m1: time the request itself, not the queue wait, so
                        # p50/p95/max describe server latency.
                        attempt_started = time.perf_counter()

                        remaining = deadline - time.monotonic()
                        attempt_timeout = max(0.5, min(float(DEFAULT_EDGE_ATTEMPT_TIMEOUT_SECONDS), remaining))
                        attempts_made += 1

                        if debug_enabled:
                            logger.debug(
                                f"EdgeTTS: Starting synthesis for '{text[:20]}...' "
                                f"(attempt {attempts_made}/{max_attempts + 1}, timeout {attempt_timeout:.0f}s)"
                            )

                        communicate = edge_tts.Communicate(
                            text, voice.voice_key,
                            rate=rate_str, pitch=pitch_str, volume=volume_str
                        )

                        async def _collect_audio():
                            nonlocal received_bytes
                            parts = []
                            async for chunk in communicate.stream():
                                if chunk["type"] == "audio":
                                    parts.append(chunk["data"])
                                    received_bytes += len(chunk["data"])
                            return b"".join(parts)

                        data = await asyncio.wait_for(_collect_audio(), timeout=attempt_timeout)

                        if data:
                            if pacing_active:
                                edgetts_pacer.pacer.note('ok')
                            last_outcome[index] = 'ok'
                            edgetts_metrics.record_attempt(
                                run, 'ok', time.perf_counter() - attempt_started,
                                attempt=attempts_made, audio_bytes=len(data),
                            )
                            return index, data

                        raise errors.RequestError(text, voice, "EdgeTTS returned empty audio")
                    except Exception as e:
                        duration = 0.0 if attempt_started is None else time.perf_counter() - attempt_started
                        close_code = self._extract_close_code(e)
                        outcome = self._classify_error(e, close_code, audio_bytes=received_bytes)
                        last_outcome[index] = outcome
                        if pacing_active:
                            edgetts_pacer.pacer.note(outcome)
                        edgetts_metrics.record_attempt(
                            run, outcome, duration,
                            attempt=attempts_made, close_code=close_code,
                        )

                        if outcome == 'connectivity':
                            # Hard transport failure only: see
                            # _mark_edge_connectivity_failure for why this is global.
                            _mark_edge_connectivity_failure()
                            logger.warning(
                                f"EdgeTTS Batch: Connection failure for text '{text[:20]}...': "
                                f"{self._friendly_error_message(e, text, voice.voice_key)}"
                            )
                        elif debug_enabled:
                            logger.debug(
                                f"EdgeTTS: attempt {attempts_made} failed for '{text[:20]}...': "
                                f"{type(e).__name__}: {e}"
                            )

                        remaining_budget = deadline - time.monotonic()
                        if attempts_made > max_attempts or remaining_budget <= 0.5:
                            logger.warning(
                                f"EdgeTTS Batch: Exception for text '{text[:20]}...': "
                                f"{self._friendly_error_message(e, text, voice.voice_key)}"
                            )
                            return index, None

                        retry_after = None
                        if outcome == 'rate_limited':
                            retry_after = _parse_retry_after(_header_value(e, 'Retry-After'))
                        retry_delay = _retry_delay_seconds(
                            outcome, attempts_made, retry_backoff_seconds,
                            retry_after=retry_after,
                            cooldown_remaining=_connectivity_cooldown_remaining(),
                            remaining_budget=remaining_budget,
                        )
                    finally:
                        if acquired:
                            request_gate.release()

                    if retry_delay is None:
                        return index, None
                    await _sleep(retry_delay)

            results = [None] * len(normalized_texts)
            spent_seconds = {}
            work_queue = asyncio.Queue()
            for item in enumerate(normalized_texts):
                work_queue.put_nowait(item)

            async def _worker(worker_index):
                while True:
                    try:
                        index, text = work_queue.get_nowait()
                    except asyncio.QueueEmpty:
                        return
                    started = time.monotonic()
                    try:
                        result_index, data = await _fetch_one(
                            index, text, worker_index, task_budget_seconds, max_retries
                        )
                        results[result_index] = data
                    finally:
                        # Remember the budget each text already burned so the
                        # second pass cannot grant it a fresh 60 s.
                        spent_seconds[index] = time.monotonic() - started
                        work_queue.task_done()

            worker_count = min(concurrency_workers, len(normalized_texts))
            workers = [
                asyncio.create_task(_worker(worker_index))
                for worker_index in range(worker_count)
            ]
            await asyncio.gather(*workers)
            await _retry_missing(results, _fetch_one, spent_seconds, last_outcome)
            return results

        async def _retry_missing(results, fetch_one, spent_seconds, last_outcome):
            """One sequential retry for texts that produced no audio.

            Failures are usually transient (a 429 burst, one truncated stream)
            and the pool has just stopped loading the service, so one spaced
            retry recovers most of the tail instead of failing the note.
            """
            failed = [index for index, data in enumerate(results) if data is None]
            if not failed:
                return
            if _is_recent_connectivity_failure():
                logger.warning(f"EdgeTTS: second pass skipped for {len(failed)} text(s), connection is down")
                return

            pass_deadline = time.monotonic() + DEFAULT_EDGE_SECOND_PASS_TOTAL_SECONDS
            recovered = 0
            for index in failed:
                if time.monotonic() >= pass_deadline:
                    break
                if last_outcome.get(index) == 'auth_403':
                    # 401/403 are permanent for this run; hammering them for
                    # another 90 s only delays the failure report.
                    continue
                remaining_for_text = task_budget_seconds - spent_seconds.get(index, 0.0)
                if remaining_for_text <= 1.0:
                    continue
                delay = min(
                    random.uniform(
                        DEFAULT_EDGE_SECOND_PASS_DELAY_MIN_SECONDS,
                        DEFAULT_EDGE_SECOND_PASS_DELAY_MAX_SECONDS,
                    ),
                    max(0.0, pass_deadline - time.monotonic()),
                )
                if delay <= 0:
                    break
                await _sleep(delay)
                budget = min(
                    float(DEFAULT_EDGE_ATTEMPT_TIMEOUT_SECONDS),
                    remaining_for_text,
                    pass_deadline - time.monotonic(),
                )
                if budget <= 0.5:
                    break
                _, data = await fetch_one(index, normalized_texts[index], 0, budget, 0, stagger=False)
                if data is not None:
                    results[index] = data
                    last_outcome[index] = 'ok'
                    recovered += 1
            if debug_enabled:
                logger.debug(f"EdgeTTS: second pass recovered {recovered}/{len(failed)} text(s)")

        try:
            start_time = time.time()
            results = run_async_safe(_stream_batch())
            edgetts_metrics.finish_call(
                run, audio_count=sum(1 for result in results if result is not None)
            )

            if debug_enabled:
                duration = time.time() - start_time
                success_count = sum(1 for r in results if r is not None)
                try:
                    from .. import service_logger
                    service_logger.write_log('edgetts', 'runtime', 'OK', 'Batch generated', {
                        'Count': f'{success_count}/{len(source_texts)}',
                        'Duration': f'{duration:.2f}s'
                    })
                except Exception as e:
                    logger.warning(f"Debug logging failed: {e}")

            return results
        except Exception as e:
            logger.error(f"EdgeTTS: Batch execution failed: {e}")
            edgetts_metrics.finish_call(run)
            return [None] * len(source_texts)
