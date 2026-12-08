"""Asynchronous session generation pipeline with dynamic ETA estimation."""

import asyncio
from datetime import datetime, timezone
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import SessionLocal
from app.models import AudioJob, AudioSession, DailyCheckin, VaultCore, VoiceProfile
from app.services.audio_pipeline import master_session_audio
from app.services.push_service import send_session_ready_push
from app.services.script_generator import (
    ScriptSegment,
    SessionMode,
    generate_script_with_gemini,
    parse_script_segments,
)
from app.services.storage_service import StorageService
from app.services.vault_loader import select_anchors_for_session
from app.services.voice_provider import BaseVoiceProvider, build_voice_provider

logger = logging.getLogger(__name__)


def estimate_generation_seconds(
    db: Session,
    provider: BaseVoiceProvider,
    mode: SessionMode,
    duration_min: int,
) -> tuple[int, dict[str, int]]:
    """Compute realistic ETA breakdown using recent historical jobs + provider profile."""
    recent_sessions = list(
        db.scalars(
            select(AudioSession)
            .where(AudioSession.mode == mode)
            .order_by(AudioSession.created_at.desc())
            .limit(8)
        )
    )
    script_sec = 4
    est_segments = max(6, int(duration_min * (1.2 if mode == "driving" else 0.9)))
    tts_sec = max(4, int(round(est_segments * provider.estimate_seconds_per_segment())))
    master_sec = 8 if provider.name != "mock" else 2
    upload_sec = 2

    if recent_sessions:
        avg_hist = sum(s.generation_seconds for s in recent_sessions) / len(recent_sessions)
        heuristic_total = script_sec + tts_sec + master_sec + upload_sec
        blended = int(round(0.6 * avg_hist + 0.4 * heuristic_total))
        tts_sec = max(2, blended - (script_sec + master_sec + upload_sec))

    total = script_sec + tts_sec + master_sec + upload_sec
    return total, {
        "script": script_sec,
        "voice_synthesis": tts_sec,
        "audio_mastering": master_sec,
        "upload_and_push": upload_sec,
    }


def _resolve_voice_id(db: Session, job: AudioJob, settings: Settings) -> str:
    if job.voice_profile_id:
        profile = db.get(VoiceProfile, job.voice_profile_id)
        if profile:
            return profile.provider_voice_id
    default_profile = db.scalar(
        select(VoiceProfile)
        .where(
            VoiceProfile.provider == settings.voice_provider,
            VoiceProfile.is_default.is_(True),
        )
        .order_by(VoiceProfile.created_at.desc())
    )
    if default_profile:
        return default_profile.provider_voice_id
    if settings.voice_provider == "fish_audio":
        return settings.fish_audio_default_reference_id
    if settings.voice_provider == "elevenlabs":
        return settings.elevenlabs_default_voice_id
    return "mock_voice"


def _build_mock_script(mode: SessionMode, core: VaultCore):
    if mode == "driving":
        raw = (
            f"TITULO: Enfoque Soberano al Volante\n"
            f"{core.owner_name}, endereza la espalda y sostén el volante con serenidad. "
            "[PAUSA: 1.5s] "
            "Hoy lideras con lógica fría, inglés fluido y postura firme. "
            "[PAUSA: 2s] "
            f"{core.daily_mantra}"
        )
    elif mode == "sleep":
        raw = (
            f"TITULO: Fortaleza Silenciosa Nocturna\n"
            "El día ha terminado y sueltas cualquier ruido mental. "
            "[PAUSA: 4s] "
            "Si aparece el bucle del pasado, dile con calma: ya no vives aquí. "
            "[PAUSA: 6s] "
            "Tu mente descansa en paz y seguridad hasta mañana."
        )
    else:
        raw = (
            f"TITULO: Amanecer del Arquitecto\n"
            f"Respira hondo, {core.owner_name}. [RESPIRACION: 5s] "
            "Visualiza tu Templo de Acero, tu estudio musical y tu familia en paz. "
            "[PAUSA: 4s] "
            f"{core.daily_mantra}"
        )
    return parse_script_segments(raw, mode)


async def execute_audio_job(job_id: str, settings: Settings) -> None:
    """Run the 4-stage pipeline asynchronously, persisting step progress and ETA updates."""
    db = SessionLocal()
    try:
        job = db.get(AudioJob, job_id)
        if job is None:
            return

        started = datetime.now(timezone.utc)
        job.started_at = started
        job.status = "scripting"
        job.current_step = "1/4 Redactando guion personalizado"
        job.progress_pct = 10
        db.commit()

        core = db.get(VaultCore, 1)
        if core is None:
            raise RuntimeError("La Bóveda Psicológica no ha sido inicializada.")

        checkin = db.get(DailyCheckin, job.checkin_id) if job.checkin_id else None
        anchors = select_anchors_for_session(
            db,
            mode=job.mode,
            focus_pillar=checkin.focus_pillar if checkin else None,
            limit=3,
        )

        mode: SessionMode = job.mode  # type: ignore[assignment]
        if settings.voice_provider == "mock" and not settings.gemini_api_key:
            generated = _build_mock_script(mode, core)
        else:
            generated = await asyncio.to_thread(
                generate_script_with_gemini,
                settings.gemini_api_key,
                settings.gemini_model,
                mode,
                job.duration_target_min,
                core,
                anchors,
                checkin,
            )

        speech_segments: list[ScriptSegment] = [s for s in generated.segments if s.kind == "speech"]
        job.status = "synthesizing"
        job.segments_total = len(speech_segments)
        job.segments_done = 0
        job.current_step = f"2/4 Clonando voz (0/{len(speech_segments)})"
        job.progress_pct = 25
        db.commit()

        provider = build_voice_provider(settings)
        voice_id = _resolve_voice_id(db, job, settings)

        audio_chunks: list[bytes] = []
        for idx, seg in enumerate(speech_segments, start=1):
            chunk = await provider.synthesize_segment(seg.text, voice_id=voice_id, mode=job.mode)
            audio_chunks.append(chunk)
            job.segments_done = idx
            job.current_step = f"2/4 Clonando voz ({idx}/{len(speech_segments)})"
            job.progress_pct = 25 + int(45 * (idx / max(len(speech_segments), 1)))
            db.commit()

        job.status = "mastering"
        job.current_step = "3/4 Mezcla binaural y masterización LUFS"
        job.progress_pct = 75
        db.commit()

        mastered = await asyncio.to_thread(
            master_session_audio,
            generated.segments,
            audio_chunks,
            mode,
            job.atmosphere,
        )

        job.status = "uploading"
        job.current_step = "4/4 Publicando audio y enviando alerta"
        job.progress_pct = 90
        db.commit()

        storage = StorageService(settings)
        storage_key = f"sessions/{job.id}.mp3"
        await storage.put_bytes(storage_key, mastered.mp3_bytes, content_type="audio/mpeg")

        finished = datetime.now(timezone.utc)
        elapsed = max(1, int((finished - started).total_seconds()))

        session = AudioSession(
            job_id=job.id,
            title=generated.title,
            mode=job.mode,
            atmosphere=job.atmosphere,
            script_text=generated.raw_text,
            storage_key=storage_key,
            duration_actual_sec=mastered.duration_seconds,
            lufs_measured=mastered.lufs_measured,
            generation_seconds=elapsed,
        )
        db.add(session)
        job.status = "completed"
        job.current_step = "Audio listo"
        job.progress_pct = 100
        job.finished_at = finished
        db.commit()
        db.refresh(session)

        send_session_ready_push(db, settings, session.id, session.title, session.mode)
    except Exception as exc:
        logger.exception("Error ejecutando job %s", job_id)
        job = db.get(AudioJob, job_id)
        if job is not None:
            job.status = "failed"
            job.current_step = "Error en generación"
            job.error_message = str(exc)[:500]
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()
