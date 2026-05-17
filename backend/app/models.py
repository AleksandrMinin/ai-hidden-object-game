from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def new_id() -> str:
    return str(uuid4())


class Level(Base):
    __tablename__ = "levels"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String, index=True)
    title: Mapped[str] = mapped_column(String(160))
    image_url: Mapped[str] = mapped_column(Text)
    image_path: Mapped[str] = mapped_column(Text)
    image_width: Mapped[int] = mapped_column(Integer)
    image_height: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(24), default="processing")
    processing_stage: Mapped[str] = mapped_column(String(40), default="queued")
    processing_progress: Mapped[int] = mapped_column(Integer, default=0)
    processing_message: Mapped[str] = mapped_column(Text, default="")
    processing_done: Mapped[int] = mapped_column(Integer, default=0)
    processing_total: Mapped[int] = mapped_column(Integer, default=0)
    requested_segments: Mapped[int] = mapped_column(Integer, default=10)
    process_all_segments: Mapped[bool] = mapped_column(Boolean, default=False)
    processing_stop_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    processing_keep_partial: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    objects: Mapped[list["LevelObject"]] = relationship(cascade="all, delete-orphan", back_populates="level")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class LevelObject(Base):
    __tablename__ = "level_objects"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    level_id: Mapped[str] = mapped_column(ForeignKey("levels.id"), index=True)
    label: Mapped[str] = mapped_column(String(80))
    color_name: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    display_name: Mapped[str] = mapped_column(String(120))
    confidence: Mapped[float] = mapped_column(Float)
    bbox: Mapped[list[float]] = mapped_column(JSON)
    mask_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mask_polygon: Mapped[list[list[float]]] = mapped_column(JSON)
    area_ratio: Mapped[float] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    level: Mapped[Level] = relationship(back_populates="objects")


class GameSession(Base):
    __tablename__ = "game_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String, index=True)
    level_id: Mapped[str] = mapped_column(ForeignKey("levels.id"), index=True)
    score: Mapped[int] = mapped_column(Integer, default=0)
    found_count: Mapped[int] = mapped_column(Integer, default=0)
    mistakes_count: Mapped[int] = mapped_column(Integer, default=0)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="active")
    object_order: Mapped[list[str]] = mapped_column(JSON)
    current_index: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class GameRound(Base):
    __tablename__ = "game_rounds"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("game_sessions.id"), index=True)
    object_id: Mapped[str] = mapped_column(ForeignKey("level_objects.id"), index=True)
    target_text: Mapped[str] = mapped_column(String(120))
    found: Mapped[bool] = mapped_column(Boolean)
    click_x: Mapped[float] = mapped_column(Float)
    click_y: Mapped[float] = mapped_column(Float)
    time_spent_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
