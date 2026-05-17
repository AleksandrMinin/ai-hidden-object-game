from __future__ import annotations

from app.config import settings
from app.ml.vision_models import get_qwen, get_sam2_generator


def main() -> None:
    sam = get_sam2_generator()
    qwen = get_qwen()
    print(f"SAM2 ready: {settings.sam2_model_id} on {sam['device']}")
    print(f"Qwen ready: {settings.qwen_vl_model_id} on {qwen['device']}")


if __name__ == "__main__":
    main()
