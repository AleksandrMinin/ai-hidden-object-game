from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "AI Hidden Object Game API"
    database_url: str = "sqlite:///./data/hidden_objects.sqlite3"
    frontend_origin: str = "http://localhost:3000"
    storage_dir: Path = Path("storage")
    models_dir: Path = Path("models")
    max_objects_per_level: int = 40
    hf_local_files_only: bool = False
    sam2_model_id: str = "facebook/sam2-hiera-large"
    sam2_points_per_side: int = 32
    sam2_points_per_batch: int = 64
    sam2_pred_iou_thresh: float = 0.78
    sam2_stability_score_thresh: float = 0.82
    sam2_min_segment_score: float = 0.84
    sam2_box_nms_thresh: float = 0.65
    sam2_crop_n_layers: int = 1
    sam2_min_mask_region_area: int = 120
    sam2_max_segments_before_qwen: int = 80
    sam2_top_segments_for_qwen: int = 10
    sam2_max_merge_area_ratio: float = 0.12
    qwen_vl_model_id: str = "Qwen/Qwen2.5-VL-3B-Instruct"
    qwen_vl_device: str = "cpu"
    qwen_vl_min_pixels: int = 200704
    qwen_vl_max_pixels: int = 1003520
    qwen_vl_max_new_tokens: int = 96
    min_mask_area_ratio: float = 0.002
    max_mask_area_ratio: float = 0.20


settings = Settings()
