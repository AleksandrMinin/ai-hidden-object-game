from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.ml.pipeline import process_level
from app.models import Level, LevelObject


logger = logging.getLogger(__name__)


def normalize_requested_segments(value: Optional[int]) -> int:
    return min(250, max(1, int(value or settings.sam2_top_segments_for_qwen)))


def update_processing_progress(
    db: Session,
    level: Level,
    stage: str,
    progress: int,
    message: str,
    done: int,
    total: int,
) -> None:
    level.processing_stage = stage
    level.processing_progress = min(100, max(0, progress))
    level.processing_message = message
    level.processing_done = max(0, done)
    level.processing_total = max(0, total)
    db.commit()


def is_processing_stopped(db: Session, level_id: str) -> bool:
    db.expire_all()
    level = db.get(Level, level_id)
    return bool(level and level.processing_stop_requested)


def reset_processing_state(level: Level) -> None:
    level.status = "processing"
    level.processing_stage = "starting"
    level.processing_progress = 1
    level.processing_message = "Preparing image"
    level.processing_done = 0
    level.processing_total = 0
    level.processing_stop_requested = False
    level.processing_keep_partial = True


def add_detected_objects(db: Session, level: Level, detected) -> None:
    for item in detected:
        db.add(
            LevelObject(
                level_id=level.id,
                label=item.label,
                color_name=item.color_name,
                display_name=item.display_name,
                confidence=item.confidence,
                bbox=item.bbox,
                mask_url=item.mask_url,
                mask_polygon=item.mask_polygon,
                area_ratio=item.area_ratio,
                is_active=True,
            )
        )


def run_processing(db: Session, level: Level) -> None:
    reset_processing_state(level)
    for old in list(level.objects):
        db.delete(old)
    db.flush()
    db.commit()

    try:
        segment_limit = None if level.process_all_segments else normalize_requested_segments(level.requested_segments)
        max_objects = 10_000 if level.process_all_segments else max(settings.max_objects_per_level, segment_limit)
        detected = process_level(
            level.image_path,
            max_objects=max_objects,
            progress_callback=lambda stage, progress, message, done, total: update_processing_progress(
                db, level, stage, progress, message, done, total
            ),
            segment_limit=segment_limit,
            stop_callback=lambda: is_processing_stopped(db, level.id),
        )
        was_stopped = is_processing_stopped(db, level.id)
        if was_stopped and not level.processing_keep_partial:
            detected = []

        add_detected_objects(db, level, detected)
        level.status = "ready" if detected else ("stopped" if was_stopped else "failed")
        level.processing_stage = "stopped" if was_stopped else "ready"
        level.processing_progress = 100
        level.processing_message = (
            f"Stopped with {len(detected)} saved objects" if was_stopped else f"Ready with {len(detected)} objects"
        )
        level.processing_done = len(detected)
        level.processing_total = len(detected)
        level.processing_stop_requested = False
        level.processing_keep_partial = True
    except Exception as exc:
        level.status = "failed"
        level.processing_stage = "failed"
        level.processing_progress = 100
        level.processing_message = str(exc)[:500] or "Processing failed"
        raise
    finally:
        db.commit()


def process_level_job(level_id: str) -> None:
    db = SessionLocal()
    try:
        level = db.get(Level, level_id)
        if not level:
            return
        run_processing(db, level)
    except Exception as exc:
        logger.exception("Level processing failed for %s", level_id)
        db.rollback()
        level = db.get(Level, level_id)
        if level:
            level.status = "failed"
            level.processing_stage = "failed"
            level.processing_progress = 100
            level.processing_message = str(exc)[:500] or "Processing failed. Check backend logs."
            db.commit()
    finally:
        db.close()
