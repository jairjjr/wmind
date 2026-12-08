"""Tests for psychological vault idempotency, anchor rotation, and ETA estimation."""

from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.config import DEFAULT_PERFIL_PATH
from app.db import Base
from app.models import VaultAnchor
from app.services.job_runner import estimate_generation_seconds
from app.services.vault_loader import load_perfil_base, select_anchors_for_session
from app.services.voice_provider import MockVoiceProvider


def _make_memory_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)()


def test_load_perfil_base_is_idempotent():
    db = _make_memory_db()
    core1 = load_perfil_base(db, Path(DEFAULT_PERFIL_PATH))
    count1 = len(list(db.scalars(select(VaultAnchor))))
    core2 = load_perfil_base(db, Path(DEFAULT_PERFIL_PATH))
    count2 = len(list(db.scalars(select(VaultAnchor))))

    assert core1.id == core2.id == 1
    assert count1 == count2 == 8


def test_anchor_selection_respects_mode_and_rotates():
    db = _make_memory_db()
    load_perfil_base(db, Path(DEFAULT_PERFIL_PATH))

    driving_anchors = select_anchors_for_session(db, mode="driving", limit=5)
    assert all("driving" in (a.safe_for_modes or []) for a in driving_anchors)
    assert all(a.slug != "calma_anti_bucle_sueno" for a in driving_anchors)
    assert all(a.use_count == 1 for a in driving_anchors)


def test_estimate_generation_seconds_returns_breakdown():
    db = _make_memory_db()
    provider = MockVoiceProvider()
    total, breakdown = estimate_generation_seconds(db, provider, mode="morning", duration_min=12)
    assert total == sum(breakdown.values())
    assert total > 0
