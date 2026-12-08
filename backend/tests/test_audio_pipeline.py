"""Tests for binaural WAV generation and FFmpeg mastering filter chains."""

from pathlib import Path
import shutil
import wave

import numpy as np
import pytest

from app.services.audio_pipeline import (
    SAMPLE_RATE,
    build_master_filter_chain,
    generate_binaural_bed_wav,
    master_session_audio,
    write_silence_wav,
)
from app.services.script_generator import ScriptSegment
from app.services.voice_provider import MockVoiceProvider


@pytest.mark.parametrize(
    ("mode", "atmosphere"),
    [
        ("morning", "binaural_pure"),
        ("driving", "warm_drone"),
        ("sleep", "brown_rain"),
    ],
)
def test_generate_binaural_bed_wav_is_stereo_with_fades(tmp_path: Path, mode, atmosphere):
    out_wav = tmp_path / f"bed_{mode}.wav"
    generate_binaural_bed_wav(out_wav, duration_sec=4.0, mode=mode, atmosphere=atmosphere)

    with wave.open(str(out_wav), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getframerate() == SAMPLE_RATE
        frames = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").reshape(-1, 2)
        assert frames.shape[0] == 4 * SAMPLE_RATE
        assert np.max(np.abs(frames)) > 500
        # Start and end are faded close to zero
        assert np.max(np.abs(frames[:10])) < 50
        assert np.max(np.abs(frames[-10:])) < 50


def test_write_silence_wav(tmp_path: Path):
    out_wav = tmp_path / "silence.wav"
    write_silence_wav(out_wav, seconds=1.5)
    with wave.open(str(out_wav), "rb") as wf:
        assert wf.getnchannels() == 2
        frames = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2")
        assert np.all(frames == 0)


def test_filter_chain_includes_lufs_and_tempo():
    morning_chain = build_master_filter_chain("morning")
    sleep_chain = build_master_filter_chain("sleep")
    assert "atempo=0.93" in morning_chain
    assert "atempo=0.85" in sleep_chain
    assert "loudnorm=I=-16" in morning_chain


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg binary not installed locally")
async def test_full_ffmpeg_mastering_pipeline():
    provider = MockVoiceProvider()
    chunk1 = await provider.synthesize_segment("Respira profundo.", "mock", "morning")
    chunk2 = await provider.synthesize_segment("Hecho está.", "mock", "morning")
    segments = [
        ScriptSegment(kind="speech", text="Respira profundo."),
        ScriptSegment(kind="pause", pause_seconds=1.5),
        ScriptSegment(kind="speech", text="Hecho está."),
    ]
    result = master_session_audio(segments, [chunk1, chunk2], mode="morning", atmosphere="binaural_pure")
    assert len(result.mp3_bytes) > 5000
    assert result.duration_seconds >= 5
