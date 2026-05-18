from __future__ import annotations

from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import time
from typing import Optional, Union

from PIL import Image

from app.ml.common import ProgressCallback, StopCallback
from app.ml.mask_postprocessing import MaskCandidate


def _terminate(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)


def select_masks(
    image: Image.Image,
    image_path: Union[str, Path],
    width: int,
    height: int,
    segment_limit: Optional[int],
    stop_callback: Optional[StopCallback],
    progress_callback: Optional[ProgressCallback],
) -> tuple[int, list[MaskCandidate]]:
    _ = image
    with tempfile.NamedTemporaryFile(suffix=".pkl", delete=False) as output:
        output_path = Path(output.name)

    command = [
        sys.executable,
        "-m",
        "app.ml.sam_worker",
        "--image",
        str(image_path),
        "--width",
        str(width),
        "--height",
        str(height),
        "--output",
        str(output_path),
    ]
    if segment_limit is not None:
        command.extend(["--segment-limit", str(segment_limit)])

    process = subprocess.Popen(command)
    started_at = time.monotonic()
    last_progress_at = started_at
    try:
        while process.poll() is None:
            if stop_callback and stop_callback():
                _terminate(process)
                return 0, []
            if progress_callback and time.monotonic() - last_progress_at >= 15:
                elapsed = int(time.monotonic() - started_at)
                progress_callback("sam", 5, f"SAM2 is still generating masks ({elapsed}s)", 0, 0)
                last_progress_at = time.monotonic()
            time.sleep(1)
        if process.returncode != 0:
            raise RuntimeError(f"SAM2 worker failed with exit code {process.returncode}")
        with output_path.open("rb") as file:
            return pickle.load(file)
    finally:
        _terminate(process)
        output_path.unlink(missing_ok=True)
