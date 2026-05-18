from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, Form, HTTPException, UploadFile
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import current_user_id, get_level_or_404, get_owned_level_or_404
from app.database import get_db
from app.models import Level, LevelObject, User
from app.schemas import (
    LevelObjectOut,
    LevelOut,
    LevelPatch,
    ObjectPatch,
    ProcessLevelIn,
    StopProcessingIn,
)
from app.services.level_processing import normalize_requested_segments, process_level_job
from app.storage import save_upload_image, storage_url


router = APIRouter()


@router.post("/levels", response_model=LevelOut)
async def create_level(
    background_tasks: BackgroundTasks,
    title: str = Form(...),
    image: UploadFile = File(...),
    requested_segments: int = Form(10),
    process_all_segments: bool = Form(False),
    user_id: str = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    if not db.get(User, user_id):
        raise HTTPException(status_code=401, detail="Choose a username first")
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Upload an image file")

    image_path = await save_upload_image(image)
    with Image.open(image_path) as img:
        width, height = img.size

    level = Level(
        user_id=user_id,
        title=title.strip() or "Untitled level",
        image_url=storage_url(image_path),
        image_path=str(image_path),
        image_width=width,
        image_height=height,
        status="processing",
        processing_stage="queued",
        processing_progress=0,
        processing_message="Queued for processing",
        processing_done=0,
        processing_total=0,
        requested_segments=normalize_requested_segments(requested_segments),
        process_all_segments=process_all_segments,
        processing_stop_requested=False,
        processing_keep_partial=True,
    )
    db.add(level)
    db.commit()
    db.refresh(level)
    background_tasks.add_task(process_level_job, level.id)
    db.refresh(level)
    return level


@router.post("/levels/{level_id}/process", response_model=LevelOut)
def process_level_endpoint(
    level_id: str,
    background_tasks: BackgroundTasks,
    payload: Optional[ProcessLevelIn] = Body(default=None),
    user_id: str = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    level = get_owned_level_or_404(db, level_id, user_id)
    if payload:
        level.requested_segments = normalize_requested_segments(payload.requested_segments)
        level.process_all_segments = payload.process_all_segments
    level.status = "processing"
    level.processing_stage = "queued"
    level.processing_progress = 0
    level.processing_message = "Queued for reprocessing"
    level.processing_done = 0
    level.processing_total = 0
    level.processing_stop_requested = False
    level.processing_keep_partial = True
    db.commit()
    background_tasks.add_task(process_level_job, level.id)
    db.refresh(level)
    return level


@router.post("/levels/{level_id}/stop", response_model=LevelOut)
def stop_level_processing(
    level_id: str,
    payload: StopProcessingIn,
    user_id: str = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    level = get_owned_level_or_404(db, level_id, user_id)
    if level.status != "processing":
        return level
    level.processing_stop_requested = True
    level.processing_keep_partial = payload.keep_objects
    level.processing_stage = "stopping"
    level.processing_message = "Stop requested. Current model step will finish first."
    if not payload.keep_objects:
        for old in list(level.objects):
            db.delete(old)
        db.flush()
    db.commit()
    db.refresh(level)
    return level


@router.get("/levels", response_model=list[LevelOut])
def list_levels(db: Session = Depends(get_db)):
    return db.scalars(
        select(Level)
        .options(selectinload(Level.objects))
        .order_by(Level.created_at.desc())
    ).all()


@router.get("/levels/{level_id}", response_model=LevelOut)
def get_level(level_id: str, db: Session = Depends(get_db)):
    return get_level_or_404(db, level_id)


@router.delete("/levels/{level_id}")
def delete_level(level_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    level = get_owned_level_or_404(db, level_id, user_id)
    db.delete(level)
    db.commit()
    return {"ok": True}


@router.patch("/levels/{level_id}", response_model=LevelOut)
def patch_level(
    level_id: str,
    patch: LevelPatch,
    user_id: str = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    level = get_owned_level_or_404(db, level_id, user_id)
    if patch.title is not None:
        level.title = patch.title.strip() or level.title
    db.commit()
    db.refresh(level)
    return level


@router.get("/levels/{level_id}/objects", response_model=list[LevelObjectOut])
def list_objects(level_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    level = get_level_or_404(db, level_id)
    return level.objects


@router.patch("/objects/{object_id}", response_model=LevelObjectOut)
def patch_object(
    object_id: str,
    patch: ObjectPatch,
    user_id: str = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    obj = db.get(LevelObject, object_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Object not found")
    level = db.get(Level, obj.level_id)
    if not level or level.user_id != user_id:
        raise HTTPException(status_code=404, detail="Object not found")
    if patch.is_active is not None:
        obj.is_active = patch.is_active
    if patch.display_name is not None:
        obj.display_name = patch.display_name.strip() or obj.display_name
    db.commit()
    db.refresh(obj)
    return obj
