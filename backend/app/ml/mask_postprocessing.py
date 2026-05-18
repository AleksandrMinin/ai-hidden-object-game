from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import numpy as np
from PIL import Image, ImageDraw

from app.config import settings
from app.ml.sam2_segmenter import mask_score


MERGE_COMPONENT_LIMIT = 6


@dataclass
class MaskCandidate:
    raw: dict[str, Any]
    bbox: list[float]
    segmentation: np.ndarray
    area_ratio: float
    score: float
    center: tuple[float, float]
    cell: tuple[int, int]


def box_iou(a: list[float], b: list[float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    intersection = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - intersection
    return intersection / union if union else 0.0


def bbox_containment(inner: list[float], outer: list[float]) -> float:
    ix1, iy1 = max(inner[0], outer[0]), max(inner[1], outer[1])
    ix2, iy2 = min(inner[2], outer[2]), min(inner[3], outer[3])
    intersection = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    inner_area = max(0.0, inner[2] - inner[0]) * max(0.0, inner[3] - inner[1])
    return intersection / inner_area if inner_area else 0.0


def mask_containment(inner: MaskCandidate, outer: MaskCandidate) -> float:
    if bbox_containment(inner.bbox, outer.bbox) < 0.35:
        return 0.0
    inner_area = int(inner.segmentation.sum())
    if inner_area <= 0:
        return 0.0
    overlap = np.logical_and(inner.segmentation, outer.segmentation).sum()
    return float(overlap) / float(inner_area)


def center_distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def clamp_bbox_xywh(bbox: list[float], width: int, height: int) -> list[float]:
    x, y, w, h = bbox
    x1 = min(max(0.0, x), float(width))
    y1 = min(max(0.0, y), float(height))
    x2 = min(max(0.0, x + w), float(width))
    y2 = min(max(0.0, y + h), float(height))
    return [round(x1, 2), round(y1, 2), round(max(x1, x2), 2), round(max(y1, y2), 2)]


def bbox_from_mask(mask: np.ndarray) -> list[float]:
    ys, xs = np.where(mask)
    if xs.size == 0 or ys.size == 0:
        return [0.0, 0.0, 0.0, 0.0]
    return [
        round(float(xs.min()), 2),
        round(float(ys.min()), 2),
        round(float(xs.max() + 1), 2),
        round(float(ys.max() + 1), 2),
    ]


def largest_connected_component(mask: np.ndarray) -> np.ndarray:
    """Keep one visible component so bbox, crop, and polygon describe the same object."""
    try:
        import cv2
    except ImportError:
        return mask

    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype("uint8"), connectivity=8)
    if count <= 2:
        return mask

    component_areas = stats[1:, cv2.CC_STAT_AREA]
    largest_label = int(component_areas.argmax()) + 1
    return labels == largest_label


def connected_components(mask: np.ndarray, min_area: int) -> list[np.ndarray]:
    try:
        import cv2
    except ImportError:
        return [mask]

    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype("uint8"), connectivity=8)
    components: list[np.ndarray] = []
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        if area >= min_area:
            components.append(labels == label)
    return components


def polygon_area(points: list[list[float]]) -> float:
    if len(points) < 3:
        return 0.0
    area = 0.0
    for index, point in enumerate(points):
        next_point = points[(index + 1) % len(points)]
        area += point[0] * next_point[1] - next_point[0] * point[1]
    return abs(area) / 2.0


def rectangle_polygon(bbox: list[float]) -> list[list[float]]:
    x1, y1, x2, y2 = bbox
    return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]


def mask_to_polygon(mask: np.ndarray, bbox: list[float], max_points: int = 120) -> list[list[float]]:
    try:
        import cv2
    except ImportError:
        return rectangle_polygon(bbox)

    contours, _ = cv2.findContours(mask.astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return rectangle_polygon(bbox)
    contour = max(contours, key=cv2.contourArea)
    if len(contour) < 3:
        return rectangle_polygon(bbox)
    epsilon = max(1.0, 0.0025 * cv2.arcLength(contour, True))
    approx = cv2.approxPolyDP(contour, epsilon, True).reshape(-1, 2)
    if len(approx) > max_points:
        step = max(1, len(approx) // max_points)
        approx = approx[::step][:max_points]
    return [[round(float(x), 2), round(float(y), 2)] for x, y in approx]


def crop_masked_object(image: Image.Image, mask: np.ndarray, bbox: list[float]) -> Image.Image:
    x1, y1, x2, y2 = [int(round(value)) for value in bbox]
    x1 = min(max(0, x1), image.width)
    y1 = min(max(0, y1), image.height)
    x2 = min(max(0, x2), image.width)
    y2 = min(max(0, y2), image.height)
    if x2 <= x1 or y2 <= y1:
        return Image.new("RGB", (1, 1), "white")

    pad_x = max(8, int((x2 - x1) * 0.12))
    pad_y = max(8, int((y2 - y1) * 0.12))
    x1p = max(0, x1 - pad_x)
    y1p = max(0, y1 - pad_y)
    x2p = min(image.width, x2 + pad_x)
    y2p = min(image.height, y2 + pad_y)

    crop = image.crop((x1p, y1p, x2p, y2p)).convert("RGB")
    crop_mask = Image.fromarray((mask[y1p:y2p, x1p:x2p] > 0).astype("uint8") * 255)
    white = Image.new("RGB", crop.size, "white")
    isolated = Image.composite(crop, white, crop_mask)
    outline = ImageDraw.Draw(isolated)
    outline.rectangle((0, 0, isolated.width - 1, isolated.height - 1), outline=(220, 50, 40), width=3)
    return isolated


def prepare_mask_candidate(
    mask_data: dict[str, Any],
    width: int,
    height: int,
    image_area: float,
) -> Optional[MaskCandidate]:
    predicted_iou = float(mask_data.get("predicted_iou", 0.0))
    stability_score = float(mask_data.get("stability_score", 0.0))
    score = mask_score(mask_data)
    if predicted_iou < settings.sam2_pred_iou_thresh:
        return None
    if stability_score < settings.sam2_stability_score_thresh:
        return None
    if score < settings.sam2_min_segment_score:
        return None

    raw_bbox = mask_data.get("bbox")
    raw_segmentation = mask_data.get("segmentation")
    if raw_bbox is None or len(raw_bbox) != 4 or raw_segmentation is None:
        return None

    segmentation = np.asarray(mask_data["segmentation"], dtype=bool)
    if segmentation.shape != (height, width):
        return None
    segmentation = largest_connected_component(segmentation)

    bbox = bbox_from_mask(segmentation)
    if bbox == [0.0, 0.0, 0.0, 0.0]:
        bbox = clamp_bbox_xywh([float(value) for value in raw_bbox], width, height)
    area_ratio = float(segmentation.sum()) / image_area
    if area_ratio < settings.min_mask_area_ratio or area_ratio > settings.max_mask_area_ratio:
        return None
    if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
        return None

    center_x = (bbox[0] + bbox[2]) / 2.0
    center_y = (bbox[1] + bbox[3]) / 2.0
    return MaskCandidate(
        raw=mask_data,
        bbox=bbox,
        segmentation=segmentation,
        area_ratio=area_ratio,
        score=score,
        center=(center_x, center_y),
        cell=(
            min(3, int(center_x / max(1, width) * 4)),
            min(2, int(center_y / max(1, height) * 3)),
        ),
    )


def candidate_rank(candidate: MaskCandidate) -> float:
    # Whole objects usually have slightly larger masks than fragments, so a small area bonus helps ranking.
    return candidate.score + min(candidate.area_ratio, 0.08) * 0.9


def overlaps_existing(candidate: MaskCandidate, existing: MaskCandidate, relaxed: bool = False) -> bool:
    iou_limit = 0.72 if relaxed else 0.45
    if box_iou(candidate.bbox, existing.bbox) > iou_limit:
        return True
    if bbox_containment(candidate.bbox, existing.bbox) > 0.82:
        return True
    if bbox_containment(existing.bbox, candidate.bbox) > 0.9:
        return True
    return mask_containment(candidate, existing) > 0.72 or mask_containment(existing, candidate) > 0.9


def should_merge_fragments(a: MaskCandidate, b: MaskCandidate, image_area: float) -> bool:
    """Merge only overlapping pieces; distant components remain separate."""
    _ = image_area
    if box_iou(a.bbox, b.bbox) > 0.12:
        return True
    if bbox_containment(a.bbox, b.bbox) > 0.55 or bbox_containment(b.bbox, a.bbox) > 0.55:
        return True

    intersection = np.logical_and(a.segmentation, b.segmentation).sum()
    smaller_area = min(int(a.segmentation.sum()), int(b.segmentation.sum()))
    if smaller_area <= 0:
        return False
    return float(intersection) / float(smaller_area) > 0.2


def merge_candidates(group: list[MaskCandidate], width: int, height: int, image_area: float) -> MaskCandidate:
    union_mask = np.zeros((height, width), dtype=bool)
    score = 0.0
    raw = group[0].raw
    for candidate in group:
        union_mask = np.logical_or(union_mask, candidate.segmentation)
        score = max(score, candidate.score)
        if candidate.score >= mask_score(raw):
            raw = candidate.raw

    bbox = bbox_from_mask(union_mask)
    area_ratio = float(union_mask.sum()) / image_area
    center = ((bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0)
    return MaskCandidate(
        raw=raw,
        bbox=bbox,
        segmentation=union_mask,
        area_ratio=area_ratio,
        score=score,
        center=center,
        cell=(
            min(3, int(center[0] / max(1, width) * 4)),
            min(2, int(center[1] / max(1, height) * 3)),
        ),
    )


def split_candidate_components(
    candidate: MaskCandidate,
    width: int,
    height: int,
    image_area: float,
) -> list[MaskCandidate]:
    min_area = max(1, int(settings.min_mask_area_ratio * image_area))
    components = connected_components(candidate.segmentation, min_area)
    if len(components) <= 1:
        return [candidate]

    split: list[MaskCandidate] = []
    for component in components:
        bbox = bbox_from_mask(component)
        if bbox == [0.0, 0.0, 0.0, 0.0]:
            continue
        area_ratio = float(component.sum()) / image_area
        center = ((bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0)
        split.append(
            MaskCandidate(
                raw=candidate.raw,
                bbox=bbox,
                segmentation=component,
                area_ratio=area_ratio,
                score=candidate.score,
                center=center,
                cell=(
                    min(3, int(center[0] / max(1, width) * 4)),
                    min(2, int(center[1] / max(1, height) * 3)),
                ),
            )
        )
    return split or [candidate]


def merge_fragmented_masks(
    candidates: list[MaskCandidate],
    width: int,
    height: int,
    image_area: float,
) -> list[MaskCandidate]:
    """Union high-quality adjacent masks to reduce duplicate Qwen calls and fragmented game targets."""
    groups: list[list[MaskCandidate]] = []
    for candidate in candidates:
        if candidate.area_ratio > settings.sam2_max_merge_area_ratio:
            groups.append([candidate])
            continue
        merged_into_group = False
        for group in groups:
            if len(group) >= MERGE_COMPONENT_LIMIT:
                continue
            group_area = sum(item.area_ratio for item in group)
            if group_area + candidate.area_ratio > settings.sam2_max_merge_area_ratio:
                continue
            if any(should_merge_fragments(candidate, item, image_area) for item in group):
                group.append(candidate)
                merged_into_group = True
                break
        if not merged_into_group:
            groups.append([candidate])
    merged: list[MaskCandidate] = []
    for group in groups:
        candidate = merge_candidates(group, width, height, image_area)
        merged.extend(split_candidate_components(candidate, width, height, image_area))
    return merged


def select_game_masks(
    masks: list[dict[str, Any]],
    width: int,
    height: int,
    segment_limit: Optional[int],
) -> list[MaskCandidate]:
    image_area = float(width * height)
    pool_size = len(masks) if segment_limit is None else max(settings.sam2_max_segments_before_qwen, segment_limit * 4)
    limit = segment_limit or len(masks)
    candidates = [
        candidate
        for mask_data in masks[:pool_size]
        if (candidate := prepare_mask_candidate(mask_data, width, height, image_area))
    ]
    candidates.sort(key=candidate_rank, reverse=True)

    deduped: list[MaskCandidate] = []
    for candidate in candidates:
        if any(overlaps_existing(candidate, existing, relaxed=True) for existing in deduped):
            continue
        deduped.append(candidate)

    merged = merge_fragmented_masks(deduped, width, height, image_area)
    merged.sort(key=candidate_rank, reverse=True)

    if segment_limit is None:
        return merged

    selected: list[MaskCandidate] = []
    used_cells: set[tuple[int, int]] = set()
    min_distance = min(width, height) * 0.13

    def can_add(candidate: MaskCandidate, relaxed: bool = False) -> bool:
        if any(overlaps_existing(candidate, existing, relaxed=relaxed) for existing in selected):
            return False
        too_close = any(
            center_distance(candidate.center, existing.center) < min_distance
            for existing in selected
        )
        if not relaxed and too_close:
            return False
        return True

    for candidate in merged:
        if len(selected) >= limit:
            break
        if candidate.cell in used_cells or not can_add(candidate):
            continue
        selected.append(candidate)
        used_cells.add(candidate.cell)

    selected_ids = {id(candidate) for candidate in selected}
    for candidate in merged:
        if len(selected) >= limit:
            break
        if id(candidate) in selected_ids or not can_add(candidate, relaxed=True):
            continue
        selected.append(candidate)
        selected_ids.add(id(candidate))

    return selected
