"""Web Push subscription management routes."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import PushSubscription
from app.schemas import PushSubscriptionIn
from app.security import require_owner

router = APIRouter(prefix="/api/push", tags=["push"])


@router.get("/vapid-public-key")
def get_vapid_public_key(
    _: str = Depends(require_owner),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    return {"public_key": settings.vapid_public_key}


@router.post("/subscribe", status_code=201)
def subscribe_push(
    body: PushSubscriptionIn,
    _: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    existing = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    if existing:
        existing.p256dh = body.p256dh
        existing.auth = body.auth
        existing.device_label = body.device_label
    else:
        db.add(
            PushSubscription(
                endpoint=body.endpoint,
                p256dh=body.p256dh,
                auth=body.auth,
                device_label=body.device_label,
            )
        )
    db.commit()
    return {"status": "subscribed"}
