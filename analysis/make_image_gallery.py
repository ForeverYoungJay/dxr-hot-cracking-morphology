#!/usr/bin/env python3
"""Render every DXR TIFF into labeled, contrast-stretched contact sheets."""
from __future__ import annotations

import argparse
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


def display_image(path: Path, box: tuple[int, int]) -> Image.Image:
    arr = np.asarray(Image.open(path)).astype(np.float32)
    lo, hi = np.percentile(arr, [1, 99]) if arr.max() > arr.min() else (arr.min(), arr.max() + 1)
    scaled = np.clip((arr - lo) / (hi - lo) * 255, 0, 255).astype(np.uint8)
    im = Image.fromarray(scaled, mode="L")
    return ImageOps.contain(im, box, method=Image.Resampling.LANCZOS)


def sheet(paths: list[Path], out: Path, title: str, cols: int = 6, thumb: tuple[int, int] = (240, 240)) -> None:
    label_h, pad = 28, 8
    cell_w, cell_h = thumb[0] + 2 * pad, thumb[1] + label_h + 2 * pad
    rows = math.ceil(len(paths) / cols)
    canvas = Image.new("RGB", (cols * cell_w + pad, rows * cell_h + 48), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, pad), title, fill="black")
    for i, p in enumerate(paths):
        x = pad + (i % cols) * cell_w
        y = 40 + (i // cols) * cell_h
        im = display_image(p, thumb)
        canvas.paste(Image.merge("RGB", (im, im, im)), (x + pad + (thumb[0] - im.width) // 2, y + pad))
        draw.text((x + pad, y + pad + thumb[1] + 2), p.name, fill="black")
    canvas.save(out, dpi=(200, 200))


def main(root: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for folder in ("DXR_hotcracking", "processed"):
        paths = sorted((root / folder).glob("*.tif"))
        sheet(paths, out / f"{folder}_all.png", f"{folder}: {len(paths)} TIFF images")
        by_alloy = defaultdict(list)
        for p in paths:
            by_alloy[p.name.split("_")[0]].append(p)
        for alloy, group in sorted(by_alloy.items()):
            sheet(sorted(group), out / f"{folder}_{alloy}.png", f"{folder} | alloy {alloy} | n={len(group)}", cols=4, thumb=(300, 300))
    (out / "README.txt").write_text(
        "All PNGs are display-only contact sheets. Each TIFF was independently "
        "contrast-stretched between its 1st and 99th intensity percentiles; "
        "source TIFFs were not modified.\n"
    )
    print(f"wrote galleries to {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, default=Path("outputs/image_gallery"))
    args = ap.parse_args(); main(args.root, args.out)
