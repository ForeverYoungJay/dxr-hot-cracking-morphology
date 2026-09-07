#!/usr/bin/env python3
"""Merge image-level features and generate area-equivalent pairs/PCA scores."""
from __future__ import annotations

import argparse
import csv
import itertools
import json
from pathlib import Path

import numpy as np


def read_csv(path: Path) -> list[dict]:
    with path.open() as f:
        return list(csv.DictReader(f))


def main(root: Path, out: Path, area_tol: float = 0.10) -> None:
    base = {r["image_id"]: r for r in read_csv(root / "outputs/baseline/image_features.csv")}
    skel = {r["image_id"]: r for r in read_csv(root / "outputs/raven2/skeleton_features.csv")}
    adv = {r["image_id"]: r for r in read_csv(root / "outputs/advanced_raven2/advanced_morphology_features.csv")}
    rows = []
    for image_id in sorted(set(base) & set(skel) & set(adv)):
        r = {**base[image_id], **skel[image_id], **adv[image_id]}
        r["area_fraction_reconstructed"] = float(r["mask_pixels_raw"]) / (int(r["width_px"]) * int(r["height_px"]))
        rows.append(r)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "morphology_master.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    # Primary pair analysis uses QC-passing images only and robust z-scores.
    metric_names = ["skeleton_total_edge_length_px", "skeleton_geodesic_diameter_max_px",
                    "width_euclidean_p95_px", "skeleton_largest_component_fraction",
                    "skeleton_branch_nodes_per_length_px"]
    valid = [r for r in rows if r.get("qc_status") == "pass" and all(r.get(m) not in (None, "") for m in metric_names)]
    X = np.asarray([[float(r[m]) for m in metric_names] for r in valid], dtype=float)
    med = np.median(X, axis=0); mad = np.median(np.abs(X - med), axis=0); scale = np.where(mad > 0, 1.4826 * mad, 1.0)
    Z = (X - med) / scale
    pairs = []
    for i, j in itertools.combinations(range(len(valid)), 2):
        ai, aj = float(valid[i]["area_fraction_reconstructed"]), float(valid[j]["area_fraction_reconstructed"])
        rel = abs(ai - aj) / ((ai + aj) / 2) if ai + aj else 0.0
        if rel <= area_tol:
            pairs.append({"image_id_a": valid[i]["image_id"], "image_id_b": valid[j]["image_id"],
                          "area_fraction_a": ai, "area_fraction_b": aj,
                          "area_relative_difference": rel,
                          "morphology_distance_robust_z": float(np.linalg.norm(Z[i] - Z[j]))})
    pairs.sort(key=lambda r: r["morphology_distance_robust_z"], reverse=True)
    with (out / "area_equivalent_pairs.csv").open("w", newline="") as f:
        fields = list(pairs[0]) if pairs else ["image_id_a", "image_id_b", "area_relative_difference", "morphology_distance_robust_z"]
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(pairs)

    # PCA by eigen-decomposition of the standardized feature covariance.
    if len(valid) >= 2:
        cov = np.cov(Z, rowvar=False, ddof=1)
        eigvals, eigvecs = np.linalg.eigh(cov)
        order = np.argsort(eigvals)[::-1]; eigvals, eigvecs = eigvals[order], eigvecs[:, order]
        scores = Z @ eigvecs
        score_rows = []
        for r, score in zip(valid, scores):
            score_rows.append({"image_id": r["image_id"], "alloy": r["alloy"], "speed_m_s": r["speed_m_s"],
                               "area_fraction_reconstructed": r["area_fraction_reconstructed"],
                               "PC1": score[0], "PC2": score[1] if score.size > 1 else 0.0})
        with (out / "pca_scores.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(score_rows[0])); w.writeheader(); w.writerows(score_rows)
        explained = (eigvals / eigvals.sum()).tolist()
    else:
        explained = []
    (out / "analysis_summary.json").write_text(json.dumps({
        "master_rows": len(rows), "qc_pass_rows": len(valid), "area_equivalent_pair_count": len(pairs),
        "area_tolerance_fraction": area_tol, "pca_feature_names": metric_names,
        "pca_explained_variance_ratio": explained,
        "notes": ["Primary pair/PCA analyses exclude non-pass QC rows.",
                  "Area is reconstructed mask pixels divided by image dimensions; verify ROI before publication.",
                  "PCA is exploratory and not evidence of physical clusters."]}, indent=2))
    print(json.dumps({"master_rows": len(rows), "qc_pass_rows": len(valid), "pairs": len(pairs), "pca_explained": explained[:2]}, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, default=Path("outputs/analysis"))
    ap.add_argument("--area-tol", type=float, default=0.10)
    args = ap.parse_args(); main(args.root, args.out, args.area_tol)
