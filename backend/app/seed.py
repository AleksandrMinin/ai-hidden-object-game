from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models import Level, LevelObject, User


APP_ROOT = Path(__file__).resolve().parent
BACKEND_ROOT = APP_ROOT.parent
SEED_ROOT = APP_ROOT / "seed_assets"
SEED_UPLOADS = SEED_ROOT / "uploads"
SEED_FILE = SEED_ROOT / "levels.json"
STORAGE_ROOT = BACKEND_ROOT / settings.storage_dir
UPLOADS_ROOT = STORAGE_ROOT / "uploads"


def parse_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.utcnow()
    return datetime.fromisoformat(value)


def serialize_datetime(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def export_seed(db: Session) -> None:
    SEED_UPLOADS.mkdir(parents=True, exist_ok=True)
    for old_image in SEED_UPLOADS.iterdir():
        if old_image.is_file():
            old_image.unlink()

    levels = db.scalars(
        select(Level)
        .where(Level.status == "ready")
        .options(selectinload(Level.objects))
        .order_by(Level.created_at.asc())
    ).all()
    user_ids = {level.user_id for level in levels}
    users = db.scalars(select(User).where(User.id.in_(user_ids))).all() if user_ids else []

    payload = {
        "version": 1,
        "users": [
            {
                "id": user.id,
                "username": user.username,
                "created_at": serialize_datetime(user.created_at),
            }
            for user in users
        ],
        "levels": [],
    }

    for index, level in enumerate(levels, start=1):
        source_name = Path(level.image_url).name
        suffix = Path(source_name).suffix or ".jpg"
        image_name = f"level_{index}{suffix.lower()}"
        image_source = UPLOADS_ROOT / image_name
        if not image_source.exists():
            image_source = UPLOADS_ROOT / source_name
        if image_source.exists():
            shutil.copy2(image_source, SEED_UPLOADS / image_name)
        payload["levels"].append(
            {
                "id": level.id,
                "user_id": level.user_id,
                "title": level.title,
                "image_file": image_name,
                "image_width": level.image_width,
                "image_height": level.image_height,
                "created_at": serialize_datetime(level.created_at),
                "objects": [
                    {
                        "id": obj.id,
                        "label": obj.label,
                        "color_name": obj.color_name,
                        "display_name": obj.display_name,
                        "confidence": obj.confidence,
                        "bbox": obj.bbox,
                        "mask_url": obj.mask_url,
                        "mask_polygon": obj.mask_polygon,
                        "area_ratio": obj.area_ratio,
                        "is_active": obj.is_active,
                        "created_at": serialize_datetime(obj.created_at),
                    }
                    for obj in sorted(level.objects, key=lambda item: item.created_at)
                ],
            }
        )

    SEED_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def import_seed_if_empty(db: Session) -> None:
    if not SEED_FILE.exists() or db.scalar(select(Level.id).limit(1)):
        return

    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    UPLOADS_ROOT.mkdir(parents=True, exist_ok=True)
    for user_data in data.get("users", []):
        existing = db.get(User, user_data["id"]) or db.scalar(
            select(User).where(User.username == user_data["username"])
        )
        if not existing:
            db.add(
                User(
                    id=user_data["id"],
                    username=user_data["username"],
                    created_at=parse_datetime(user_data.get("created_at")),
                )
            )

    for level_data in data.get("levels", []):
        image_file = level_data["image_file"]
        source = SEED_UPLOADS / image_file
        target = UPLOADS_ROOT / image_file
        if source.exists() and not target.exists():
            shutil.copy2(source, target)

        level = Level(
            id=level_data["id"],
            user_id=level_data["user_id"],
            title=level_data["title"],
            image_url=f"/storage/uploads/{image_file}",
            image_path=str(target),
            image_width=level_data["image_width"],
            image_height=level_data["image_height"],
            status="ready",
            processing_stage="ready",
            processing_progress=100,
            processing_message="Loaded from seed",
            processing_done=len(level_data.get("objects", [])),
            processing_total=len(level_data.get("objects", [])),
            requested_segments=settings.sam2_top_segments_for_qwen,
            process_all_segments=False,
            processing_stop_requested=False,
            processing_keep_partial=True,
            created_at=parse_datetime(level_data.get("created_at")),
        )
        db.add(level)
        for obj_data in level_data.get("objects", []):
            db.add(
                LevelObject(
                    id=obj_data["id"],
                    level_id=level.id,
                    label=obj_data["label"],
                    color_name=obj_data.get("color_name"),
                    display_name=obj_data["display_name"],
                    confidence=obj_data["confidence"],
                    bbox=obj_data["bbox"],
                    mask_url=obj_data.get("mask_url"),
                    mask_polygon=obj_data["mask_polygon"],
                    area_ratio=obj_data["area_ratio"],
                    is_active=obj_data["is_active"],
                    created_at=parse_datetime(obj_data.get("created_at")),
                )
            )
    db.commit()


def main() -> None:
    from app.database import Base, SessionLocal, engine, ensure_sqlite_schema

    Base.metadata.create_all(bind=engine)
    ensure_sqlite_schema()
    db = SessionLocal()
    try:
        export_seed(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
