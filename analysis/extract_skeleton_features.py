#!/usr/bin/env python3
"""Extract first-pass skeleton/topology features from reconstructed crack masks.

This module intentionally uses only NumPy/Pillow so it runs in the bundled
runtime. The Zhang-Suen thinning and branch-pixel counts are suitable for a
baseline and should be sensitivity-tested before publication.
"""
from __future__ import annotations

import argparse
import csv
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

from image_ops import connected_components


def _neighbors(a: np.ndarray) -> list[np.ndarray]:
    # P2..P9 clockwise around each pixel.
    return [np.roll(np.roll(a, dy, 0), dx, 1) for dy, dx in
            [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]]


def zhang_suen_thin(mask: np.ndarray, max_iter: int = 200) -> np.ndarray:
    """Zhang-Suen thinning for an 8-connected binary mask."""
    img = mask.astype(bool, copy=True)
    img[[0, -1], :] = False
    img[:, [0, -1]] = False
    for _ in range(max_iter):
        changed = False
        for phase in (0, 1):
            n = _neighbors(img)
            count = sum((x.astype(np.uint8) for x in n), np.zeros_like(img, dtype=np.uint8))
            transitions = sum((((~n[i]) & n[(i + 1) % 8]).astype(np.uint8) for i in range(8)),
                              np.zeros_like(img, dtype=np.uint8))
            base = img & (count >= 2) & (count <= 6) & (transitions == 1)
            if phase == 0:
                remove = base & ~(n[0] & n[2] & n[4]) & ~(n[2] & n[4] & n[6])
            else:
                remove = base & ~(n[0] & n[2] & n[6]) & ~(n[0] & n[4] & n[6])
            if remove.any():
                img[remove] = False
                changed = True
        if not changed:
            break
    return img


def skeleton_features(mask: np.ndarray) -> dict:
    skel = zhang_suen_thin(mask)
    n = _neighbors(skel)
    degree = sum((x.astype(np.uint8) for x in n), np.zeros_like(skel, dtype=np.uint8))
    components = connected_components(skel) if skel.any() else []
    sizes = sorted((len(c) for c in components), reverse=True)
    endpoints = int((skel & (degree == 1)).sum())
    branch_pixels = int((skel & (degree > 2)).sum())
    # A first-pass length estimate: each skeleton pixel represents one pixel.
    # Edge-weighted geodesic length is added in a later iteration.
    return {
        "skeleton_pixels": int(skel.sum()),
        "skeleton_component_count_8conn": len(components),
        "skeleton_largest_component_pixels": int(sizes[0]) if sizes else 0,
        "skeleton_largest_component_fraction": float(sizes[0] / skel.sum()) if sizes else 0.0,
        "skeleton_endpoint_pixels": endpoints,
        "skeleton_branch_pixels": branch_pixels,
        "skeleton_branch_fraction": float(branch_pixels / skel.sum()) if skel.any() else 0.0,
    }


def main(root: Path, out: Path, limit: int | None = None) -> None:
    proc_dir, raw_dir = root / "processed", root / "DXR_hotcracking"
    raw_map = {p.name.replace("-1.tif", ".tif"): p for p in raw_dir.glob("*.tif")}
    rows = []
    files = sorted(proc_dir.glob("*.tif"))
    if limit:
        files = files[:limit]
    for p in files:
        raw_path = raw_map.get(p.name.replace("-1.tif", ".tif"))
        arr = np.asarray(Image.open(p))
        mask = arr == 0
        if raw_path:
            raw_arr = np.asarray(Image.open(raw_path))
            mask &= raw_arr != 0
        row = {"image_id": p.name}
        row.update(skeleton_features(mask))
        rows.append(row)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "skeleton_features.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["image_id"])
        w.writeheader(); w.writerows(rows)
    base_file = out / "image_features.csv"
    if base_file.exists() and rows:
        base_rows = {r["image_id"]: r for r in csv.DictReader(base_file.open())}
        merged = []
        for r in rows:
            merged.append({**base_rows.get(r["image_id"], {"image_id": r["image_id"]}), **r})
        with (out / "morphology_features.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(merged[0]))
            w.writeheader(); w.writerows(merged)
        print(f"wrote merged morphology table to {out / 'morphology_features.csv'}")
    print(f"wrote {len(rows)} rows to {out / 'skeleton_features.csv'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, default=Path("outputs/baseline"))
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    main(args.root, args.out, args.limit)
