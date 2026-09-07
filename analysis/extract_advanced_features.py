#!/usr/bin/env python3
"""Extract Euclidean width and weighted skeleton geodesic features."""
from __future__ import annotations

import argparse
import csv
import heapq
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from extract_skeleton_features import zhang_suen_thin


NEIGHBORS = [(-1, -1, math.sqrt(2)), (-1, 0, 1.0), (-1, 1, math.sqrt(2)),
             (0, -1, 1.0), (0, 1, 1.0),
             (1, -1, math.sqrt(2)), (1, 0, 1.0), (1, 1, math.sqrt(2))]


def dijkstra_farthest(points: set[tuple[int, int]], start: tuple[int, int]):
    dist = {start: 0.0}
    heap = [(0.0, start)]
    farthest = start
    while heap:
        d, node = heapq.heappop(heap)
        if d != dist.get(node):
            continue
        if d > dist[farthest]:
            farthest = node
        y, x = node
        for dy, dx, w in NEIGHBORS:
            nxt = (y + dy, x + dx)
            if nxt not in points:
                continue
            nd = d + w
            if nd < dist.get(nxt, float("inf")):
                dist[nxt] = nd
                heapq.heappush(heap, (nd, nxt))
    return farthest, dist[farthest]


def approximate_geodesic_diameter(component: np.ndarray) -> float:
    """Double-sweep weighted diameter (exact for trees, lower bound for cycles)."""
    if len(component) <= 1:
        return 0.0
    points = {tuple(map(int, p)) for p in component}
    a, _ = dijkstra_farthest(points, next(iter(points)))
    _, diameter = dijkstra_farthest(points, a)
    return diameter


def skeleton_edge_length(skel: np.ndarray) -> float:
    horizontal = int((skel[:, :-1] & skel[:, 1:]).sum())
    vertical = int((skel[:-1, :] & skel[1:, :]).sum())
    diag1 = int((skel[:-1, :-1] & skel[1:, 1:]).sum())
    diag2 = int((skel[:-1, 1:] & skel[1:, :-1]).sum())
    return horizontal + vertical + math.sqrt(2) * (diag1 + diag2)


def advanced_features(mask: np.ndarray) -> dict:
    skel = zhang_suen_thin(mask)
    edt = ndimage.distance_transform_edt(mask)
    widths = 2.0 * edt[skel]
    labels, count = ndimage.label(skel, structure=np.ones((3, 3), dtype=np.uint8))
    components = [np.argwhere(labels == i) for i in range(1, count + 1)]
    diameters = [approximate_geodesic_diameter(c) for c in components]

    neighbor_degree = sum((np.roll(np.roll(skel, dy, 0), dx, 1).astype(np.uint8)
                           for dy, dx, _ in NEIGHBORS),
                          np.zeros_like(skel, dtype=np.uint8))
    branch_mask = skel & (neighbor_degree > 2)
    _, branch_nodes = ndimage.label(branch_mask, structure=np.ones((3, 3), dtype=np.uint8))
    total_length = skeleton_edge_length(skel)
    return {
        "width_euclidean_p50_px": float(np.percentile(widths, 50)) if widths.size else None,
        "width_euclidean_p95_px": float(np.percentile(widths, 95)) if widths.size else None,
        "skeleton_total_edge_length_px": total_length,
        "skeleton_geodesic_diameter_max_px": max(diameters, default=0.0),
        "skeleton_branch_nodes_clustered": int(branch_nodes),
        "skeleton_branch_nodes_per_length_px": float(branch_nodes / total_length) if total_length else None,
    }


def main(root: Path, out: Path, pixel_size_um: float | None) -> None:
    proc_dir, raw_dir = root / "processed", root / "DXR_hotcracking"
    raw_map = {p.name.replace("-1.tif", ".tif"): p for p in raw_dir.glob("*.tif")}
    qc = {}
    base = root / "outputs" / "baseline" / "image_features.csv"
    if base.exists():
        qc = {r["image_id"]: r.get("qc_status") for r in csv.DictReader(base.open())}
    rows = []
    for p in sorted(proc_dir.glob("*.tif")):
        raw_path = raw_map.get(p.name.replace("-1.tif", ".tif"))
        proc = np.asarray(Image.open(p)) == 0
        raw = np.asarray(Image.open(raw_path)) == 0 if raw_path else np.zeros_like(proc)
        row = {"image_id": p.name, "qc_status": qc.get(p.name), "pixel_size_um_assumed": pixel_size_um}
        row.update(advanced_features(proc & ~raw))
        if pixel_size_um:
            row["width_euclidean_p50_um"] = row["width_euclidean_p50_px"] * pixel_size_um
            row["width_euclidean_p95_um"] = row["width_euclidean_p95_px"] * pixel_size_um
            row["skeleton_total_edge_length_um"] = row["skeleton_total_edge_length_px"] * pixel_size_um
            row["skeleton_geodesic_diameter_max_um"] = row["skeleton_geodesic_diameter_max_px"] * pixel_size_um
        rows.append(row)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "advanced_morphology_features.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print(f"wrote {len(rows)} rows to {out / 'advanced_morphology_features.csv'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, default=Path("outputs/advanced"))
    ap.add_argument("--pixel-size-um", type=float, default=None)
    args = ap.parse_args()
    main(args.root, args.out, args.pixel_size_um)
