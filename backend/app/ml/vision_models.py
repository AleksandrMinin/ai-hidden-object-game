from __future__ import annotations

from contextlib import nullcontext
from functools import lru_cache
import gc
import os
import warnings
from typing import Any

from app.config import settings
from app.ml.common import model_cache_dir

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
warnings.filterwarnings(
    "ignore",
    message=r".*cannot import name '_C' from 'sam2'.*",
    category=UserWarning,
)


def import_sam2() -> tuple[Any, Any]:
    try:
        import torch
        from sam2.automatic_mask_generator import SAM2AutomaticMaskGenerator
    except ImportError as exc:
        raise RuntimeError(
            "SAM2 is not installed. SAM2 requires Python >=3.10. "
            "Install backend ML requirements and then install SAM2 with "
            "SAM2_BUILD_CUDA=0 pip install --no-build-isolation "
            "\"sam-2 @ git+https://github.com/facebookresearch/sam2.git@2b90b9f5ceec907a1c18123530e92e794ad901a4\""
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
    if str(device).startswith(("cuda", "mps")):
        return torch.float16
    return "auto"


def pick_qwen_device(torch: Any) -> Any:
    configured = settings.qwen_vl_device.lower().strip()
    if configured == "cpu":
        return torch.device("cpu")
    if configured == "mps":
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return torch.device("mps")
        raise RuntimeError("QWEN_VL_DEVICE=mps was requested, but PyTorch MPS is not available.")
    if configured == "cuda":
        if torch.cuda.is_available():
            return torch.device("cuda")
        raise RuntimeError("QWEN_VL_DEVICE=cuda was requested, but PyTorch CUDA is not available.")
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


def release_sam2_generator() -> None:
    bundle = get_sam2_generator.cache_info()
    if bundle.currsize == 0:
        return
    torch = get_sam2_generator()["torch"]
    get_sam2_generator.cache_clear()
    gc.collect()
    clear_torch_memory(torch)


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
        model_kwargs["dtype"] = dtype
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


def release_qwen() -> None:
    bundle = get_qwen.cache_info()
    if bundle.currsize == 0:
        return
    torch = get_qwen()["torch"]
    get_qwen.cache_clear()
    gc.collect()
    clear_torch_memory(torch)


def clear_torch_memory(torch: Any) -> None:
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    if (
        hasattr(torch, "mps")
        and hasattr(torch.mps, "empty_cache")
        and hasattr(torch.backends, "mps")
        and torch.backends.mps.is_available()
    ):
        torch.mps.empty_cache()
