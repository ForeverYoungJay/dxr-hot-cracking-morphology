# DXR Hot-Cracking Morphology Analysis

Reproducible analysis of the public dataset **Hot Cracking Susceptibility (DXR)
for Al alloys and Ni alloys Measured by Dynamic X-ray Radiography**.

Dataset: Tang, Gould, and Rollett, Mendeley Data v3,
DOI: [10.17632/tcmd6wnyyg.3](https://doi.org/10.17632/tcmd6wnyyg.3), CC BY 4.0.

The analysis reconstructs crack masks from paired DXR and ImageJ TIFFs and
quantifies the extent, width, and topology of the projected crack networks.

## Results at a glance

The primary analysis uses **43 automatically QC-passing images** from 10 Al and
Ni alloys scanned at 0.2 or 0.3 m/s. The dataset contains 49 raw TIFFs and 48
processed TIFFs. The freeze manifest records 43 primary, 4 sensitivity, and 3
excluded entries, including separate processed variants and raw-only entries.
Manual image review was skipped. [Freeze manifest](outputs/data_freeze_v1/data_freeze_v1.csv)

### Similar cracked area, different crack geometry

Among the 43 primary images, **49 image pairs** had a relative difference of at
most 10% in reconstructed crack-pixel fraction. The largest morphology distance
among those pairs occurred for two 768 × 512 images acquired at 0.2 m/s.
[All matched pairs](outputs/analysis_raven2/area_equivalent_pairs.csv)

| Image | Crack pixels / image pixels | W95 (px) | Approx. max. skeleton geodesic diameter (px) |
| --- | ---: | ---: | ---: |
| Al2024 `2024_520_02_2.tif` | 8.607% | 58.1 | 537.5 |
| Al6061 `6061_520_02_2.tif` | 8.584% | 106.0 | 372.8 |

The two fractions differ by **0.27% relative to their mean**. In this selected
pair, Al2024 has the longer skeleton path and Al6061 has the higher width
percentile. The pair is an illustration selected by morphology distance.
[Image-level measurements](outputs/analysis_raven2/morphology_master.csv)

![Crack-pixel fraction versus skeleton geodesic diameter and the top five matched-area pairs](outputs/figures/figure_beyond_area.png)

### Morphology by alloy and scan speed

Each point represents one QC-passing image. The panels show reconstructed
crack-pixel fraction, approximate maximum skeleton geodesic diameter, W95, and
branch-node density. Circles indicate 0.2 m/s and squares indicate 0.3 m/s.

![Individual measurements for four morphology descriptors across ten alloys and two scan speeds](outputs/figures/figure_morphology_summary.png)

### Exploratory leave-one-alloy-out results

A ridge model used five skeleton and width descriptors, with cracked area
omitted from the inputs, to estimate the reported DXR crack-pixel count on the
`log1p` scale. Across 10 held-out alloys and 43 predictions, the pooled
Spearman correlation was **0.943**, log-scale MAE was **0.249**, and agreement
with the training-fold low/intermediate/high thresholds was **38/43 (88.4%)**.
The target and predictors describe the same crack morphology, so this measures
recovery of an area-based target. Independent severity validation would require
a separate outcome. [Model summary](outputs/severity_model_raven2/loao_summary.json) ·
[Held-out predictions](outputs/severity_model_raven2/loao_predictions.csv)

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Reproduce the saved analysis

The figures above use the archived outputs from the Raven2 run. To regenerate
the figures from those tables, run the following from the repository root.

```bash
python analysis/make_figures.py --root . --out outputs/reproduced_figures
python analysis/make_morphology_summary.py --root . --out outputs/reproduced_figures
python analysis/run_nonarea_loao.py --root . --out outputs/reproduced_severity
```

Figure rendering uses SciPilot when available and Matplotlib otherwise.
For upstream mask reconstruction and QC, see the [analysis notes](analysis/README.md).

## Important caveats

- The reconstructed mask is `(processed == 0) & (raw != 0)`.
- The crack-pixel fraction uses the full image as its denominator. A common
  physical ROI and pixel calibration remain unverified, so widths and lengths
  are reported in pixels.
- The materials-physics stage awaits sourced material descriptors.

## Repository contents

- `DXR_hotcracking/`: public raw TIFF images and ImageJ macro.
- `processed/`: public ImageJ-processed TIFF images.
- `Measured Severity.xlsx`: published pixel-count measurements.
- `analysis/`: reproducible processing, QC, modeling, and figure scripts.
- `outputs/`: generated tables, summaries, and publication figures.
