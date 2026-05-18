from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Optional

from PIL import Image

from app.config import settings
from app.ml.common import GENERIC_LABELS, clean_color, normalize_label
from app.ml.types import SegmentClassification
from app.ml.vision_models import get_qwen


PROMPTS_ROOT = Path(__file__).resolve().parent / "prompts"
QWEN_SEGMENT_PROMPT = PROMPTS_ROOT / "qwen_segment_classifier.txt"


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


@lru_cache(maxsize=1)
def qwen_segment_prompt() -> str:
    return QWEN_SEGMENT_PROMPT.read_text(encoding="utf-8").strip()


def classify_segment(crop: Image.Image) -> Optional[SegmentClassification]:
    if crop.width < 2 or crop.height < 2:
        return None

    bundle = get_qwen()
    torch = bundle["torch"]
    processor = bundle["processor"]
    model = bundle["model"]
    device = bundle["device"]
    process_vision_info = bundle["process_vision_info"]
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": crop},
                {"type": "text", "text": qwen_segment_prompt()},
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
    if not data.get("is_object") or label in GENERIC_LABELS:
        return None

    display_name = normalize_label(data.get("display_name")) or " ".join(part for part in (color, label) if part)
    if label not in display_name:
        display_name = " ".join(part for part in (color, label) if part)
    return SegmentClassification(label=label, color_name=color, display_name=display_name)
