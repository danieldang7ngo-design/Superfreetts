"""The engine tables must keep the exact values they replaced."""

import pytest

from superfreetts_addon.engines import engine_registry
from superfreetts_addon.batch import tts_orchestrator


@pytest.mark.unit
def test_service_pool_map_matches_old_table():
    assert list(engine_registry.SERVICE_POOL_MAP.items()) == [
        ('PiperTTS', 'Piper'),
        ('KokoroTTS', 'Kokoro'),
        ('EdgeTTS', 'EdgeTTS'),
        ('MmsTTS', 'MMS'),
        ('SupertonicTTS', 'Supertonic'),
    ]


@pytest.mark.unit
def test_ram_per_process_mb_estimate_matches_old_table():
    assert list(engine_registry.RAM_PER_PROCESS_MB_ESTIMATE.items()) == [
        ('PiperTTS', 200),
        ('KokoroTTS', 2400),
        ('MmsTTS', 500),
        ('SupertonicTTS', 700),
    ]


@pytest.mark.unit
def test_expensive_services_matches_old_set():
    assert engine_registry.EXPENSIVE_SERVICES == {
        'PiperTTS',
        'KokoroTTS',
        'MmsTTS',
        'SupertonicTTS',
    }
    assert type(engine_registry.EXPENSIVE_SERVICES) is set


@pytest.mark.unit
def test_service_priority_order_matches_old_list():
    assert engine_registry.SERVICE_PRIORITY_ORDER == [
        "EdgeTTS",
        "PiperTTS",
        "KokoroTTS",
        "MmsTTS",
    ]
    assert type(engine_registry.SERVICE_PRIORITY_ORDER) is list


@pytest.mark.unit
def test_chunk_batch_size_by_engine_matches_old_table():
    assert list(engine_registry.CHUNK_BATCH_SIZE_BY_ENGINE.items()) == [
        ('EdgeTTS', 3),
        ('PiperTTS', 5),
        ('KokoroTTS', 5),
        ('MmsTTS', 5),
        ('Piper', 5),
        ('Kokoro', 5),
        ('MMS', 5),
        ('SupertonicTTS', 5),
        ('Supertonic', 5),
    ]


@pytest.mark.unit
def test_is_managed_service_true_for_names_in_service_pool_map():
    # EdgeTTS has its own pool entry, so it counts as managed here.
    for name in ("PiperTTS", "KokoroTTS", "EdgeTTS", "MmsTTS", "SupertonicTTS"):
        assert engine_registry.is_managed_service(name) is True


@pytest.mark.unit
def test_is_managed_service_false_for_other_names():
    for name in ("GoogleTranslate", "OpenAI", "UnknownTTS", ""):
        assert engine_registry.is_managed_service(name) is False


@pytest.mark.unit
def test_tts_orchestrator_ram_estimate_is_registry_object():
    assert (
        tts_orchestrator.RAM_PER_PROCESS_MB_ESTIMATE
        is engine_registry.RAM_PER_PROCESS_MB_ESTIMATE
    )


@pytest.mark.unit
def test_tts_orchestrator_service_pool_map_is_registry_object():
    assert tts_orchestrator.SERVICE_POOL_MAP is engine_registry.SERVICE_POOL_MAP
