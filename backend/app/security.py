"""Authentication (owner JWT) and signed download token helpers."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt

from app.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)


def verify_owner_password(password: str, settings: Settings) -> bool:
    """Constant-time password check against configured owner password."""
    return hmac.compare_digest(password.encode("utf-8"), settings.owner_access_password.encode("utf-8"))


def create_access_token(settings: Settings) -> str:
    """Issue a signed JWT for the owner PWA session."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "owner",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.jwt_exp_hours)).timestamp()),
    }
    return jwt.encode(payload, settings.app_secret_key, algorithm=settings.jwt_algorithm)


def require_owner(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    token: str | None = Query(default=None, description="Optional JWT for SSE EventSource"),
    settings: Settings = Depends(get_settings),
) -> str:
    """Validate owner JWT from Authorization header or SSE query param."""
    raw_token = credentials.credentials if credentials else token
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Autenticación requerida.")
    try:
        payload = jwt.decode(raw_token, settings.app_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión expirada o inválida.") from exc
    if payload.get("sub") != "owner":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acceso denegado.")
    return "owner"


def sign_download_token(session_id: str, settings: Settings) -> tuple[str, int]:
    """Generate an HMAC-signed expiring token for private MP3 downloads."""
    expires_at = int((datetime.now(timezone.utc) + timedelta(seconds=settings.signed_url_ttl_seconds)).timestamp())
    msg = f"{session_id}:{expires_at}".encode("utf-8")
    sig = hmac.new(settings.app_secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{expires_at}.{sig}", expires_at


def verify_download_token(session_id: str, token: str, settings: Settings) -> bool:
    """Verify expiration and HMAC signature of a session download token."""
    try:
        exp_str, provided_sig = token.split(".", 1)
        expires_at = int(exp_str)
    except ValueError:
        return False

    if datetime.now(timezone.utc).timestamp() > expires_at:
        return False

    expected_msg = f"{session_id}:{expires_at}".encode("utf-8")
    expected_sig = hmac.new(settings.app_secret_key.encode("utf-8"), expected_msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_sig, provided_sig)
