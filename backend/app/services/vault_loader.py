"""Idempotent psychological vault loader and anchor rotation selector."""

from datetime import datetime, timezone
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DailyCheckin, VaultAnchor, VaultCore


def load_perfil_base(db: Session, perfil_path: str | Path) -> VaultCore:
    """Load vault/perfil_base.json idempotently into VaultCore and VaultAnchor."""
    path = Path(perfil_path)
    if not path.exists():
        raise FileNotFoundError(f"No se encontró perfil_base.json en {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    owner = data.get("owner", {})
    core_data = data.get("core_identity", {})
    rotating = data.get("rotating_questions", {})

    core = db.get(VaultCore, 1)
    if core is None:
        core = VaultCore(
            id=1,
            owner_name=owner.get("name", "Jair Jaimez"),
            archetype_summary=core_data.get("archetype_summary", ""),
            golden_rules=core_data.get("golden_rules", []),
            antipatterns=core_data.get("antipatterns_to_dissolve", []),
            mentors=core_data.get("mentors_and_roots", []),
            daily_mantra=core_data.get("daily_mantra", ""),
            sacred_postulate=core_data.get("sacred_postulate", ""),
            rotating_questions=rotating,
        )
        db.add(core)
    else:
        core.owner_name = owner.get("name", core.owner_name)
        core.archetype_summary = core_data.get("archetype_summary", core.archetype_summary)
        core.golden_rules = core_data.get("golden_rules", core.golden_rules)
        core.antipatterns = core_data.get("antipatterns_to_dissolve", core.antipatterns)
        core.mentors = core_data.get("mentors_and_roots", core.mentors)
        core.daily_mantra = core_data.get("daily_mantra", core.daily_mantra)
        core.sacred_postulate = core_data.get("sacred_postulate", core.sacred_postulate)
        core.rotating_questions = rotating

    for item in data.get("anchors", []):
        existing = db.scalar(select(VaultAnchor).where(VaultAnchor.slug == item["slug"]))
        if existing is None:
            db.add(
                VaultAnchor(
                    slug=item["slug"],
                    pillar=item["pillar"],
                    title=item["title"],
                    sensory_scene=item["sensory_scene"],
                    affirmations=item.get("affirmations", []),
                    safe_for_modes=item.get("safe_for_modes", ["morning", "driving", "sleep"]),
                )
            )
    db.commit()
    db.refresh(core)
    return core


def select_anchors_for_session(
    db: Session,
    mode: str,
    focus_pillar: str | None = None,
    limit: int = 3,
) -> list[VaultAnchor]:
    """Select active anchors compatible with mode, prioritizing least recently used."""
    all_active = list(
        db.scalars(
            select(VaultAnchor)
            .where(VaultAnchor.is_active.is_(True))
            .order_by(VaultAnchor.use_count.asc())
        )
    )
    compatible = [a for a in all_active if mode in (a.safe_for_modes or [])]
    if focus_pillar:
        preferred = [a for a in compatible if a.pillar == focus_pillar]
        others = [a for a in compatible if a.pillar != focus_pillar]
        selected = (preferred + others)[:limit]
    else:
        selected = compatible[:limit]

    now = datetime.now(timezone.utc)
    for anchor in selected:
        anchor.use_count += 1
        anchor.last_used_at = now
    db.commit()
    return selected


def get_recent_checkins(db: Session, limit: int = 3) -> list[DailyCheckin]:
    """Fetch the most recent daily psychological calibrations."""
    return list(
        db.scalars(select(DailyCheckin).order_by(DailyCheckin.created_at.desc()).limit(limit))
    )
