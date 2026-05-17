from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

from PIL import Image

from app.ml.common import ProgressCallback, StopCallback
from app.ml.mask_postprocessing import crop_masked_object, mask_to_polygon, polygon_area, select_game_masks
from app.ml.types import DetectedObject
from app.ml.vision_models import classify_segment, generate_masks


def process_level_sam2_qwen(
    image_path: Union[str, Path],
    max_objects: int = 40,
    progress_callback: Optional[ProgressCallback] = None,
    segment_limit: Optional[int] = None,
    stop_callback: Optional[StopCallback] = None,
) -> list[DetectedObject]:
    image = Image.open(image_path).convert("RGB")
    width, height = image.size
    image_area = float(width * height)
    detections: list[DetectedObject] = []
    limit_label = "all" if segment_limit is None else str(segment_limit)

    if progress_callback:
        progress_callback(
            "sam",
            5,
            f"SAM2 is generating object segments for {limit_label} Qwen checks",
            0,
            segment_limit or 0,
        )

    raw_masks = generate_masks(image)
    if stop_callback and stop_callback():
        if progress_callback:
            progress_callback("stopped", 100, "Processing stopped after SAM2", 0, 0)
        return detections

    selected_masks = select_game_masks(raw_masks, width, height, segment_limit)
    qwen_total = min(len(selected_masks), max_objects)
    if progress_callback:
        progress_callback(
            "sam",
            35,
            f"SAM2 selected {qwen_total} confident object components from {len(raw_masks)} masks",
            0,
            qwen_total,
        )

    for index, candidate in enumerate(selected_masks[:max_objects], start=1):
        if stop_callback and stop_callback():
            break

        if progress_callback:
            progress_callback(
                "qwen",
                35 + round((index - 1) / max(1, qwen_total) * 58),
                f"Qwen is classifying segment {index} of {qwen_total}",
                index - 1,
                qwen_total,
            )

        crop = crop_masked_object(image, candidate.segmentation, candidate.bbox)
        classification = classify_segment(crop)
        if stop_callback and stop_callback():
            break
        if not classification:
            continue

        polygon = mask_to_polygon(candidate.segmentation, candidate.bbox)
        area_ratio = candidate.area_ratio
        polygon_ratio = polygon_area(polygon) / image_area
        if polygon_ratio > 0:
            area_ratio = polygon_ratio

        confidence = (
            float(candidate.raw.get("predicted_iou", 0.75)) * 0.7
            + float(candidate.raw.get("stability_score", 0.75)) * 0.3
        )
        detections.append(
            DetectedObject(
                label=classification["label"],
                color_name=classification["color_name"],
                display_name=classification["display_name"],
                confidence=round(min(max(confidence, 0.0), 1.0), 4),
                bbox=candidate.bbox,
                mask_polygon=polygon,
                area_ratio=round(area_ratio, 4),
            )
        )

    if progress_callback:
        progress_callback(
            "saving",
            96,
            f"Qwen accepted {len(detections)} playable objects from {qwen_total} segments",
            len(detections),
            qwen_total,
        )

    return detections
