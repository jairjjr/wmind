"""Tests for VoiceProvider Adapter Pattern."""

import pytest

from app.config import Settings
from app.services.voice_provider import (
    ElevenLabsProvider,
    FishAudioProvider,
    MockVoiceProvider,
    VoiceProviderError,
    build_voice_provider,
)


async def test_mock_voice_provider_synthesizes_valid_wav():
    provider = MockVoiceProvider()
    wav_bytes = await provider.synthesize_segment(
        "Soy el Arquitecto de mi vida.",
        voice_id="mock",
        mode="morning",
    )
    assert wav_bytes[:4] == b"RIFF"
    assert len(wav_bytes) > 1000


def test_build_voice_provider_switches_by_config():
    mock_cfg = Settings(voice_provider="mock")
    assert isinstance(build_voice_provider(mock_cfg), MockVoiceProvider)

    fish_cfg = Settings(voice_provider="fish_audio", fish_audio_api_key="test-key")
    assert isinstance(build_voice_provider(fish_cfg), FishAudioProvider)

    el_cfg = Settings(voice_provider="elevenlabs", elevenlabs_api_key="test-key")
    assert isinstance(build_voice_provider(el_cfg), ElevenLabsProvider)


def test_missing_api_key_raises_clean_error():
    with pytest.raises(VoiceProviderError):
        FishAudioProvider(api_key="")
    with pytest.raises(VoiceProviderError):
        ElevenLabsProvider(api_key="")
