from __future__ import annotations

import json
from pathlib import Path
import selectors
import subprocess
import sys
import tempfile
import time
from typing import Any, Optional

from PIL import Image

from app.ml.common import ProgressCallback, StopCallback
from app.ml.mask_postprocessing import MaskCandidate, crop_masked_object
from app.ml.types import SegmentClassification


QWEN_PROGRESS_START = 35
QWEN_PROGRESS_SPAN = 58


def _progress(done: int, total: int) -> int:
    if total <= 0:
        return QWEN_PROGRESS_START
    return QWEN_PROGRESS_START + round(done / total * QWEN_PROGRESS_SPAN)


def _terminate(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)


def _classification_from_payload(payload: Any) -> Optional[SegmentClassification]:
    if not payload:
        return None
    return SegmentClassification(
        label=str(payload["label"]),
        color_name=payload.get("color_name"),
        display_name=str(payload["display_name"]),
    )


def _emit_qwen_progress(
    progress_callback: Optional[ProgressCallback],
    done: int,
    total: int,
    accepted: int,
) -> None:
    if progress_callback:
        progress_callback(
            "qwen",
            _progress(done, total),
            f"Qwen classified {done} of {total} segments; accepted {accepted} objects",
            done,
            total,
        )


def _write_crop_jobs(
    image: Image.Image,
    candidates: list[MaskCandidate],
    directory: Path,
    stop_callback: Optional[StopCallback],
) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    for index, candidate in enumerate(candidates):
        if stop_callback and stop_callback():
            break
        crop = crop_masked_object(image, candidate.segmentation, candidate.bbox)
        crop_path = directory / f"segment_{index:04d}.png"
        crop.save(crop_path)
        jobs.append({"index": index, "crop_path": str(crop_path)})
    return jobs


def _pairs_from_results(
    candidates: list[MaskCandidate],
    results_by_index: dict[int, SegmentClassification],
) -> list[tuple[MaskCandidate, SegmentClassification]]:
    return [
        (candidates[index], classification)
        for index, classification in sorted(results_by_index.items())
        if 0 <= index < len(candidates)
    ]


def classify_candidates(
    image: Image.Image,
    candidates: list[MaskCandidate],
    max_objects: int,
    progress_callback: Optional[ProgressCallback],
    stop_callback: Optional[StopCallback],
) -> list[tuple[MaskCandidate, SegmentClassification]]:
    limited_candidates = candidates[:max_objects]
    if not limited_candidates:
        return []

    total = len(limited_candidates)
    results_by_index: dict[int, SegmentClassification] = {}
    processed_count = 0
    _emit_qwen_progress(progress_callback, 0, total, 0)

    with tempfile.TemporaryDirectory(prefix="qwen_segments_") as temp_dir_name:
        temp_dir = Path(temp_dir_name)
        jobs = _write_crop_jobs(image, limited_candidates, temp_dir, stop_callback)
        if len(jobs) < total:
            return []

        input_path = temp_dir / "jobs.json"
        output_path = temp_dir / "results.json"
        input_path.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")

        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "app.ml.qwen_worker",
                "--input",
                str(input_path),
                "--output",
                str(output_path),
            ],
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        selector = selectors.DefaultSelector()
        if process.stdout:
            selector.register(process.stdout, selectors.EVENT_READ)

        def record_line(line: str) -> None:
            nonlocal processed_count
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                return
            if event.get("event") != "result":
                return
            processed_count = max(processed_count, int(event.get("done", 0)))
            classification = _classification_from_payload(event.get("classification"))
            if classification:
                results_by_index[int(event["index"])] = classification
            _emit_qwen_progress(
                progress_callback,
                int(event.get("done", 0)),
                int(event.get("total", total)),
                int(event.get("accepted", len(results_by_index))),
            )

        started_at = time.monotonic()
        last_progress_at = started_at
        try:
            while process.poll() is None:
                for key, _ in selector.select(timeout=1):
                    line = key.fileobj.readline()
                    if line:
                        record_line(line)

                if stop_callback and stop_callback():
                    _terminate(process)
                    return _pairs_from_results(limited_candidates, results_by_index)

                if progress_callback and time.monotonic() - last_progress_at >= 15:
                    elapsed = int(time.monotonic() - started_at)
                    progress_callback(
                        "qwen",
                        _progress(processed_count, total),
                        f"Qwen is still classifying segments ({elapsed}s)",
                        processed_count,
                        total,
                    )
                    last_progress_at = time.monotonic()

            if process.stdout:
                for line in process.stdout:
                    record_line(line)

            if process.returncode != 0:
                raise RuntimeError(f"Qwen worker failed with exit code {process.returncode}")

            if not results_by_index and output_path.exists():
                for item in json.loads(output_path.read_text(encoding="utf-8")):
                    classification = _classification_from_payload(item.get("classification"))
                    if classification:
                        results_by_index[int(item["index"])] = classification
        finally:
            selector.close()
            _terminate(process)

    return _pairs_from_results(limited_candidates, results_by_index)
