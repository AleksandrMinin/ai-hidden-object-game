from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user_id
from app.database import get_db
from app.models import User
from app.schemas import UserIn, UserOut
from app.services.auth_service import normalize_username


router = APIRouter()


@router.post("/auth/register", response_model=UserOut)
def register_username(payload: UserIn, db: Session = Depends(get_db)):
    username = normalize_username(payload.username)
    existing = db.scalar(select(User).where(User.username == username))
    if existing:
        raise HTTPException(status_code=409, detail="Username is already taken")
    user = User(username=username)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/auth/login", response_model=UserOut)
def login_username(payload: UserIn, db: Session = Depends(get_db)):
    username = normalize_username(payload.username)
    user = db.scalar(select(User).where(User.username == username))
    if not user:
        raise HTTPException(status_code=404, detail="Username does not exist")
    return user


@router.post("/auth/username", response_model=UserOut)
def legacy_username_register(payload: UserIn, db: Session = Depends(get_db)):
    return register_username(payload, db)


@router.get("/me", response_model=UserOut)
def me(user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user
