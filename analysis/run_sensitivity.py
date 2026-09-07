#!/usr/bin/env python3
"""Compare skeleton metrics under alternative mask definitions."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from statistics import mean, median
from pathlib import Path

import numpy as np
from PIL import Image

from extract_skeleton_features import skeleton_features


def main(root: Path, out: Path) -> None:
    proc_dir, raw_dir = root / "processed", root / "DXR_hotcracking"
    raw_map = {p.name.replace("-1.tif", ".tif"): p for p in raw_dir.glob("*.tif")}
    rows = []
    for p in sorted(proc_dir.glob("*.tif")):
        proc = np.asarray(Image.open(p)) == 0
        raw_path = raw_map.get(p.name.replace("-1.tif", ".tif"))
        raw = np.asarray(Image.open(raw_path)) == 0 if raw_path else np.zeros_like(proc)
        masks = {"new_zero_only": proc & ~raw, "all_processed_zero": proc}
        for variant, mask in masks.items():
            row = {"image_id": p.name, "mask_variant": variant,
                   "mask_pixels": int(mask.sum())}
            row.update(skeleton_features(mask))
            rows.append(row)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "sensitivity_features.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    paired = defaultdict(dict)
    for row in rows:
        paired[row["image_id"]][row["mask_variant"]] = row
    summary = {}
    for metric in ("mask_pixels", "skeleton_pixels", "skeleton_largest_component_fraction", "skeleton_branch_fraction"):
        changes = []
        for pair in paired.values():
            a = float(pair["new_zero_only"][metric]); b = float(pair["all_processed_zero"][metric])
            if a != 0:
                changes.append((b - a) / a)
        summary[metric] = {"median_relative_change": median(changes) if changes else None,
                           "mean_absolute_relative_change": mean(abs(x) for x in changes) if changes else None}
    (out / "sensitivity_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {len(rows)} rows to {out / 'sensitivity_features.csv'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, default=Path("outputs/sensitivity"))
    args = ap.parse_args()
    main(args.root, args.out)
