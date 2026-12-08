"""Voice profile and cloning upload routes with strict MIME/size validation."""

import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import VoiceProfile
from app.schemas import VoiceProfileLinkRequest, VoiceProfileOut
from app.security import require_owner
from app.services.storage_service import StorageService
from app.services.voice_provider import build_voice_provider

router = APIRouter(prefix="/api/voices", tags=["voices"], dependencies=[Depends(require_owner)])

ALLOWED_AUDIO_MIME = {"audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp3", "audio/mp4", "audio/m4a"}
MAX_SAMPLE_BYTES = 15 * 1024 * 1024  # 15 MB


@router.get("", response_model=list[VoiceProfileOut])
def list_voices(db: Session = Depends(get_db)) -> list[VoiceProfileOut]:
    rows = list(db.scalars(select(VoiceProfile).order_by(VoiceProfile.created_at.desc())))
    return [
        VoiceProfileOut(
            id=r.id,
            name=r.name,
            provider=r.provider,
            provider_voice_id=r.provider_voice_id,
            recommended_mode=r.recommended_mode,
            is_default=r.is_default,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/link", response_model=VoiceProfileOut, status_code=201)
def link_existing_voice(
    body: VoiceProfileLinkRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> VoiceProfileOut:
    """Register an existing Fish Audio reference_id or ElevenLabs voice_id."""
    if body.is_default:
        db.execute(
            update(VoiceProfile)
            .where(VoiceProfile.provider == settings.voice_provider)
            .values(is_default=False)
        )
    profile = VoiceProfile(
        name=body.name,
        provider=settings.voice_provider,
        provider_voice_id=body.provider_voice_id,
        recommended_mode=body.recommended_mode,
        is_default=body.is_default,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return VoiceProfileOut(
        id=profile.id,
        name=profile.name,
        provider=profile.provider,
        provider_voice_id=profile.provider_voice_id,
        recommended_mode=profile.recommended_mode,
        is_default=profile.is_default,
        created_at=profile.created_at,
    )


@router.post("/upload", response_model=VoiceProfileOut, status_code=201)
async def upload_and_clone_voice(
    name: str = Form(...),
    recommended_mode: str = Form("all"),
    is_default: bool = Form(True),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> VoiceProfileOut:
    """Validate audio sample MIME/size, save privately, and register clone on VoiceProvider."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_AUDIO_MIME:
        raise HTTPException(
            status_code=400,
            detail=f"Formato no permitido ({content_type}). Usa WAV o MP3.",
        )

    raw_bytes = await file.read()
    if not raw_bytes or len(raw_bytes) > MAX_SAMPLE_BYTES:
        raise HTTPException(
            status_code=400,
            detail="El archivo de voz debe pesar entre 1 byte y 15 MB.",
        )

    provider = build_voice_provider(settings)
    remote_id = await provider.create_voice_clone(
        title=name,
        sample_bytes=raw_bytes,
        filename=file.filename or "sample.wav",
        content_type=content_type,
    )

    storage = StorageService(settings)
    sample_key = f"voice_samples/{uuid.uuid4().hex}_{file.filename or 'sample.wav'}"
    await storage.put_bytes(sample_key, raw_bytes, content_type=content_type)

    if is_default:
        db.execute(
            update(VoiceProfile)
            .where(VoiceProfile.provider == provider.name)
            .values(is_default=False)
        )

    profile = VoiceProfile(
        name=name,
        provider=provider.name,
        provider_voice_id=remote_id,
        recommended_mode=recommended_mode,
        sample_storage_key=sample_key,
        is_default=is_default,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return VoiceProfileOut(
        id=profile.id,
        name=profile.name,
        provider=profile.provider,
        provider_voice_id=profile.provider_voice_id,
        recommended_mode=profile.recommended_mode,
        is_default=profile.is_default,
        created_at=profile.created_at,
    )
