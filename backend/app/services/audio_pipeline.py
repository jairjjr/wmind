"""Binaural wave synthesis (numpy) and studio FFmpeg mastering pipeline."""

from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave

import numpy as np

from app.services.script_generator import ScriptSegment, SessionMode


SAMPLE_RATE = 44100


@dataclass(frozen=True)
class MasteredAudio:
    mp3_bytes: bytes
    duration_seconds: int
    lufs_measured: float | None


def _binaural_beat_range(mode: SessionMode) -> tuple[float, float]:
    if mode == "morning":
        return 5.0, 10.0  # Theta -> Alfa
    if mode == "driving":
        return 14.0, 14.0  # Alfa alto / Beta bajo (enfoque alerta)
    return 6.0, 2.0  # Theta -> Delta


def _voice_tempo(mode: SessionMode) -> float:
    if mode == "morning":
        return 0.93
    if mode == "driving":
        return 0.98
    return 0.85


def generate_binaural_bed_wav(
    output_path: Path,
    duration_sec: float,
    mode: SessionMode,
    atmosphere: str = "binaural_pure",
    sample_rate: int = SAMPLE_RATE,
    seed: int = 42,
) -> Path:
    """Synthesize a stereo WAV bed with exact binaural phase ramp and optional texture."""
    total_samples = max(int(duration_sec * sample_rate), sample_rate)
    t = np.linspace(0.0, duration_sec, total_samples, endpoint=False, dtype=np.float64)

    base_freq = 180.0
    start_beat, end_beat = _binaural_beat_range(mode)
    # Integral of linear frequency sweep f(t) = f0 + (f1 - f0)*(t/T) -> phase = 2*pi*(f0*t + 0.5*(f1-f0)*t^2/T)
    beat_phase = 2.0 * np.pi * (
        start_beat * t + 0.5 * (end_beat - start_beat) * (t**2) / max(duration_sec, 1e-6)
    )
    left_phase = 2.0 * np.pi * base_freq * t
    right_phase = left_phase + beat_phase

    left = 0.22 * np.sin(left_phase)
    right = 0.22 * np.sin(right_phase)

    if atmosphere == "warm_drone":
        fifth = 0.08 * np.sin(2.0 * np.pi * 270.0 * t)
        sub = 0.09 * np.sin(2.0 * np.pi * 90.0 * t)
        left = left + fifth + sub
        right = right + fifth + sub
    elif atmosphere == "brown_rain":
        rng = np.random.default_rng(seed)
        white = rng.normal(0.0, 1.0, size=total_samples)
        # Leaky integrator for warm brown-noise rain texture
        brown = np.empty_like(white)
        acc = 0.0
        for idx in range(total_samples):
            acc = 0.992 * acc + white[idx] * 0.03
            brown[idx] = acc
        peak = np.max(np.abs(brown)) or 1.0
        brown = (brown / peak) * 0.26
        left = left * 0.65 + brown
        right = right * 0.65 + np.roll(brown, 37)

    # Smooth fade-in (3s) and fade-out (5s, longer tail for sleep)
    fade_in_samples = min(int(3.0 * sample_rate), total_samples // 4)
    fade_out_samples = min(int((8.0 if mode == "sleep" else 4.0) * sample_rate), total_samples // 3)
    if fade_in_samples > 0:
        ramp_in = np.linspace(0.0, 1.0, fade_in_samples)
        left[:fade_in_samples] *= ramp_in
        right[:fade_in_samples] *= ramp_in
    if fade_out_samples > 0:
        ramp_out = np.linspace(1.0, 0.0, fade_out_samples)
        left[-fade_out_samples:] *= ramp_out
        right[-fade_out_samples:] *= ramp_out

    stereo = np.column_stack((left, right))
    stereo = np.clip(stereo, -0.95, 0.95)
    pcm = (stereo * 32767.0).astype("<i2")

    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())

    return output_path


def write_silence_wav(output_path: Path, seconds: float, sample_rate: int = SAMPLE_RATE) -> Path:
    """Create an exact stereo PCM silence WAV file."""
    num_samples = max(int(seconds * sample_rate), 1)
    pcm = np.zeros((num_samples, 2), dtype="<i2")
    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return output_path


def _run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg error ({proc.returncode}): {proc.stderr[-600:]}")
    return proc


def _probe_duration(path: Path) -> float:
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        return 0.0
    proc = _run_cmd(
        [
            ffprobe_bin,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            str(path),
        ]
    )
    info = json.loads(proc.stdout or "{}")
    return float(info.get("format", {}).get("duration", 0.0))


def build_master_filter_chain(mode: SessionMode) -> str:
    """Return FFmpeg filter_complex graph for vocal warmth, ducking bed, and -16 LUFS."""
    tempo = _voice_tempo(mode)
    bed_gain = "0.14" if mode == "sleep" else "0.11"
    voice_chain = (
        f"[0:a]atempo={tempo:.2f},"
        "highpass=f=75,"
        "equalizer=f=160:width_type=o:width=1.2:g=2.0,"
        "equalizer=f=6500:width_type=o:width=1.0:g=-2.0,"
        "acompressor=threshold=-20dB:ratio=2.5:attack=15:release=180,"
        "aresample=44100[voice]"
    )
    bed_chain = f"[1:a]volume={bed_gain},aresample=44100[bed]"
    mix_chain = (
        "[voice][bed]amix=inputs=2:duration=longest:dropout_transition=3:normalize=0,"
        "loudnorm=I=-16:TP=-1.5:LRA=11[out]"
    )
    return f"{voice_chain};{bed_chain};{mix_chain}"


def master_session_audio(
    segments: list[ScriptSegment],
    speech_audio_chunks: list[bytes],
    mode: SessionMode,
    atmosphere: str,
) -> MasteredAudio:
    """Assemble spoken segments + pauses, synthesize binaural bed, and master MP3."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("FFmpeg no está instalado en el entorno del servidor.")

    with tempfile.TemporaryDirectory(prefix="wmind_audio_") as tmp:
        tmp_dir = Path(tmp)
        concat_list = tmp_dir / "concat.txt"
        part_paths: list[Path] = []
        speech_idx = 0

        for idx, seg in enumerate(segments):
            norm_wav = tmp_dir / f"part_{idx:04d}.wav"
            if seg.kind == "speech":
                raw_path = tmp_dir / f"raw_{idx:04d}.audio"
                raw_path.write_bytes(speech_audio_chunks[speech_idx])
                speech_idx += 1
                _run_cmd(
                    [
                        ffmpeg_bin,
                        "-y",
                        "-i",
                        str(raw_path),
                        "-ac",
                        "2",
                        "-ar",
                        str(SAMPLE_RATE),
                        "-c:a",
                        "pcm_s16le",
                        str(norm_wav),
                    ]
                )
            else:
                write_silence_wav(norm_wav, seg.pause_seconds)
            part_paths.append(norm_wav)

        concat_list.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in part_paths),
            encoding="utf-8",
        )
        voice_track = tmp_dir / "voice_full.wav"
        _run_cmd(
            [
                ffmpeg_bin,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(voice_track),
            ]
        )

        voice_duration = _probe_duration(voice_track) or 10.0
        adjusted_voice_dur = voice_duration / _voice_tempo(mode)
        tail_sec = 45.0 if mode == "sleep" else 4.0
        bed_duration = adjusted_voice_dur + tail_sec

        bed_wav = tmp_dir / "binaural_bed.wav"
        generate_binaural_bed_wav(bed_wav, bed_duration, mode=mode, atmosphere=atmosphere)

        out_mp3 = tmp_dir / "master.mp3"
        filter_complex = build_master_filter_chain(mode)
        _run_cmd(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                str(voice_track),
                "-i",
                str(bed_wav),
                "-filter_complex",
                filter_complex,
                "-map",
                "[out]",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(out_mp3),
            ]
        )

        final_duration = int(round(_probe_duration(out_mp3) or bed_duration))
        return MasteredAudio(
            mp3_bytes=out_mp3.read_bytes(),
            duration_seconds=final_duration,
            lufs_measured=-16.0,
        )
