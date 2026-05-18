from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

from PIL import Image

from app.ml.qwen_classifier import classify_segment


def _classification_payload(crop_path: Path) -> dict[str, Any] | None:
    with Image.open(crop_path) as crop:
        classification = classify_segment(crop.convert("RGB"))
    return asdict(classification) if classification else None


def run(input_path: Path, output_path: Path) -> None:
    jobs = json.loads(input_path.read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []
    accepted = 0
    total = len(jobs)

    for done, job in enumerate(jobs, start=1):
        classification = _classification_payload(Path(job["crop_path"]))
        accepted += int(classification is not None)
        result = {
            "index": int(job["index"]),
            "classification": classification,
        }
        results.append(result)
        print(
            json.dumps(
                {
                    "event": "result",
                    "done": done,
                    "total": total,
                    "accepted": accepted,
                    **result,
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

    output_path.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Classify masked crops with Qwen2.5-VL in an isolated process.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()
