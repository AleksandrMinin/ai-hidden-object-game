from pathlib import Path
from typing import Optional, Union

from app.ml.common import ProgressCallback, StopCallback
from app.ml.sam2_qwen_pipeline import process_level_sam2_qwen
from app.ml.types import DetectedObject


def process_level(
    image_path: Union[str, Path],
    max_objects: int = 12,
    progress_callback: Optional[ProgressCallback] = None,
    segment_limit: Optional[int] = None,
    stop_callback: Optional[StopCallback] = None,
) -> list[DetectedObject]:
    return process_level_sam2_qwen(
        image_path,
        max_objects=max_objects,
        progress_callback=progress_callback,
        segment_limit=segment_limit,
        stop_callback=stop_callback,
    )
