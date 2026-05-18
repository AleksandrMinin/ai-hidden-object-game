from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import current_user_id, get_level_or_404
from app.database import get_db
from app.models import GameSession, User
from app.schemas import ClickIn, ClickOut, GameSessionCreate, GameSessionOut, LevelObjectOut
from app.services.game_service import (
    abandon_session,
    current_object,
    grouped_session_targets,
    register_click,
    session_out,
    skip_target,
)


router = APIRouter()


@router.post("/game-sessions", response_model=GameSessionOut)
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


@router.get("/game-sessions/{session_id}", response_model=GameSessionOut)
def get_game_session(session_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    session = db.get(GameSession, session_id)
    if not session or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session_out(db, session)


@router.post("/game-sessions/{session_id}/click", response_model=ClickOut)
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

    hit, completed = register_click(db, session, target, payload.x, payload.y, payload.time_spent_ms)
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


@router.post("/game-sessions/{session_id}/skip", response_model=ClickOut)
def skip_current_object(session_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    session = db.get(GameSession, session_id)
    if not session or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    target = current_object(db, session)
    if not target:
        raise HTTPException(status_code=400, detail="No current target")

    completed = skip_target(db, session, target)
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


@router.post("/game-sessions/{session_id}/finish", response_model=GameSessionOut)
def finish_session(session_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    session = db.get(GameSession, session_id)
    if not session or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    abandon_session(session)
    db.commit()
    db.refresh(session)
    return session_out(db, session)
