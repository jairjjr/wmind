"""Private object storage abstraction (local disk for dev, Supabase Storage for cloud)."""

from pathlib import Path
from urllib.parse import quote

import httpx

from app.config import Settings


class StorageError(RuntimeError):
    """Raised when uploading or downloading audio artifacts fails."""


class StorageService:
    """Stores private MP3 sessions and voice samples."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.local_root = Path(settings.local_storage_dir)

    async def put_bytes(self, key: str, data: bytes, content_type: str = "audio/mpeg") -> str:
        clean_key = key.lstrip("/")
        if self.settings.storage_backend == "local":
            target = self.local_root / clean_key
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            return clean_key

        if not self.settings.supabase_url or not self.settings.supabase_service_key:
            raise StorageError("SUPABASE_URL o SUPABASE_SERVICE_KEY no configurados.")

        url = (
            f"{self.settings.supabase_url.rstrip('/')}/storage/v1/object/"
            f"{self.settings.supabase_bucket}/{quote(clean_key)}"
        )
        headers = {
            "Authorization": f"Bearer {self.settings.supabase_service_key}",
            "apikey": self.settings.supabase_service_key,
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, headers=headers, content=data)
            if resp.status_code not in (200, 201):
                raise StorageError(f"Error subiendo a Supabase ({resp.status_code}): {resp.text[:250]}")
        return clean_key

    async def get_bytes(self, key: str) -> bytes:
        clean_key = key.lstrip("/")
        if self.settings.storage_backend == "local":
            target = self.local_root / clean_key
            if not target.exists():
                raise FileNotFoundError(f"Archivo no encontrado en storage local: {clean_key}")
            return target.read_bytes()

        if not self.settings.supabase_url or not self.settings.supabase_service_key:
            raise StorageError("SUPABASE_URL o SUPABASE_SERVICE_KEY no configurados.")

        url = (
            f"{self.settings.supabase_url.rstrip('/')}/storage/v1/object/authenticated/"
            f"{self.settings.supabase_bucket}/{quote(clean_key)}"
        )
        headers = {
            "Authorization": f"Bearer {self.settings.supabase_service_key}",
            "apikey": self.settings.supabase_service_key,
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise StorageError(f"Error leyendo de Supabase ({resp.status_code}): {resp.text[:250]}")
            return resp.content
