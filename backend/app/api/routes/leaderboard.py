from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import current_user_id
from app.database import get_db
from app.models import GameSession, Level, User
from app.schemas import LeaderboardRow, StatsOut


router = APIRouter()


@router.get("/leaderboard", response_model=list[LeaderboardRow])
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


@router.get("/me/stats", response_model=StatsOut)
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
