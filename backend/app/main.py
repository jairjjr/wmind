"""FastAPI entry point for WMind (WolfMind)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import SessionLocal, init_db
from app.routes import auth, push, sessions, vault, voices
from app.services.vault_loader import load_perfil_base


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    init_db()
    with SessionLocal() as db:
        load_perfil_base(db, settings.perfil_base_path)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title="WMind (WolfMind) API",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(auth.router)
    application.include_router(vault.router)
    application.include_router(voices.router)
    application.include_router(sessions.router)
    application.include_router(push.router)

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "provider": settings.voice_provider}

    return application


app = create_app()
