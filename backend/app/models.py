"""ORM models for the psychological vault, voice profiles, jobs, sessions, and Web Push."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class VaultCore(Base):
    """Singleton-style immutable identity & golden rules layer."""

    __tablename__ = "vault_core"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    owner_name: Mapped[str] = mapped_column(String(120), nullable=False)
    archetype_summary: Mapped[str] = mapped_column(Text, nullable=False)
    golden_rules: Mapped[list[str]] = mapped_column(JSON, default=list)
    antipatterns: Mapped[list[str]] = mapped_column(JSON, default=list)
    mentors: Mapped[list[str]] = mapped_column(JSON, default=list)
    daily_mantra: Mapped[str] = mapped_column(Text, nullable=False)
    sacred_postulate: Mapped[str] = mapped_column(Text, nullable=False)
    rotating_questions: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class VaultAnchor(Base):
    """Sensory scenes & goals rotated across sessions to avoid repetition."""

    __tablename__ = "vault_anchors"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    pillar: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    sensory_scene: Mapped[str] = mapped_column(Text, nullable=False)
    affirmations: Mapped[list[str]] = mapped_column(JSON, default=list)
    safe_for_modes: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    use_count: Mapped[int] = mapped_column(Integer, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DailyCheckin(Base):
    """Dynamic daily psychological calibration logs."""

    __tablename__ = "daily_checkins"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    focus_pillar: Mapped[str | None] = mapped_column(String(40), nullable=True)
    emotional_state: Mapped[str] = mapped_column(String(120), default="")
    qa_pairs: Mapped[list[dict]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VoiceProfile(Base):
    """Cloned voice reference metadata across VoiceProvider adapters."""

    __tablename__ = "voice_profiles"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    provider_voice_id: Mapped[str] = mapped_column(String(160), nullable=False)
    recommended_mode: Mapped[str] = mapped_column(String(20), default="all")
    sample_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AudioJob(Base):
    """Persistent async job queue & real-time progress tracker for ETA/Timer."""

    __tablename__ = "audio_jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    duration_target_min: Mapped[int] = mapped_column(Integer, default=12)
    atmosphere: Mapped[str] = mapped_column(String(40), default="binaural_pure")
    voice_profile_id: Mapped[str | None] = mapped_column(ForeignKey("voice_profiles.id"), nullable=True)
    checkin_id: Mapped[str | None] = mapped_column(ForeignKey("daily_checkins.id"), nullable=True)
    provider_used: Mapped[str] = mapped_column(String(30), default="fish_audio")

    status: Mapped[str] = mapped_column(String(24), default="queued", index=True)
    current_step: Mapped[str] = mapped_column(String(80), default="En cola")
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    estimated_seconds: Mapped[int] = mapped_column(Integer, default=55)
    segments_done: Mapped[int] = mapped_column(Integer, default=0)
    segments_total: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AudioSession(Base):
    """Completed audio sessions ready for offline playback and phone download."""

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    job_id: Mapped[str] = mapped_column(ForeignKey("audio_jobs.id"), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    atmosphere: Mapped[str] = mapped_column(String(40), nullable=False)
    script_text: Mapped[str] = mapped_column(Text, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    duration_actual_sec: Mapped[int] = mapped_column(Integer, default=0)
    lufs_measured: Mapped[float | None] = mapped_column(Float, nullable=True)
    generation_seconds: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PushSubscription(Base):
    """Web Push (VAPID) subscriptions registered by the user's PWA devices."""

    __tablename__ = "push_subscriptions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    endpoint: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    p256dh: Mapped[str] = mapped_column(Text, nullable=False)
    auth: Mapped[str] = mapped_column(Text, nullable=False)
    device_label: Mapped[str] = mapped_column(String(80), default="Móvil PWA")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
