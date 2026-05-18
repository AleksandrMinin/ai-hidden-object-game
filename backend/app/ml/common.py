from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Optional

from app.config import settings


ProgressCallback = Callable[[str, int, str, int, int], None]
StopCallback = Callable[[], bool]

GENERIC_LABELS = {
    "",
    "object",
    "objects",
    "thing",
    "things",
    "item",
    "items",
    "part",
    "area",
    "background",
    "surface",
    "image",
    "photo",
    "picture",
    "scene",
    "stuff",
}

COLOR_FALLBACKS = {"unknown", "none", "n/a", "null", "transparent", "color", "colored"}


def backend_root() -> Path:
    return Path(__file__).resolve().parents[2]


def model_cache_dir() -> Path:
    path = backend_root() / settings.models_dir / "huggingface"
    path.mkdir(parents=True, exist_ok=True)
    return path


def normalize_label(label: Any) -> str:
    text = str(label or "").lower().strip()
    for prefix in ("a ", "an ", "the "):
        if text.startswith(prefix):
            text = text[len(prefix) :]
    text = " ".join(text.replace("_", " ").replace("\n", " ").split())
    return text.rstrip(".")[:80]


def clean_color(color: Any) -> Optional[str]:
    value = normalize_label(color)
    if not value or value in COLOR_FALLBACKS or value in GENERIC_LABELS:
        return None
    words = value.split()
    if len(words) > 3:
        return None
    return " ".join(words)[:40]
