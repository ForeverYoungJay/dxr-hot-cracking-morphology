#!/usr/bin/env python3
"""Non-area severity analysis with alloy-held-out (LOAO) validation.

The target is the reported DXR pixel-count severity. Area-derived predictors
are intentionally excluded to avoid the identity HCS == crack area.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np


FEATURES = ["skeleton_geodesic_diameter_max_px", "width_euclidean_p95_px",
            "skeleton_largest_component_fraction", "skeleton_branch_nodes_per_length_px",
            "skeleton_total_edge_length_px"]


def read_csv(path: Path):
    with path.open() as f:
        return list(csv.DictReader(f))


def rankdata(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x); ranks = np.empty_like(order, dtype=float); ranks[order] = np.arange(len(x), dtype=float)
    return ranks


def spearman(x, y):
    if len(x) < 3: return None
    a, b = rankdata(np.asarray(x)), rankdata(np.asarray(y))
    return float(np.corrcoef(a, b)[0, 1])


def fit_ridge(X, y, alpha=1.0):
    X1 = np.column_stack([np.ones(len(X)), X])
    reg = np.eye(X1.shape[1]); reg[0, 0] = 0
    return np.linalg.solve(X1.T @ X1 + alpha * reg, X1.T @ y)


def main(root: Path, out: Path) -> None:
    master_path = root / "outputs/analysis_raven2/morphology_master.csv"
    if not master_path.exists():
        master_path = root / "outputs/analysis/morphology_master.csv"
    rows = [r for r in read_csv(master_path)
            if r.get("qc_status") == "pass" and r.get("reported_pixel_count") not in (None, "")]
    rows = [r for r in rows if all(r.get(f) not in (None, "") for f in FEATURES)]
    y_all = np.log1p(np.asarray([float(r["reported_pixel_count"]) for r in rows]))
    X_all = np.asarray([[float(r[f]) for f in FEATURES] for r in rows])
    out.mkdir(parents=True, exist_ok=True)

    # Full-data exploratory morphology-response correlations (not validation).
    corr = {f: spearman(X_all[:, i], y_all) for i, f in enumerate(FEATURES)}
    # LOAO: all transforms, thresholds, and coefficients are fit inside fold.
    predictions = []
    regime_rows = []
    for alloy in sorted({r["alloy"] for r in rows}):
        train_idx = [i for i, r in enumerate(rows) if r["alloy"] != alloy]
        test_idx = [i for i, r in enumerate(rows) if r["alloy"] == alloy]
        Xtr, Xte = X_all[train_idx], X_all[test_idx]
        ytr, yte = y_all[train_idx], y_all[test_idx]
        med = np.median(Xtr, axis=0); mad = np.median(np.abs(Xtr - med), axis=0)
        scale = np.where(mad > 0, 1.4826 * mad, 1.0)
        Ztr, Zte = (Xtr - med) / scale, (Xte - med) / scale
        coef = fit_ridge(Ztr, ytr, alpha=1.0)
        pred = np.column_stack([np.ones(len(Zte)), Zte]) @ coef
        # Training-only tertiles define low/intermediate/high severity regimes.
        q1, q2 = np.quantile(ytr, [1 / 3, 2 / 3])
        true_reg = np.digitize(yte, [q1, q2]).astype(int)
        pred_reg = np.digitize(pred, [q1, q2]).astype(int)
        for r, actual, estimate, tr, pr in zip([rows[i] for i in test_idx], yte, pred, true_reg, pred_reg):
            predictions.append({"image_id": r["image_id"], "alloy": alloy, "y_log_severity": actual,
                                "pred_log_severity": estimate, "y_severity": float(np.expm1(actual)),
                                "pred_severity": float(np.expm1(estimate)), "true_regime": int(tr), "pred_regime": int(pr)})
            regime_rows.append({"image_id": r["image_id"], "alloy": alloy, "true_regime": int(tr), "pred_regime": int(pr),
                                "train_q1_log": q1, "train_q2_log": q2})

    pred_y = np.asarray([r["pred_log_severity"] for r in predictions]); true_y = np.asarray([r["y_log_severity"] for r in predictions])
    mae = float(np.mean(np.abs(pred_y - true_y)))
    rmse = float(np.sqrt(np.mean((pred_y - true_y) ** 2)))
    rho = spearman(pred_y, true_y)
    acc = float(np.mean([r["true_regime"] == r["pred_regime"] for r in regime_rows]))
    confusion = [[sum(r["true_regime"] == i and r["pred_regime"] == j for r in regime_rows) for j in range(3)] for i in range(3)]

    for name, data in [("loao_predictions.csv", predictions), ("loao_regimes.csv", regime_rows)]:
        with (out / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    summary = {"rows_used": len(rows), "alloys": sorted({r["alloy"] for r in rows}), "feature_names": FEATURES,
               "morphology_response_spearman_log_severity": corr,
               "loao_log_severity_mae": mae, "loao_log_severity_rmse": rmse,
               "loao_log_severity_spearman": rho, "loao_regime_accuracy": acc,
               "loao_regime_confusion_true_by_pred": confusion,
               "regime_definition": "training-fold tertiles of log1p(reported_pixel_count)",
               "caveat": "Exploratory small-n model; area-derived predictors excluded, but target is itself area-based."}
    (out / "loao_summary.json").write_text(json.dumps(summary, indent=2))

    # Explicit interface for the next physics-model stage.
    template = out / "material_descriptors_template.csv"
    fields = ["alloy", "delta_T_solidification_K", "liquidus_K", "solidus_K",
              "high_temperature_toughness", "thermal_conductivity_W_mK", "thermal_expansion_1_K",
              "source_url", "source_notes"]
    alloys = sorted({r["alloy"] for r in rows})
    with template.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for alloy in alloys: w.writerow({"alloy": alloy})
    print(json.dumps({"rows_used": len(rows), "loao_mae": mae, "regime_accuracy": acc, "spearman": rho}, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, default=Path(".")); ap.add_argument("--out", type=Path, default=Path("outputs/severity_model"))
    args = ap.parse_args(); main(args.root, args.out)
