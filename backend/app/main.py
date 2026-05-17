from datetime import datetime
from pathlib import Path
from random import shuffle
from typing import Optional
from uuid import uuid4
import re

from fastapi import BackgroundTasks, Body, Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import Base, SessionLocal, engine, ensure_sqlite_schema, get_db
from app.game.geometry import hit_test_mask
from app.ml.pipeline import process_level
from app.models import GameRound, GameSession, Level, LevelObject, User
from app.schemas import (
    ClickIn,
    ClickOut,
    GameSessionCreate,
    GameSessionOut,
    LeaderboardRow,
    LevelObjectOut,
    LevelOut,
    LevelPatch,
    ObjectPatch,
    ProcessLevelIn,
    StatsOut,
    StopProcessingIn,
    UserIn,
    UserOut,
)
from app.seed import import_seed_if_empty

Base.metadata.create_all(bind=engine)
ensure_sqlite_schema()
with SessionLocal() as seed_db:
    import_seed_if_empty(seed_db)

app = FastAPI(title=settings.app_name)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

storage_root = Path(__file__).resolve().parents[1] / settings.storage_dir
models_root = Path(__file__).resolve().parents[1] / settings.models_dir
upload_dir = storage_root / "uploads"
mask_dir = storage_root / "masks"
upload_dir.mkdir(parents=True, exist_ok=True)
mask_dir.mkdir(parents=True, exist_ok=True)
models_root.mkdir(parents=True, exist_ok=True)
app.mount("/storage", StaticFiles(directory=storage_root), name="storage")


USERNAME_RE = re.compile(r"^[a-zA-Z0-9_-]{3,24}$")


def current_user_id(x_user_id: Optional[str] = Header(default=None)) -> str:
    return x_user_id or "anonymous"


def get_level_or_404(db: Session, level_id: str) -> Level:
    level = db.scalar(
        select(Level)
        .where(Level.id == level_id)
        .options(selectinload(Level.objects))
    )
    if not level:
        raise HTTPException(status_code=404, detail="Level not found")
    return level


def get_owned_level_or_404(db: Session, level_id: str, user_id: str) -> Level:
    level = get_level_or_404(db, level_id)
    if level.user_id != user_id:
        raise HTTPException(status_code=403, detail="Only the level author can change it")
    return level


def current_object(db: Session, session: GameSession) -> Optional[LevelObject]:
    if session.current_index >= len(session.object_order):
        return None
    return db.get(LevelObject, session.object_order[session.current_index])


def object_group_key(obj: LevelObject) -> str:
    return " ".join(obj.display_name.lower().split())


def grouped_session_targets(objects: list[LevelObject], max_objects: int) -> list[str]:
    groups: dict[str, LevelObject] = {}
    for obj in objects:
        if not obj.is_active:
            continue
        key = object_group_key(obj)
        if key not in groups or obj.confidence > groups[key].confidence:
            groups[key] = obj
    targets = list(groups.values())
    shuffle(targets)
    return [obj.id for obj in targets[: max(1, max_objects)]]


def target_group_members(db: Session, target: LevelObject) -> list[LevelObject]:
    key = object_group_key(target)
    objects = db.scalars(
        select(LevelObject).where(LevelObject.level_id == target.level_id, LevelObject.is_active == True)
    ).all()
    return [obj for obj in objects if object_group_key(obj) == key]


def session_out(db: Session, session: GameSession) -> GameSessionOut:
    data = GameSessionOut.model_validate(session)
    obj = current_object(db, session)
    data.current_object = LevelObjectOut.model_validate(obj) if obj else None
    return data


@app.get("/health")
def health():
    return {"ok": True, "ml_pipeline": "sam2_qwen"}


def normalize_requested_segments(value: Optional[int]) -> int:
    return min(250, max(1, int(value or settings.sam2_top_segments_for_qwen)))


def normalize_username(username: str) -> str:
    value = username.strip().lower()
    if not USERNAME_RE.match(value):
        raise HTTPException(status_code=400, detail="Username must be 3-24 chars: letters, numbers, _ or -")
    return value


@app.post("/auth/username", response_model=UserOut)
def login_username(payload: UserIn, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    username = normalize_username(payload.username)
    existing = db.scalar(select(User).where(User.username == username))
    if existing:
        if user_id == existing.id:
            return existing
        raise HTTPException(status_code=409, detail="Username is already taken")
    user = User(username=username)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.get("/me", response_model=UserOut)
def me(user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.post("/levels", response_model=LevelOut)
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

    suffix = Path(image.filename or "image.jpg").suffix.lower() or ".jpg"
    filename = f"{uuid4()}{suffix}"
    image_path = upload_dir / filename
    image_path.write_bytes(await image.read())

    with Image.open(image_path) as img:
        width, height = img.size

    level = Level(
        user_id=user_id,
        title=title.strip() or "Untitled level",
        image_url=f"/storage/uploads/{filename}",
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


@app.post("/levels/{level_id}/process", response_model=LevelOut)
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


@app.post("/levels/{level_id}/stop", response_model=LevelOut)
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


def run_processing(db: Session, level: Level) -> None:
    level.status = "processing"
    level.processing_stage = "starting"
    level.processing_progress = 1
    level.processing_message = "Preparing image"
    level.processing_done = 0
    level.processing_total = 0
    level.processing_stop_requested = False
    level.processing_keep_partial = True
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
    except Exception:
        db.rollback()
        level = db.get(Level, level_id)
        if level:
            level.status = "failed"
            level.processing_stage = "failed"
            level.processing_progress = 100
            level.processing_message = "Processing failed. Check backend logs."
            db.commit()
    finally:
        db.close()


@app.get("/levels", response_model=list[LevelOut])
def list_levels(db: Session = Depends(get_db)):
    return db.scalars(
        select(Level)
        .options(selectinload(Level.objects))
        .order_by(Level.created_at.desc())
    ).all()


@app.get("/levels/{level_id}", response_model=LevelOut)
def get_level(level_id: str, db: Session = Depends(get_db)):
    return get_level_or_404(db, level_id)


@app.delete("/levels/{level_id}")
def delete_level(level_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    level = get_owned_level_or_404(db, level_id, user_id)
    db.delete(level)
    db.commit()
    return {"ok": True}


@app.patch("/levels/{level_id}", response_model=LevelOut)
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


@app.get("/levels/{level_id}/objects", response_model=list[LevelObjectOut])
def list_objects(level_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    level = get_level_or_404(db, level_id)
    return level.objects


@app.patch("/objects/{object_id}", response_model=LevelObjectOut)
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


@app.post("/game-sessions", response_model=GameSessionOut)
def create_game_session(
    payload: GameSessionCreate,
    user_id: str = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    if not db.get(User, user_id):
        raise HTTPException(status_code=401, detail="Choose a username first")
    level = get_level_or_404(db, payload.level_id)
    if level.status != "ready":
        raise HTTPException(status_code=400, detail="Level is not ready yet")
    object_ids = grouped_session_targets(level.objects, payload.max_objects)
    if not object_ids:
        raise HTTPException(status_code=400, detail="No active objects in this level")
    session = GameSession(user_id=user_id, level_id=level.id, object_order=object_ids)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session_out(db, session)


@app.get("/game-sessions/{session_id}", response_model=GameSessionOut)
def get_game_session(session_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    session = db.get(GameSession, session_id)
    if not session or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session_out(db, session)


@app.post("/game-sessions/{session_id}/click", response_model=ClickOut)
def click(
    session_id: str,
    payload: ClickIn,
    user_id: str = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    session = db.get(GameSession, session_id)
    if not session or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    target = current_object(db, session)
    if not target or target.id != payload.object_id:
        raise HTTPException(status_code=409, detail="Object is not current target")

    hit_object = None
    for candidate in target_group_members(db, target):
        if hit_test_mask(payload.x, payload.y, candidate.mask_polygon):
            hit_object = candidate
            break
    hit = hit_object is not None
    if hit:
        session.found_count += 1
        session.current_index += 1
    else:
        session.mistakes_count += 1

    elapsed = max(0, int((datetime.utcnow() - session.created_at).total_seconds()))
    session.duration_seconds = elapsed
    session.score = max(0, session.found_count * 100 - session.mistakes_count * 20 - elapsed)
    completed = session.current_index >= len(session.object_order)
    if completed:
        session.status = "completed"
        session.finished_at = datetime.utcnow()

    db.add(
        GameRound(
            session_id=session.id,
            object_id=hit_object.id if hit_object else target.id,
            target_text=target.display_name,
            found=hit,
            click_x=payload.x,
            click_y=payload.y,
            time_spent_ms=payload.time_spent_ms,
        )
    )
    db.commit()
    db.refresh(session)

    next_obj = current_object(db, session)
    return ClickOut(
        hit=hit,
        completed=completed,
        score=session.score,
        found_count=session.found_count,
        mistakes_count=session.mistakes_count,
        next_object=LevelObjectOut.model_validate(next_obj) if next_obj else None,
    )


@app.post("/game-sessions/{session_id}/skip", response_model=ClickOut)
def skip_current_object(session_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    session = db.get(GameSession, session_id)
    if not session or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    target = current_object(db, session)
    if not target:
        raise HTTPException(status_code=400, detail="No current target")

    session.mistakes_count += 1
    session.current_index += 1
    elapsed = max(0, int((datetime.utcnow() - session.created_at).total_seconds()))
    session.duration_seconds = elapsed
    session.score = max(0, session.found_count * 100 - session.mistakes_count * 20 - elapsed)
    completed = session.current_index >= len(session.object_order)
    if completed:
        session.status = "completed"
        session.finished_at = datetime.utcnow()

    db.add(
        GameRound(
            session_id=session.id,
            object_id=target.id,
            target_text=target.display_name,
            found=False,
            click_x=-1,
            click_y=-1,
            time_spent_ms=0,
        )
    )
    db.commit()
    db.refresh(session)

    next_obj = current_object(db, session)
    return ClickOut(
        hit=False,
        completed=completed,
        score=session.score,
        found_count=session.found_count,
        mistakes_count=session.mistakes_count,
        next_object=LevelObjectOut.model_validate(next_obj) if next_obj else None,
    )


@app.post("/game-sessions/{session_id}/finish", response_model=GameSessionOut)
def finish_session(session_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    session = db.get(GameSession, session_id)
    if not session or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status == "active":
        session.status = "abandoned"
        session.finished_at = datetime.utcnow()
        session.duration_seconds = max(0, int((session.finished_at - session.created_at).total_seconds()))
    db.commit()
    db.refresh(session)
    return session_out(db, session)


@app.get("/leaderboard", response_model=list[LeaderboardRow])
def leaderboard(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            GameSession.user_id,
            User.username,
            func.sum(GameSession.found_count),
            func.sum(GameSession.score),
            func.count(GameSession.id),
        )
        .join(User, User.id == GameSession.user_id, isouter=True)
        .where(GameSession.status == "completed")
        .group_by(GameSession.user_id, User.username)
        .order_by(func.sum(GameSession.score).desc())
        .limit(20)
    ).all()
    return [
        LeaderboardRow(
            user_id=row[0],
            username=row[1] or row[0],
            total_found_objects=int(row[2] or 0),
            total_score=int(row[3] or 0),
            completed_levels_count=int(row[4] or 0),
        )
        for row in rows
    ]


@app.get("/me/stats", response_model=StatsOut)
def me_stats(user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    levels_count = db.scalar(select(func.count(Level.id))) or 0
    ready_levels_count = db.scalar(select(func.count(Level.id)).where(Level.status == "ready")) or 0
    completed_sessions_count = db.scalar(
        select(func.count(GameSession.id)).where(GameSession.user_id == user_id, GameSession.status == "completed")
    ) or 0
    score, found = db.execute(
        select(func.sum(GameSession.score), func.sum(GameSession.found_count)).where(GameSession.user_id == user_id)
    ).one()
    return StatsOut(
        levels_count=int(levels_count),
        ready_levels_count=int(ready_levels_count),
        completed_sessions_count=int(completed_sessions_count),
        total_score=int(score or 0),
        total_found_objects=int(found or 0),
    )
