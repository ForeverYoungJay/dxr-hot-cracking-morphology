#!/usr/bin/env python3
"""Make a raw-point morphology summary figure for small-n groups."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from figure_support import load_figure_helpers

setup_style, export_figure, audit_layout, render_preview, print_report = load_figure_helpers()


def read_csv(path: Path):
    with path.open() as f:
        return list(csv.DictReader(f))


def main(root: Path, out: Path) -> None:
    setup_style(journal="nature", lang="en", use_sciplots=False)
    rows = [r for r in read_csv(root / "outputs/analysis_raven2/morphology_master.csv") if r["qc_status"] == "pass"]
    alloys = ["Al7075", "Al6061", "Al2024", "Al5052", "Haynes230", "Haynes160", "Haynes120", "HaynesX", "Haynes214", "Haynes718"]
    metrics = [
        ("area_fraction_reconstructed", "Crack area fraction", True),
        ("skeleton_geodesic_diameter_max_px", "Max. geodesic diameter (px)", False),
        ("width_euclidean_p95_px", "Crack width, W95 (px)", True),
        ("skeleton_branch_nodes_per_length_px", "Branch-node density (1/px)", False),
    ]
    colors = {"Al": "#0072B2", "Ni": "#D55E00"}
    markers = {"02": "o", "03": "s"}
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.0), sharex=True)
    for ax, (metric, ylabel, logy) in zip(axes.flat, metrics):
        for xi, alloy in enumerate(alloys):
            for speed in ("02", "03"):
                subset = [r for r in rows if r["alloy"] == alloy and r["speed_code"] == speed]
                for k, r in enumerate(subset):
                    # Deterministic small offset keeps replicate points visible.
                    jitter = (-0.12 if speed == "02" else 0.12) + (k - (len(subset) - 1) / 2) * 0.035
                    ax.scatter(xi + jitter, float(r[metric]), marker=markers[speed], s=24,
                               c=colors[r["family"]], edgecolors="white", linewidths=0.35, alpha=0.88, zorder=3)
        if logy:
            ax.set_yscale("log")
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", color="#D9D9D9", linewidth=0.45, alpha=0.7)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    for ax in axes[1]:
        ax.set_xticks(range(len(alloys)), alloys, rotation=42, ha="right", fontsize=6.5)
        ax.set_xlabel("Alloy")
    axes[0, 0].set_title("Small-n raw-point morphology summary", loc="left", fontsize=8, fontweight="bold")
    axes[0, 0].legend(handles=[
        Line2D([0], [0], marker="o", color="w", label="Al alloys", markerfacecolor=colors["Al"], markersize=5),
        Line2D([0], [0], marker="o", color="w", label="Ni alloys", markerfacecolor=colors["Ni"], markersize=5),
        Line2D([0], [0], marker="o", color="#555", label="0.2 m/s", markerfacecolor="#777", markersize=5),
        Line2D([0], [0], marker="s", color="#555", label="0.3 m/s", markerfacecolor="#777", markersize=5)],
        frameon=False, fontsize=6.5, ncol=2, loc="upper right")
    fig.text(0.01, 0.005, "Points are individual QC-passing images (n=43); no group means are shown.", fontsize=6)
    fig.tight_layout(rect=(0, 0.04, 1, 1), pad=0.8)
    out.mkdir(parents=True, exist_ok=True)
    render_preview(fig, str(out / "figure_morphology_summary_preview.png"), dpi=180)
    try:
        issues = audit_layout(fig)
    except Exception as exc:
        issues = [("WARN", f"automated visual audit failed: {exc}")]
    (out / "figure_morphology_summary_qa.txt").write_text(print_report(issues))
    export_figure(fig, str(out / "figure_morphology_summary"), formats=["pdf", "svg", "png"],
                  dpi=600, size_inches=(7.2, 5.0), grayscale_preview=True)
    print(f"wrote figure outputs to {out}; QA issues={len(issues)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, default=Path("outputs/figures"))
    args = ap.parse_args(); main(args.root, args.out)
