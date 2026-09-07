# DXR hot-cracking baseline

`analyze_dataset.py` creates a reproducible image-level inventory and a first
quality-control table from the public dataset.

```bash
python analysis/analyze_dataset.py --root . --out outputs/baseline
```

Outputs:

- `image_features.csv`: one row per processed TIFF, including filename metadata,
  zero-valued mask area, 8-connected component statistics, and reported Excel
  pixel count where a replicate can be matched.
- `inventory.json`: image counts and QC summary.
- `qc_issues.csv` / `qc_summary.md`: missing, duplicate, unmatched, and
  pixel-count discrepancy issues.
- `skeleton_features.csv`: first-pass Zhang-Suen skeleton/topology features.
- `morphology_features.csv`: merged image-level baseline and skeleton table.

Important interpretation rules:

1. The current mask definition is `processed_pixel == 0 and raw_pixel != 0`,
   which removes pre-existing zero-valued raw background.
2. Pixel size is not assumed. Supply `--pixel-size-um <value>` only after it has
   been verified from the source paper or acquisition metadata.
3. Width fields are conservative 4-neighbour Manhattan-distance estimates and
   are exploratory until an Euclidean distance-transform/skeleton implementation
   is added and validated.
4. The Excel measurements remain the baseline source of truth; `qc_status` is a
   flag for discrepancies, not an automatic correction.
5. Skeleton branch counts are pixel counts, not clustered junction counts; they
   are exploratory until topology sensitivity tests are added.
