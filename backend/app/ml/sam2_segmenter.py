from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image

from app.ml.vision_models import autocast_context, get_sam2_generator


def mask_score(mask_data: dict[str, Any]) -> float:
    return (
        float(mask_data.get("predicted_iou", 0.0)) * 0.65
        + float(mask_data.get("stability_score", 0.0)) * 0.35
    )


def generate_masks(image: Image.Image) -> list[dict[str, Any]]:
    bundle = get_sam2_generator()
    torch = bundle["torch"]
    device = bundle["device"]
    generator = bundle["generator"]
    image_array = np.array(image.convert("RGB"))
    with torch.inference_mode(), autocast_context(torch, device):
        masks = generator.generate(image_array)
    return sorted(masks, key=mask_score, reverse=True)
