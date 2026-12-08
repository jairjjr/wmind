"""Psychological Vault management routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import VaultAnchor, VaultCore
from app.schemas import AnchorCreate, AnchorOut, VaultSummaryOut
from app.security import require_owner

router = APIRouter(prefix="/api/vault", tags=["vault"], dependencies=[Depends(require_owner)])


def _to_anchor_out(a: VaultAnchor) -> AnchorOut:
    return AnchorOut(
        id=a.id,
        slug=a.slug,
        pillar=a.pillar,
        title=a.title,
        sensory_scene=a.sensory_scene,
        affirmations=a.affirmations or [],
        safe_for_modes=a.safe_for_modes or [],
        is_active=a.is_active,
        use_count=a.use_count,
    )


@router.get("", response_model=VaultSummaryOut)
def get_vault(db: Session = Depends(get_db)) -> VaultSummaryOut:
    core = db.get(VaultCore, 1)
    if core is None:
        raise HTTPException(status_code=404, detail="Bóveda no inicializada.")
    anchors = list(db.scalars(select(VaultAnchor).order_by(VaultAnchor.pillar.asc())))
    return VaultSummaryOut(
        owner_name=core.owner_name,
        archetype_summary=core.archetype_summary,
        daily_mantra=core.daily_mantra,
        sacred_postulate=core.sacred_postulate,
        golden_rules=core.golden_rules or [],
        anchors=[_to_anchor_out(a) for a in anchors],
        rotating_questions=core.rotating_questions or {},
    )


@router.post("/anchors", response_model=AnchorOut, status_code=201)
def create_anchor(body: AnchorCreate, db: Session = Depends(get_db)) -> AnchorOut:
    existing = db.scalar(select(VaultAnchor).where(VaultAnchor.slug == body.slug))
    if existing:
        raise HTTPException(status_code=409, detail="Ya existe un ancla con ese slug.")
    anchor = VaultAnchor(
        slug=body.slug,
        pillar=body.pillar,
        title=body.title,
        sensory_scene=body.sensory_scene,
        affirmations=body.affirmations,
        safe_for_modes=list(body.safe_for_modes),
    )
    db.add(anchor)
    db.commit()
    db.refresh(anchor)
    return _to_anchor_out(anchor)


@router.patch("/anchors/{anchor_id}/toggle", response_model=AnchorOut)
def toggle_anchor(anchor_id: str, db: Session = Depends(get_db)) -> AnchorOut:
    anchor = db.get(VaultAnchor, anchor_id)
    if anchor is None:
        raise HTTPException(status_code=404, detail="Ancla no encontrada.")
    anchor.is_active = not anchor.is_active
    db.commit()
    db.refresh(anchor)
    return _to_anchor_out(anchor)
