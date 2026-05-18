from __future__ import annotations

from datetime import datetime
from random import shuffle
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.game.geometry import hit_test_mask
from app.models import GameRound, GameSession, LevelObject
from app.schemas import GameSessionOut, LevelObjectOut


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


def update_session_score(session: GameSession) -> bool:
    elapsed = max(0, int((datetime.utcnow() - session.created_at).total_seconds()))
    session.duration_seconds = elapsed
    session.score = max(0, session.found_count * 100 - session.mistakes_count * 20 - elapsed)
    completed = session.current_index >= len(session.object_order)
    if completed:
        session.status = "completed"
        session.finished_at = datetime.utcnow()
    return completed


def register_click(
    db: Session,
    session: GameSession,
    target: LevelObject,
    x: float,
    y: float,
    time_spent_ms: int,
) -> tuple[bool, bool]:
    hit_object = None
    for candidate in target_group_members(db, target):
        if hit_test_mask(x, y, candidate.mask_polygon):
            hit_object = candidate
            break

    hit = hit_object is not None
    if hit:
        session.found_count += 1
        session.current_index += 1
    else:
        session.mistakes_count += 1

    completed = update_session_score(session)
    db.add(
        GameRound(
            session_id=session.id,
            object_id=hit_object.id if hit_object else target.id,
            target_text=target.display_name,
            found=hit,
            click_x=x,
            click_y=y,
            time_spent_ms=time_spent_ms,
        )
    )
    return hit, completed


def skip_target(db: Session, session: GameSession, target: LevelObject) -> bool:
    session.mistakes_count += 1
    session.current_index += 1
    completed = update_session_score(session)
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
    return completed


def abandon_session(session: GameSession) -> None:
    if session.status != "active":
        return
    session.status = "abandoned"
    session.finished_at = datetime.utcnow()
    session.duration_seconds = max(0, int((session.finished_at - session.created_at).total_seconds()))
