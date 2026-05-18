from __future__ import annotations

from sqlalchemy import select

from app.database import Base, SessionLocal, engine, ensure_sqlite_schema
from app.models import Level
from app.seed import import_seed_if_empty
from app.storage import ensure_storage_dirs


def recover_interrupted_processing() -> None:
    with SessionLocal() as db:
        levels = db.scalars(select(Level).where(Level.status == "processing")).all()
        for level in levels:
            level.status = "failed"
            level.processing_stage = "interrupted"
            level.processing_progress = 100
            level.processing_message = "Processing was interrupted. Reprocess this level to try again."
            level.processing_stop_requested = False
        if levels:
            db.commit()


def bootstrap_app() -> None:
    ensure_storage_dirs()
    Base.metadata.create_all(bind=engine)
    ensure_sqlite_schema()
    with SessionLocal() as seed_db:
        import_seed_if_empty(seed_db)
    recover_interrupted_processing()
