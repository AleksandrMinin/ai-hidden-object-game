from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

from PIL import Image

from app.ml.common import ProgressCallback, StopCallback
from app.ml.mask_postprocessing import MaskCandidate, mask_to_polygon, polygon_area
from app.ml.qwen_runner import classify_candidates
from app.ml.sam_runner import select_masks
from app.ml.types import DetectedObject, SegmentClassification


def _candidate_confidence(candidate: MaskCandidate) -> float:
    confidence = (
        float(candidate.raw.get("predicted_iou", 0.75)) * 0.7
        + float(candidate.raw.get("stability_score", 0.75)) * 0.3
    )
    return round(min(max(confidence, 0.0), 1.0), 4)


def _to_detection(
    candidate: MaskCandidate,
    classification: SegmentClassification,
    image_area: float,
) -> DetectedObject:
    polygon = mask_to_polygon(candidate.segmentation, candidate.bbox)
    area_ratio = candidate.area_ratio
    polygon_ratio = polygon_area(polygon) / image_area
    if polygon_ratio > 0:
        area_ratio = polygon_ratio

    return DetectedObject(
        label=classification.label,
        color_name=classification.color_name,
        display_name=classification.display_name,
        confidence=_candidate_confidence(candidate),
        bbox=candidate.bbox,
        mask_polygon=polygon,
        area_ratio=round(area_ratio, 4),
    )


def process_level(
    image_path: Union[str, Path],
    max_objects: int = 12,
    progress_callback: Optional[ProgressCallback] = None,
    segment_limit: Optional[int] = None,
    stop_callback: Optional[StopCallback] = None,
) -> list[DetectedObject]:
    image = Image.open(image_path).convert("RGB")
    width, height = image.size
    image_area = float(width * height)
    limit_label = "all" if segment_limit is None else str(segment_limit)

    if progress_callback:
        progress_callback(
            "sam",
            5,
            f"SAM2 is generating object segments for {limit_label} Qwen checks",
            0,
            segment_limit or 0,
        )

    raw_mask_count, selected_masks = select_masks(
        image=image,
        image_path=image_path,
        width=width,
        height=height,
        segment_limit=segment_limit,
        stop_callback=stop_callback,
        progress_callback=progress_callback,
    )
    if stop_callback and stop_callback():
        if progress_callback:
            progress_callback("stopped", 100, "Processing stopped after SAM2", 0, 0)
        return []

    qwen_total = min(len(selected_masks), max_objects)
    if progress_callback:
        progress_callback(
            "sam",
            35,
            f"SAM2 selected {qwen_total} confident object components from {raw_mask_count} masks",
            0,
            qwen_total,
        )

    classified = classify_candidates(
        image=image,
        candidates=selected_masks,
        max_objects=max_objects,
        progress_callback=progress_callback,
        stop_callback=stop_callback,
    )
    detections = [
        _to_detection(candidate, classification, image_area)
        for candidate, classification in classified
    ]

    if progress_callback:
        progress_callback(
            "saving",
            96,
            f"Qwen accepted {len(detections)} playable objects from {qwen_total} segments",
            len(detections),
            qwen_total,
        )

    return detections
