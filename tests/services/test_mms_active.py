"""Integration test for MMS English audio generation.

Anki/Qt are mocked by tests/conftest.py (and the ``anki_mock`` fixture); this
test is skipped when the English MMS model is not installed.
"""

import pytest

from superfreetts_addon.services import service_mms


@pytest.mark.integration
def test_mms_english_generation(anki_mock):
    """Verify that MMS can generate English audio"""
    mms = service_mms.MmsTTS()

    # Check if eng voice is in the list
    voices = mms.voice_list()
    eng_voice = next((v for v in voices if "eng" in v.voice_key), None)

    if not eng_voice:
        pytest.skip("English MMS model not found in voice list")

    print(f"Testing with voice: {eng_voice.name} ({eng_voice.voice_key})")

    # Generate audio
    text = "This is a test of the Meta Multi-Speaker Text-to-Speech system."
    audio_data = mms.get_tts_audio(text, eng_voice, {})

    assert audio_data is not None
    assert len(audio_data) > 0
    print(f"Success! Generated {len(audio_data)} bytes of audio.")


if __name__ == "__main__":
    # Allow manual run
    pytest.main([__file__, "-s"])
