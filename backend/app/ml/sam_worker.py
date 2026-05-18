from __future__ import annotations

import argparse
import pickle
from pathlib import Path

from PIL import Image

from app.ml.mask_postprocessing import select_game_masks
from app.ml.sam2_segmenter import generate_masks


def run(image_path: Path, width: int, height: int, segment_limit: int | None, output_path: Path) -> None:
    image = Image.open(image_path).convert("RGB")
    raw_masks = generate_masks(image)
    selected_masks = select_game_masks(raw_masks, width, height, segment_limit)
    with output_path.open("wb") as file:
        pickle.dump((len(raw_masks), selected_masks), file, protocol=pickle.HIGHEST_PROTOCOL)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate SAM2 masks in an isolated process.")
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--width", required=True, type=int)
    parser.add_argument("--height", required=True, type=int)
    parser.add_argument("--segment-limit", type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.image, args.width, args.height, args.segment_limit, args.output)


if __name__ == "__main__":
    main()
