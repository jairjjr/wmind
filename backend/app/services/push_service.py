"""Web Push (VAPID) notification dispatcher for PWA background alerts."""

import json
import logging

from pywebpush import WebPushException, webpush
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import PushSubscription

logger = logging.getLogger(__name__)


def send_session_ready_push(
    db: Session,
    settings: Settings,
    session_id: str,
    title: str,
    mode: str,
) -> int:
    """Send Web Push notification to all subscribed PWA devices; returns deliveries count."""
    if not settings.vapid_private_key or not settings.vapid_public_key:
        return 0

    subs = list(db.scalars(select(PushSubscription)))
    if not subs:
        return 0

    payload = json.dumps(
        {
            "title": "WMind: Audio listo",
            "body": f"{title} ({mode}) ya está disponible para escuchar y descargar.",
            "url": f"/?session={session_id}",
            "session_id": session_id,
        }
    )

    sent = 0
    for sub in subs:
        sub_info = {
            "endpoint": sub.endpoint,
            "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
        }
        try:
            webpush(
                subscription_info=sub_info,
                data=payload,
                vapid_private_key=settings.vapid_private_key,
                vapid_claims={"sub": settings.vapid_subject},
            )
            sent += 1
        except WebPushException as exc:
            status_code = getattr(exc.response, "status_code", None)
            if status_code in (404, 410):
                db.delete(sub)
            else:
                logger.warning("Fallo enviando Web Push a %s: %s", sub.device_label, exc)
    db.commit()
    return sent
