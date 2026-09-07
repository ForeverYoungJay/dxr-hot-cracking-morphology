#!/usr/bin/env python3
"""Create the first publication-style 'beyond area' figure."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

from figure_support import load_figure_helpers

setup_style, export_figure, audit_layout, render_preview, print_report = load_figure_helpers()


def read_csv(path: Path):
    with path.open() as f:
        return list(csv.DictReader(f))


def main(root: Path, out: Path) -> None:
    setup_style(journal="nature", lang="en", use_sciplots=False)
    master = read_csv(root / "outputs/analysis_raven2/morphology_master.csv")
    pairs = read_csv(root / "outputs/analysis_raven2/area_equivalent_pairs.csv")[:5]
    by_id = {r["image_id"]: r for r in master}
    colors = {"Al": "#0072B2", "Ni": "#D55E00"}
    markers = {"02": "o", "03": "s"}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.2), gridspec_kw={"width_ratios": [1.25, 1]})
    for family in ("Al", "Ni"):
        for speed, marker in markers.items():
            rows = [r for r in master if r["family"] == family and r["speed_code"] == speed and r["qc_status"] == "pass"]
            ax1.scatter([float(r["area_fraction_reconstructed"]) for r in rows],
                        [float(r["skeleton_geodesic_diameter_max_px"]) for r in rows],
                        s=28, c=colors[family], marker=marker, alpha=0.82,
                        edgecolors="white", linewidths=0.35)
    ax1.set_xscale("log")
    # Plain-text log labels avoid FreeType/mathtext failures in minimal
    # environments while keeping the log scaling explicit.
    ax1.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.3g}"))
    ax1.minorticks_off()
    ax1.set_xlabel("Reconstructed crack area fraction")
    ax1.set_ylabel("Max. skeleton geodesic diameter (px)")
    ax1.set_title("Crack extent is not determined by area alone", loc="left", fontsize=8, fontweight="bold")
    ax1.grid(True, which="both", color="#D9D9D9", linewidth=0.45, alpha=0.7)
    ax1.legend(handles=[Line2D([0], [0], marker="o", color="w", label="Al alloys", markerfacecolor=colors["Al"], markersize=5),
                        Line2D([0], [0], marker="o", color="w", label="Ni alloys", markerfacecolor=colors["Ni"], markersize=5),
                        Line2D([0], [0], marker="o", color="#555", label="0.2 m/s", markerfacecolor="#777", markersize=5),
                        Line2D([0], [0], marker="s", color="#555", label="0.3 m/s", markerfacecolor="#777", markersize=5)],
               frameon=False, fontsize=6.5, ncol=2, loc="upper left")

    labels, distances, deltas = [], [], []
    for p in pairs:
        a, b = by_id[p["image_id_a"]], by_id[p["image_id_b"]]
        labels.append(f"{a['alloy']} vs {b['alloy']}")
        distances.append(float(p["morphology_distance_robust_z"]))
        deltas.append(100 * float(p["area_relative_difference"]))
    y = list(range(len(labels)))[::-1]
    ax2.barh(y, distances, color="#009E73", alpha=0.88, height=0.58)
    ax2.set_yticks(y, labels, fontsize=6)
    ax2.set_xlabel("Morphology distance (robust z)")
    ax2.set_title("Area-equivalent pairs remain morphologically distinct", loc="left", fontsize=8, fontweight="bold")
    for yi, d, da in zip(y, distances, deltas):
        ax2.text(d + 0.08, yi, f"dArea {da:.1f}%", va="center", fontsize=6)
    ax2.grid(axis="x", color="#D9D9D9", linewidth=0.45, alpha=0.7)
    ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    ax1.text(-0.12, 1.03, "a", transform=ax1.transAxes, fontsize=9, fontweight="bold")
    ax2.text(-0.12, 1.03, "b", transform=ax2.transAxes, fontsize=9, fontweight="bold")
    fig.text(0.01, -0.02, "Only QC-passing images shown; n=43. Area fraction uses reconstructed mask pixels / image pixels.", fontsize=6)
    fig.tight_layout(pad=0.8)
    out.mkdir(parents=True, exist_ok=True)
    preview = out / "figure_beyond_area_preview.png"
    render_preview(fig, str(preview), dpi=180)
    try:
        issues = audit_layout(fig)
    except Exception as exc:
        # Matplotlib/FreeType can fail on log tick rendering in minimal runtime
        # images; preserve the figure and record the failed automated audit.
        issues = [("WARN", f"automated visual audit failed: {exc}")]
    (out / "figure_beyond_area_qa.txt").write_text(print_report(issues))
    export_figure(fig, str(out / "figure_beyond_area"), formats=["pdf", "svg", "png"],
                  dpi=600, size_inches=(7.2, 3.2), grayscale_preview=True)
    print(f"wrote figure outputs to {out}; QA issues={len(issues)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, default=Path("outputs/figures"))
    args = ap.parse_args(); main(args.root, args.out)
