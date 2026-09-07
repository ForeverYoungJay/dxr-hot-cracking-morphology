#!/usr/bin/env python3
"""Freeze an automatic analysis cohort without manual image review."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def read_csv(path: Path):
    with path.open() as f:
        return list(csv.DictReader(f))


def main(root: Path, out: Path) -> None:
    baseline = root / "outputs/baseline"
    features = read_csv(baseline / "image_features.csv")
    issues = read_csv(baseline / "qc_issues.csv")
    issue_by_id = {}
    for issue in issues:
        issue_by_id.setdefault(issue["image_id"], []).append(issue)
    rows = []
    for r in features:
        status = "primary" if r.get("qc_status") == "pass" else "sensitivity" if r.get("qc_status") == "review" else "exclude"
        reasons = [i["issue_type"] for i in issue_by_id.get(r["image_id"], [])]
        rows.append({"image_id": r["image_id"], "alloy": r["alloy"], "speed_m_s": r["speed_m_s"],
                     "qc_status": r["qc_status"], "freeze_status": status,
                     "reason": ";".join(reasons) or "automatic_qc_pass"})
    # Add raw images with no processed counterpart to the frozen manifest.
    present = {r["image_id"] for r in rows}
    for issue in issues:
        if issue["issue_type"] == "missing_processed" and issue["image_id"] not in present:
            rows.append({"image_id": issue["image_id"], "alloy": "", "speed_m_s": "",
                         "qc_status": "missing", "freeze_status": "exclude", "reason": "missing_processed"})
    rows.sort(key=lambda r: r["image_id"])
    out.mkdir(parents=True, exist_ok=True)
    with (out / "data_freeze_v1.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summary = {"freeze_version": "v1", "manual_review_performed": False,
               "counts": {s: sum(r["freeze_status"] == s for r in rows) for s in ("primary", "sensitivity", "exclude")},
               "primary_rule": "automatic qc_status == pass",
               "sensitivity_rule": "automatic qc_status == review",
               "exclude_rule": "automatic qc_status == unmatched or missing processed",
               "caveat": "No manual image review was performed; review images are not used for primary conclusions."}
    (out / "data_freeze_v1.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, default=Path(".")); ap.add_argument("--out", type=Path, default=Path("outputs/data_freeze_v1"))
    args = ap.parse_args(); main(args.root, args.out)
