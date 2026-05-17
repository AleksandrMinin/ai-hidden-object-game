from __future__ import annotations

from contextlib import nullcontext
from functools import lru_cache
import json
import os
from typing import Any, Optional

import numpy as np
from PIL import Image

from app.config import settings
from app.ml.common import (
    ALLOWED_COLORS,
    GENERIC_LABELS,
    clean_color,
    model_cache_dir,
    normalize_label,
)


os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")


def import_sam2() -> tuple[Any, Any]:
    try:
        import torch
        from sam2.automatic_mask_generator import SAM2AutomaticMaskGenerator
    except ImportError as exc:
        raise RuntimeError(
            "SAM2 is not installed. SAM2 requires Python >=3.10. "
            "Create a backend venv with Python 3.10+ and run: "
            "pip install -r requirements-ml.txt"
        ) from exc
    return torch, SAM2AutomaticMaskGenerator


def import_qwen() -> tuple[Any, Any, Any, Any]:
    try:
        import torch
        from qwen_vl_utils import process_vision_info
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
    except ImportError as exc:
        raise RuntimeError(
            "Qwen2.5-VL dependencies are not installed. "
            "Run: pip install -r requirements-ml.txt"
        ) from exc
    return torch, AutoProcessor, Qwen2_5_VLForConditionalGeneration, process_vision_info


def pick_device(torch: Any) -> Any:
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def pick_dtype(torch: Any, device: Any) -> Any:
    return torch.float16 if str(device).startswith(("cuda", "mps")) else torch.float32


def pick_qwen_device(torch: Any) -> Any:
    configured = settings.qwen_vl_device.lower().strip()
    if configured == "cpu":
        return torch.device("cpu")
    if configured == "mps" and hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    if configured == "cuda" and torch.cuda.is_available():
        return torch.device("cuda")
    return pick_device(torch)


def autocast_context(torch: Any, device: Any):
    if str(device).startswith("cuda"):
        return torch.autocast("cuda", dtype=torch.bfloat16)
    return nullcontext()


@lru_cache(maxsize=1)
def get_sam2_generator() -> dict[str, Any]:
    torch, generator_class = import_sam2()
    os.environ.setdefault("HF_HOME", str(model_cache_dir()))
    device = pick_device(torch)
    generator = generator_class.from_pretrained(
        settings.sam2_model_id,
        device=device,
        points_per_side=settings.sam2_points_per_side,
        points_per_batch=settings.sam2_points_per_batch,
        pred_iou_thresh=settings.sam2_pred_iou_thresh,
        stability_score_thresh=settings.sam2_stability_score_thresh,
        box_nms_thresh=settings.sam2_box_nms_thresh,
        crop_n_layers=settings.sam2_crop_n_layers,
        crop_nms_thresh=settings.sam2_box_nms_thresh,
        min_mask_region_area=settings.sam2_min_mask_region_area,
        output_mode="binary_mask",
    )
    model = getattr(getattr(generator, "predictor", None), "model", None)
    if model is not None:
        model.to(device)
        model.eval()
    return {"torch": torch, "device": device, "generator": generator}


@lru_cache(maxsize=1)
def get_qwen() -> dict[str, Any]:
    torch, processor_class, model_class, process_vision_info = import_qwen()
    os.environ.setdefault("HF_HOME", str(model_cache_dir()))
    device = pick_qwen_device(torch)
    dtype = pick_dtype(torch, device)
    processor = processor_class.from_pretrained(
        settings.qwen_vl_model_id,
        min_pixels=settings.qwen_vl_min_pixels,
        max_pixels=settings.qwen_vl_max_pixels,
        cache_dir=str(model_cache_dir()),
        local_files_only=settings.hf_local_files_only,
    )
    model_kwargs = {
        "cache_dir": str(model_cache_dir()),
        "local_files_only": settings.hf_local_files_only,
    }
    if dtype is not None:
        model_kwargs["torch_dtype"] = dtype
    model = model_class.from_pretrained(
        settings.qwen_vl_model_id,
        **model_kwargs,
    ).to(device)
    model.eval()
    return {
        "torch": torch,
        "device": device,
        "processor": processor,
        "model": model,
        "process_vision_info": process_vision_info,
    }


def generate_masks(image: Image.Image) -> list[dict[str, Any]]:
    bundle = get_sam2_generator()
    torch = bundle["torch"]
    device = bundle["device"]
    generator = bundle["generator"]
    image_array = np.array(image.convert("RGB"))
    with torch.inference_mode(), autocast_context(torch, device):
        masks = generator.generate(image_array)
    return sorted(masks, key=mask_score, reverse=True)


def mask_score(mask_data: dict[str, Any]) -> float:
    return (
        float(mask_data.get("predicted_iou", 0.0)) * 0.65
        + float(mask_data.get("stability_score", 0.0)) * 0.35
    )


def parse_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if "```" in cleaned:
        cleaned = cleaned.replace("```json", "```")
        cleaned = max(cleaned.split("```"), key=len).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def classify_segment(crop: Image.Image) -> Optional[dict[str, str]]:
    if crop.width < 2 or crop.height < 2:
        return None

    bundle = get_qwen()
    torch = bundle["torch"]
    processor = bundle["processor"]
    model = bundle["model"]
    device = bundle["device"]
    process_vision_info = bundle["process_vision_info"]
    prompt = (
        "The image contains one isolated candidate object from a hidden-object game. "
        "Return only valid JSON with keys: "
        "is_object boolean, label string, color_name string, display_name string. "
        "Use a simple concrete English noun for label. "
        f"color_name must be one of: {', '.join(sorted(ALLOWED_COLORS))}. "
        "If this is background, packaging, texture, shadow, text, or not a playable object, set is_object false."
    )
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": crop},
                {"type": "text", "text": prompt},
            ],
        }
    ]
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    image_inputs, video_inputs = process_vision_info(messages)
    inputs = processor(
        text=[text],
        images=image_inputs,
        videos=video_inputs,
        padding=True,
        return_tensors="pt",
    ).to(device)

    with torch.inference_mode():
        generated = model.generate(**inputs, max_new_tokens=settings.qwen_vl_max_new_tokens, do_sample=False)
    trimmed = [out_ids[len(in_ids) :] for in_ids, out_ids in zip(inputs.input_ids, generated)]
    output = processor.batch_decode(trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]

    try:
        data = parse_json_object(output)
    except Exception:
        return None

    label = normalize_label(data.get("label"))
    color = clean_color(data.get("color_name"))
    if not data.get("is_object") or label in GENERIC_LABELS or not color:
        return None

    display_name = normalize_label(data.get("display_name")) or f"{color} {label}"
    if label not in display_name:
        display_name = f"{color} {label}"
    return {"label": label, "color_name": color, "display_name": display_name}
