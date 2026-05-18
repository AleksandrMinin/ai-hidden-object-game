from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth, game_sessions, leaderboard, levels
from app.bootstrap import bootstrap_app
from app.config import settings
from app.storage import ensure_storage_dirs, storage_root


@asynccontextmanager
async def lifespan(app: FastAPI):
    bootstrap_app()
    yield


def create_app() -> FastAPI:
    ensure_storage_dirs()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin, "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.mount("/storage", StaticFiles(directory=storage_root), name="storage")
    app.include_router(auth.router)
    app.include_router(levels.router)
    app.include_router(game_sessions.router)
    app.include_router(leaderboard.router)
    return app


app = create_app()


@app.get("/health")
def health():
    return {"ok": True, "ml_pipeline": "sam2_qwen"}
