from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class LevelObjectOut(BaseModel):
    id: str
    level_id: str
    label: str
    color_name: Optional[str]
    display_name: str
    confidence: float
    bbox: list[float]
    mask_url: Optional[str]
    mask_polygon: list[list[float]]
    area_ratio: float
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class LevelOut(BaseModel):
    id: str
    user_id: str
    title: str
    image_url: str
    image_width: int
    image_height: int
    status: str
    processing_stage: str
    processing_progress: int
    processing_message: str
    processing_done: int
    processing_total: int
    requested_segments: int
    process_all_segments: bool
    processing_stop_requested: bool
    processing_keep_partial: bool
    created_at: datetime
    objects: list[LevelObjectOut] = []

    class Config:
        from_attributes = True


class ObjectPatch(BaseModel):
    is_active: Optional[bool] = None
    display_name: Optional[str] = None


class LevelPatch(BaseModel):
    title: Optional[str] = None


class ProcessLevelIn(BaseModel):
    requested_segments: Optional[int] = None
    process_all_segments: bool = False


class StopProcessingIn(BaseModel):
    keep_objects: bool = True


class UserIn(BaseModel):
    username: str


class UserOut(BaseModel):
    id: str
    username: str
    created_at: datetime

    class Config:
        from_attributes = True


class GameSessionCreate(BaseModel):
    level_id: str
    max_objects: int = 12


class ClickIn(BaseModel):
    object_id: str
    x: float
    y: float
    time_spent_ms: int = 0


class GameSessionOut(BaseModel):
    id: str
    user_id: str
    level_id: str
    score: int
    found_count: int
    mistakes_count: int
    duration_seconds: int
    status: str
    object_order: list[str]
    current_index: int
    created_at: datetime
    finished_at: Optional[datetime]
    current_object: Optional[LevelObjectOut] = None

    class Config:
        from_attributes = True


class ClickOut(BaseModel):
    hit: bool
    completed: bool
    score: int
    found_count: int
    mistakes_count: int
    next_object: Optional[LevelObjectOut]


class LeaderboardRow(BaseModel):
    user_id: str
    username: str
    total_found_objects: int
    total_score: int
    completed_levels_count: int


class StatsOut(BaseModel):
    levels_count: int
    ready_levels_count: int
    completed_sessions_count: int
    total_score: int
    total_found_objects: int
