# ML Pipeline Notes

The production MVP pipeline is SAM2 automatic segmentation followed by Qwen2.5-VL classification:

1. SAM2 generates candidate masks.
2. `mask_postprocessing.py` filters low-quality masks, removes nested duplicates, and merges adjacent fragments.
3. Qwen2.5-VL classifies the remaining masked crops into playable objects with `label`, `color_name`, and `display_name`.
4. `sam2_qwen_pipeline.py` converts accepted candidates into `DetectedObject` records for the game API.

Main modules:

- `vision_models.py` loads and runs SAM2 and Qwen.
- `mask_postprocessing.py` owns geometry, duplicate suppression, and fragment merging.
- `sam2_qwen_pipeline.py` orchestrates progress, stop handling, and final object creation.

The backend downloads model files into `backend/models/huggingface/` unless `HF_LOCAL_FILES_ONLY=true`.
