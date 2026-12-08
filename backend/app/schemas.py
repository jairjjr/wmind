"""Pydantic request and response contracts for WMind API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


SessionMode = Literal["morning", "driving", "sleep"]
AtmosphereType = Literal["binaural_pure", "brown_rain", "warm_drone"]


class LoginRequest(BaseModel):
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AnchorOut(BaseModel):
    id: str
    slug: str
    pillar: str
    title: str
    sensory_scene: str
    affirmations: list[str]
    safe_for_modes: list[str]
    is_active: bool
    use_count: int


class AnchorCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=80)
    pillar: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=2, max_length=160)
    sensory_scene: str = Field(min_length=10)
    affirmations: list[str] = Field(default_factory=list)
    safe_for_modes: list[SessionMode] = Field(default_factory=lambda: ["morning", "driving", "sleep"])


class VaultSummaryOut(BaseModel):
    owner_name: str
    archetype_summary: str
    daily_mantra: str
    sacred_postulate: str
    golden_rules: list[str]
    anchors: list[AnchorOut]
    rotating_questions: dict[str, list[str]]


class CheckinQuestionAnswer(BaseModel):
    question: str
    answer: str


class EstimateRequest(BaseModel):
    mode: SessionMode
    duration_target_min: int = Field(default=12, ge=5, le=25)


class EstimateOut(BaseModel):
    estimated_seconds: int
    provider: str
    breakdown: dict[str, int]


class CreateSessionJobRequest(BaseModel):
    mode: SessionMode
    duration_target_min: int = Field(default=12, ge=5, le=25)
    atmosphere: AtmosphereType = "binaural_pure"
    focus_pillar: str | None = None
    emotional_state: str = ""
    qa_pairs: list[CheckinQuestionAnswer] = Field(default_factory=list)
    voice_profile_id: str | None = None


class JobStatusOut(BaseModel):
    id: str
    mode: str
    duration_target_min: int
    atmosphere: str
    provider_used: str
    status: str
    current_step: str
    progress_pct: int
    estimated_seconds: int
    segments_done: int
    segments_total: int
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    session_id: str | None = None


class SessionOut(BaseModel):
    id: str
    job_id: str
    title: str
    mode: str
    atmosphere: str
    script_text: str
    duration_actual_sec: int
    lufs_measured: float | None
    generation_seconds: int
    download_url: str
    created_at: datetime


class VoiceProfileOut(BaseModel):
    id: str
    name: str
    provider: str
    provider_voice_id: str
    recommended_mode: str
    is_default: bool
    created_at: datetime


class VoiceProfileLinkRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    provider_voice_id: str = Field(min_length=2, max_length=160)
    recommended_mode: Literal["morning", "driving", "sleep", "all"] = "all"
    is_default: bool = True


class PushSubscriptionIn(BaseModel):
    endpoint: str
    p256dh: str
    auth: str
    device_label: str = "Móvil PWA"
