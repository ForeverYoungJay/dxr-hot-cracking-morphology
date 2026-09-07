# DXR Hot-Cracking Morphology Analysis

Reproducible analysis of the public dataset **Hot Cracking Susceptibility (DXR)
for Al alloys and Ni alloys Measured by Dynamic X-ray Radiography**.

Dataset: Tang, Gould, and Rollett, Mendeley Data v3,
DOI: [10.17632/tcmd6wnyyg.3](https://doi.org/10.17632/tcmd6wnyyg.3), CC BY 4.0.

## Scope

The project reconstructs ImageJ crack masks from paired raw/processed TIFFs,
performs automated QC, extracts area, width, skeleton, connectivity, branching,
and geodesic descriptors, and evaluates morphology beyond cracked area.

Current primary cohort: 43 automatically QC-passing images. Manual image QC was
explicitly skipped; four review images are reserved for sensitivity analysis and
three missing/unmatched images are excluded.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Main workflow

```bash
python analysis/analyze_dataset.py --root . --out outputs/baseline
python analysis/build_qc_report.py --root . --baseline outputs/baseline
python analysis/create_data_freeze.py --root . --out outputs/data_freeze_v1
python analysis/extract_skeleton_features.py --root . --out outputs/baseline
python analysis/extract_advanced_features.py --root . --out outputs/advanced
python analysis/build_morphology_analysis.py --root . --out outputs/analysis
python analysis/run_nonarea_loao.py --root . --out outputs/severity_model
```

Publication figures are generated with `make_figures.py` and
`make_morphology_summary.py`. If SciPilot is installed, its scripts are detected
under `~/.codex/skills/scipilot-figure-skill/scripts`; otherwise portable
Matplotlib fallbacks are used.

## Important caveats

- The reconstructed mask is `(processed == 0) & (raw != 0)`.
- Physical pixel size and a common physical ROI are not yet independently
  verified; current length/width outputs are primarily reported in pixels.
- The public HCS target is itself cracked pixel area. Non-area morphology-to-HCS
  models are exploratory associations, not independent severity validation.
- The LOAO model is small-sample and should not be presented as production-grade
  cross-alloy prediction.

## Repository contents

- `DXR_hotcracking/`: public raw TIFF images and ImageJ macro.
- `processed/`: public ImageJ-processed TIFF images.
- `Measured Severity.xlsx`: published pixel-count measurements.
- `analysis/`: reproducible processing, QC, modeling, and figure scripts.
- `outputs/`: generated tables, summaries, and publication figures.
