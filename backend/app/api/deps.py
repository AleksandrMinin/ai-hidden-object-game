from __future__ import annotations

from typing import Optional

from fastapi import Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Level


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
