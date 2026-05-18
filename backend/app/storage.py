from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.config import settings


APP_ROOT = Path(__file__).resolve().parents[1]
storage_root = APP_ROOT / settings.storage_dir
models_root = APP_ROOT / settings.models_dir
upload_dir = storage_root / "uploads"
mask_dir = storage_root / "masks"


def ensure_storage_dirs() -> None:
    upload_dir.mkdir(parents=True, exist_ok=True)
    mask_dir.mkdir(parents=True, exist_ok=True)
    models_root.mkdir(parents=True, exist_ok=True)


async def save_upload_image(image: UploadFile) -> Path:
    suffix = Path(image.filename or "image.jpg").suffix.lower() or ".jpg"
    filename = f"{uuid4()}{suffix}"
    image_path = upload_dir / filename
    image_path.write_bytes(await image.read())
    return image_path


def storage_url(path: Path) -> str:
    return f"/storage/uploads/{path.name}"
