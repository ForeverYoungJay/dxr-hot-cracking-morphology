#!/usr/bin/env python3
"""Create an auditable dataset/QC issue report from the baseline outputs."""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from analyze_dataset import load_reported_measurements, parse_filename


def main(root: Path, baseline: Path) -> None:
    raw_dir, proc_dir = root / "DXR_hotcracking", root / "processed"
    reported = load_reported_measurements(root / "Measured Severity.xlsx")
    raw = {p.name for p in raw_dir.glob("*.tif")}
    proc = {p.name for p in proc_dir.glob("*.tif")}
    normalized_proc = defaultdict(list)
    for name in proc:
        normalized_proc[name.replace("-1.tif", ".tif")].append(name)

    issues = []
    for name in sorted(raw - set(normalized_proc)):
        issues.append({"severity": "high", "issue_type": "missing_processed", "image_id": name,
                       "detail": "Raw TIFF has no processed counterpart."})
    for normalized, names in sorted(normalized_proc.items()):
        if len(names) > 1:
            issues.append({"severity": "medium", "issue_type": "duplicate_processed", "image_id": normalized,
                           "detail": "Processed variants: " + ", ".join(sorted(names))})
    for name in sorted(raw):
        meta = parse_filename(Path(name))
        key = (meta["alloy_code"], meta["speed_code"])
        if key not in reported:
            issues.append({"severity": "medium", "issue_type": "not_in_measurement_table", "image_id": name,
                           "detail": "Raw image group is absent from Measured Severity.xlsx."})

    feature_file = baseline / "image_features.csv"
    if feature_file.exists():
        for row in csv.DictReader(feature_file.open()):
            if row["qc_status"] != "pass":
                issues.append({"severity": "medium" if row["qc_status"] == "review" else "high",
                               "issue_type": "pixel_count_mismatch" if row["qc_status"] == "review" else "unmatched_measurement",
                               "image_id": row["image_id"],
                               "detail": f"reconstructed={row['mask_pixels_raw']}; reported={row['reported_pixel_count']}; relative_error={row['qc_relative_error']}"})

    baseline.mkdir(parents=True, exist_ok=True)
    out = baseline / "qc_issues.csv"
    with out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["severity", "issue_type", "image_id", "detail"])
        writer.writeheader(); writer.writerows(issues)
    high = sum(i["severity"] == "high" for i in issues)
    medium = sum(i["severity"] == "medium" for i in issues)
    summary = ("# Dataset QC summary\n\n"
               f"- Raw TIFFs: {len(raw)}\n- Processed TIFFs: {len(proc)}\n"
               f"- QC issue rows: {len(issues)} (high={high}, medium={medium})\n\n"
               "Primary mask definition: pixels newly changed to zero between the raw and processed TIFF.\n\n"
               "High-severity items should be excluded from primary morphology analyses until resolved. "
               "Medium-severity items remain available for sensitivity analyses.\n")
    (baseline / "qc_summary.md").write_text(summary)
    print(summary)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--baseline", type=Path, default=Path("outputs/baseline"))
    args = ap.parse_args()
    main(args.root, args.baseline)
