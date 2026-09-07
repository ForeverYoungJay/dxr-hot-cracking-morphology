#!/usr/bin/env python3
"""Inventory and quantify the DXR hot-cracking dataset.

The public processed TIFFs encode the ImageJ-selected region by changing those
pixels to zero. Some raw TIFFs already contain zero-valued background, so the
reconstructed crack mask is ``processed == 0 and raw != 0``. The script then
compares that count with the measurements in Measured Severity.xlsx.

Usage:
    python analysis/analyze_dataset.py --root . --out outputs/baseline
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from itertools import permutations
from collections import deque
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image
from openpyxl import load_workbook

from image_ops import connected_components


AL_TO_NAME = {"5052": "Al5052", "6061": "Al6061", "2024": "Al2024", "7075": "Al7075"}
NI_TO_NAME = {"120": "Haynes120", "160": "Haynes160", "214": "Haynes214",
              "230": "Haynes230", "718": "Haynes718", "X": "HaynesX"}


def parse_filename(path: Path) -> dict:
    p = path.stem.replace("-1", "")
    parts = p.split("_")
    alloy = parts[0]
    if len(parts) >= 4 and parts[1] == "520":
        speed_code, speed = parts[2], float(parts[2]) / 10
        replicate = parts[3]
        power = 520
    else:
        speed_code, speed = parts[1], float(parts[1]) / 10
        replicate = parts[2]
        power = 520
    if alloy in AL_TO_NAME:
        family, alloy_name = "Al", AL_TO_NAME[alloy]
    else:
        family, alloy_name = "Ni", NI_TO_NAME.get(alloy, alloy)
    return {"image_id": path.name, "alloy_code": alloy, "alloy": alloy_name,
            "family": family, "speed_code": speed_code, "speed_m_s": speed,
            "power_W": power, "replicate": replicate}


def load_reported_measurements(xlsx: Path) -> dict[tuple[str, str], list[float]]:
    ws = load_workbook(xlsx, data_only=True, read_only=True).active
    result: dict[tuple[str, str], list[float]] = {}
    section = None
    for row in ws.iter_rows(min_row=1, max_col=9, values_only=True):
        label = row[4]
        if isinstance(label, str) and "0.2 m/s" in label:
            section = "02"
        elif isinstance(label, str) and "0.3 m/s" in label:
            section = "03"
        elif section and label is not None and str(label) not in {"Alloy"}:
            vals = [float(v) for v in row[5:9] if isinstance(v, (int, float))]
            if vals:
                result[(str(label), section)] = vals
    return result


def manhattan_distance_to_background(mask: np.ndarray) -> np.ndarray:
    """Exact 4-neighbour distance transform using a multi-source BFS.

    This conservative fallback avoids requiring scipy/skimage. If those packages
    are available, they can be used later for Euclidean distance and skeletons.
    """
    h, w = mask.shape
    dist = np.full((h, w), np.inf, dtype=np.float32)
    q: deque[tuple[int, int]] = deque()
    for y, x in zip(*np.nonzero(~mask)):
        dist[y, x] = 0.0
        q.append((int(y), int(x)))
    while q:
        y, x = q.popleft()
        nd = dist[y, x] + 1.0
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and nd < dist[ny, nx]:
                dist[ny, nx] = nd
                q.append((ny, nx))
    return dist


def process_image(path: Path, raw_path: Path | None = None, pixel_size_um: float | None = None) -> dict:
    arr = np.asarray(Image.open(path))
    processed_zero = arr == 0
    raw_zero_count = None
    if raw_path is not None and raw_path.exists():
        raw_arr = np.asarray(Image.open(raw_path))
        if raw_arr.shape != arr.shape:
            raise ValueError(f"Raw/processed shape mismatch: {raw_path.name} vs {path.name}")
        raw_zero = raw_arr == 0
        # Some raw TIFFs already contain zero-valued background. The ImageJ
        # crack selection is the set of pixels newly changed to zero.
        mask = processed_zero & ~raw_zero
        raw_zero_count = int(raw_zero.sum())
    else:
        mask = processed_zero
    components = connected_components(mask) if mask.any() else []
    areas = sorted((len(c) for c in components), reverse=True)
    # Width is reported only as a fallback Manhattan estimate; it is explicitly
    # labelled so it cannot be confused with a Euclidean measurement.
    widths = []
    if mask.any() and (~mask).any():
        dist = manhattan_distance_to_background(mask)
        widths = (2.0 * dist[mask]).astype(float)
    meta = parse_filename(path)
    meta.update({
        "width_px": int(arr.shape[1]), "height_px": int(arr.shape[0]),
        "dtype": str(arr.dtype), "raw_zero_pixels": raw_zero_count,
        "processed_zero_pixels": int(processed_zero.sum()),
        "mask_pixels_raw": int(mask.sum()),
        "component_count_8conn": len(components),
        "largest_component_pixels": int(areas[0]) if areas else 0,
        "largest_component_fraction": float(areas[0] / mask.sum()) if areas else 0.0,
        "width_manhattan_p50_px": float(np.percentile(widths, 50)) if len(widths) else None,
        "width_manhattan_p95_px": float(np.percentile(widths, 95)) if len(widths) else None,
        "pixel_size_um_assumed": pixel_size_um,
    })
    if pixel_size_um:
        meta["mask_area_um2_assuming_pixel_size"] = float(mask.sum() * pixel_size_um**2)
        meta["width_manhattan_p95_um_assuming_pixel_size"] = float(np.percentile(widths, 95) * pixel_size_um) if len(widths) else None
    return meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, default=Path("outputs/baseline"))
    ap.add_argument("--pixel-size-um", type=float, default=None,
                    help="Optional externally verified pixel size; never assumed by default.")
    args = ap.parse_args()
    processed = args.root / "processed"
    raw = args.root / "DXR_hotcracking"
    xlsx = args.root / "Measured Severity.xlsx"
    args.out.mkdir(parents=True, exist_ok=True)
    reported = load_reported_measurements(xlsx)

    rows = []
    raw_by_normalized_name = {p.name.replace("-1.tif", ".tif"): p for p in raw.glob("*.tif")}
    for path in sorted(processed.glob("*.tif")):
        normalized_name = path.name.replace("-1.tif", ".tif")
        row = process_image(path, raw_by_normalized_name.get(normalized_name), args.pixel_size_um)
        row["raw_image_id"] = normalized_name if normalized_name in raw_by_normalized_name else None
        rows.append(row)

    # Replicate order in Excel is not guaranteed to match filename numbering.
    # Match each image to the closest unused reported value within its
    # alloy/speed group, preserving an auditable QC comparison.
    groups: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        groups.setdefault((row["alloy_code"], row["speed_code"]), []).append(row)
    for key, group in groups.items():
        values = list(reported.get(key, []))
        for row in group:
            row.update(reported_pixel_count=None, qc_relative_error=None, qc_status="unmatched")
        # Groups contain at most four replicates, so exact minimum-cost matching
        # is simpler and safer than a greedy assignment (important for duplicate
        # processed versions such as 230_03_01 and 230_03_01-1).
        if not values:
            continue
        if len(group) >= len(values):
            choices = permutations(range(len(group)), len(values))
            best = min(choices, key=lambda idxs: sum(abs(group[i]["mask_pixels_raw"] - v) for i, v in zip(idxs, values)))
            matches = [(group[i], v) for i, v in zip(best, values)]
        else:
            choices = permutations(range(len(values)), len(group))
            best = min(choices, key=lambda idxs: sum(abs(r["mask_pixels_raw"] - values[i]) for r, i in zip(group, idxs)))
            matches = [(r, values[i]) for r, i in zip(group, best)]
        for row, value in matches:
            row["reported_pixel_count"] = value
            row["qc_relative_error"] = (row["mask_pixels_raw"] - value) / value
            row["qc_status"] = "pass" if abs(row["qc_relative_error"]) <= 0.02 else "review"

    fields = list(rows[0].keys()) if rows else []
    with (args.out / "image_features.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)
    inventory = {
        "raw_tif_count": len(list(raw.glob("*.tif"))),
        "processed_tif_count": len(rows),
        "reported_measurement_groups": len(reported),
        "qc_pass": sum(r["qc_status"] == "pass" for r in rows),
        "qc_review": sum(r["qc_status"] == "review" for r in rows),
        "qc_unmatched": sum(r["qc_status"] == "unmatched" for r in rows),
        "notes": ["Mask = pixels newly changed to zero between raw and processed TIFFs.",
                  "Pixel size is not assumed unless --pixel-size-um is supplied.",
                  "Width metrics use a 4-neighbour Manhattan fallback and are exploratory."],
    }
    (args.out / "inventory.json").write_text(json.dumps(inventory, indent=2))
    print(json.dumps(inventory, indent=2))


if __name__ == "__main__":
    main()
