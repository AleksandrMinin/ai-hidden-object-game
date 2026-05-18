from dataclasses import dataclass
from typing import Optional


@dataclass
class SegmentClassification:
    label: str
    color_name: Optional[str]
    display_name: str


@dataclass
class DetectedObject:
    label: str
    confidence: float
    bbox: list[float]
    mask_polygon: list[list[float]]
    area_ratio: float
    color_name: Optional[str]
    display_name: str
    mask_url: Optional[str] = None
