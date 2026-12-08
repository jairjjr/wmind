"""Session estimation, async generation, SSE timer stream, library, and signed download."""

import asyncio
import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import SessionLocal, get_db
from app.models import AudioJob, AudioSession, DailyCheckin
from app.schemas import (
    CreateSessionJobRequest,
    EstimateOut,
    EstimateRequest,
    JobStatusOut,
    SessionOut,
)
from app.security import require_owner, sign_download_token, verify_download_token
from app.services.job_runner import estimate_generation_seconds, execute_audio_job
from app.services.storage_service import StorageService
from app.services.voice_provider import build_voice_provider

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _job_to_out(job: AudioJob, db: Session) -> JobStatusOut:
    session = db.scalar(select(AudioSession).where(AudioSession.job_id == job.id))
    return JobStatusOut(
        id=job.id,
        mode=job.mode,
        duration_target_min=job.duration_target_min,
        atmosphere=job.atmosphere,
        provider_used=job.provider_used,
        status=job.status,
        current_step=job.current_step,
        progress_pct=job.progress_pct,
        estimated_seconds=job.estimated_seconds,
        segments_done=job.segments_done,
        segments_total=job.segments_total,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        session_id=session.id if session else None,
    )


def _session_to_out(s: AudioSession, settings: Settings) -> SessionOut:
    token, _ = sign_download_token(s.id, settings)
    return SessionOut(
        id=s.id,
        job_id=s.job_id,
        title=s.title,
        mode=s.mode,
        atmosphere=s.atmosphere,
        script_text=s.script_text,
        duration_actual_sec=s.duration_actual_sec,
        lufs_measured=s.lufs_measured,
        generation_seconds=s.generation_seconds,
        download_url=f"/api/sessions/{s.id}/download?token={token}",
        created_at=s.created_at,
    )


@router.post("/estimate", response_model=EstimateOut)
def estimate_session(
    body: EstimateRequest,
    _: str = Depends(require_owner),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EstimateOut:
    provider = build_voice_provider(settings)
    total, breakdown = estimate_generation_seconds(
        db=db,
        provider=provider,
        mode=body.mode,
        duration_min=body.duration_target_min,
    )
    return EstimateOut(estimated_seconds=total, provider=provider.name, breakdown=breakdown)


@router.post("/generate", response_model=JobStatusOut, status_code=202)
async def create_generation_job(
    body: CreateSessionJobRequest,
    background_tasks: BackgroundTasks,
    _: str = Depends(require_owner),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> JobStatusOut:
    provider = build_voice_provider(settings)
    est_sec, _ = estimate_generation_seconds(
        db=db,
        provider=provider,
        mode=body.mode,
        duration_min=body.duration_target_min,
    )

    checkin = DailyCheckin(
        mode=body.mode,
        focus_pillar=body.focus_pillar,
        emotional_state=body.emotional_state,
        qa_pairs=[item.model_dump() for item in body.qa_pairs],
    )
    db.add(checkin)
    db.flush()

    job = AudioJob(
        mode=body.mode,
        duration_target_min=body.duration_target_min,
        atmosphere=body.atmosphere,
        voice_profile_id=body.voice_profile_id,
        checkin_id=checkin.id,
        provider_used=provider.name,
        status="queued",
        current_step="En cola para iniciar",
        progress_pct=2,
        estimated_seconds=est_sec,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    background_tasks.add_task(execute_audio_job, job.id, settings)
    return _job_to_out(job, db)


@router.get("/jobs/{job_id}", response_model=JobStatusOut)
def get_job_status(
    job_id: str,
    _: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> JobStatusOut:
    job = db.get(AudioJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Trabajo no encontrado.")
    return _job_to_out(job, db)


@router.get("/jobs/{job_id}/events")
async def stream_job_events(
    job_id: str,
    _: str = Depends(require_owner),
):
    """Server-Sent Events endpoint driving the live creation timer in the PWA."""

    async def event_generator():
        while True:
            with SessionLocal() as db:
                job = db.get(AudioJob, job_id)
                if job is None:
                    yield f"data: {json.dumps({'error': 'not_found'})}\n\n"
                    break
                payload = _job_to_out(job, db).model_dump(mode="json")
                yield f"data: {json.dumps(payload)}\n\n"
                if job.status in ("completed", "failed"):
                    break
            await asyncio.sleep(1.0)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("", response_model=list[SessionOut])
def list_sessions(
    _: str = Depends(require_owner),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[SessionOut]:
    rows = list(db.scalars(select(AudioSession).order_by(AudioSession.created_at.desc()).limit(50)))
    return [_session_to_out(s, settings) for s in rows]


@router.get("/{session_id}/download")
async def download_session_audio(
    session_id: str,
    token: str = Query(...),
    download: bool = Query(default=False),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Stream or force-download MP3 using expiring HMAC-signed token."""
    if not verify_download_token(session_id, token, settings):
        raise HTTPException(status_code=403, detail="Link de descarga expirado o inválido.")

    session = db.get(AudioSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")

    storage = StorageService(settings)
    mp3_bytes = await storage.get_bytes(session.storage_key)

    disposition = "attachment" if download else "inline"
    safe_name = f"wmind_{session.mode}_{session.id[:8]}.mp3"
    return Response(
        content=mp3_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": f'{disposition}; filename="{safe_name}"',
            "Cache-Control": "private, max-age=3600",
        },
    )
