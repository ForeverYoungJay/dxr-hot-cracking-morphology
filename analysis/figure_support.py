"""Portable figure helpers with optional SciPilot integration."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import matplotlib.pyplot as plt


def load_figure_helpers():
    candidates = []
    if os.environ.get("SCIPILOT_FIGURE_SCRIPTS"):
        candidates.append(Path(os.environ["SCIPILOT_FIGURE_SCRIPTS"]))
    candidates.append(Path.home() / ".codex/skills/scipilot-figure-skill/scripts")
    for path in candidates:
        if (path / "setup_style.py").exists():
            sys.path.insert(0, str(path))
            from setup_style import setup_style
            from export_figure import export_figure
            from visual_qa import audit_layout, render_preview, print_report
            return setup_style, export_figure, audit_layout, render_preview, print_report

    def setup_style(**_):
        plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7,
                             "axes.linewidth": 0.7, "lines.linewidth": 0.8,
                             "savefig.dpi": 600, "figure.dpi": 120})

    def export_figure(fig, basename, formats=("pdf", "svg", "png"), dpi=600,
                      size_inches=None, grayscale_preview=False, **_):
        if size_inches:
            fig.set_size_inches(*size_inches)
        written = []
        for ext in formats:
            path = f"{basename}.{ext}"; fig.savefig(path, dpi=dpi, bbox_inches="tight"); written.append(path)
        return written

    def audit_layout(_fig): return []
    def render_preview(fig, out_png, dpi=180): fig.savefig(out_png, dpi=dpi, bbox_inches="tight")
    def print_report(issues): return "PASS" if not issues else "\n".join(f"{a}: {b}" for a, b in issues)
    return setup_style, export_figure, audit_layout, render_preview, print_report
