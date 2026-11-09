"""Render factual reports and exportable figures from frozen score summaries."""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path


def _radius(value, maximum):
    return f">{maximum:g}" if value is None else f"{value:.1f}"


def _difference_interval(values):
    if values is None:
        return "unidentified"
    lo = "-inf" if values[0] is None else f"{values[0]:.1f}"
    hi = "+inf" if values[1] is None else f"{values[1]:.1f}"
    return f"[{lo}, {hi}]"


def _false_alarm(row):
    return f"{row['pd'][0]:.4f} [{row['pd_ci_lo'][0]:.4f}, {row['pd_ci_hi'][0]:.4f}]"


def render_report(summary, manifest):
    planned = len(manifest["protocol"]["conditions"])
    lines = ["# Frozen carrier-binding evaluation", "",
             f"Completed conditions: {len(summary['conditions'])}/{planned}.", "",
             f"Manifest SHA-256: `{summary['manifest']}`. Source commit: `{manifest['git_commit']}`.", ""]
    if summary["purpose"] == "smoke":
        lines += ["**Smoke run: software validation only; not scientific evidence.**", ""]
    lines += ["The comparator uses the simulator's known AR(1) timing covariance and tests constant displacement. Calibration and evaluation use different environments. All methods see the same observations within each trial.", "",
              "Intervals are approximate, pointwise 95% environment-cluster bootstrap intervals with threshold recalibration. Rate intervals include a binomial floor; this does not establish exact coverage under clustering. Radius intervals use bootstrap first crossings. The false-alarm check requires the upper interval bound to be at most 0.02 for both methods. It does not prove an exact 0.01 false-alarm rate or simultaneous control across conditions.", "",
              "Negative radius differences favor fusion; positive differences favor GLS timing. An unidentified difference or unbounded radius is retained as such.", "",
              "| Condition | Window (s) | Module r95 (m) | Fused radius (m) | GLS radius (m) | Fused minus GLS (m), 95% CI | False-alarm check | Result |",
              "|---|---:|---:|---:|---:|---|---|---|"]
    for condition in summary["conditions"]:
        own = condition["own_calibration"]
        focal = 30 if 30 in own["windows_s"] else own["windows_s"][-1]
        for comp in own["comparisons"]:
            if comp["window_s"] != focal:
                continue
            f = next(x for x in own["detectors"][comp["fused"]]["windows"] if x["window_s"] == focal)
            g = next(x for x in own["detectors"][comp["baseline"]]["windows"] if x["window_s"] == focal)
            maximum = max(own["seps_m"])
            delta = "unidentified" if comp["radius_difference_m"] is None else f"{comp['radius_difference_m']:.1f}"
            control = "passes" if comp["both_false_alarm_bounds_at_most_002"] else "fails"
            verdict = "fusion advantage supported" if comp["fused_advantage_supported"] else "fusion advantage not established"
            lines.append(f"| {condition['name']} | {focal:g} | {comp['fused'].split('_')[-1]} | {_radius(f['radius_m'], maximum)} | {_radius(g['radius_m'], maximum)} | {delta}; {_difference_interval(comp['radius_difference_ci_m'])} | {control} | {verdict} |")
    lines += ["", "## Held-out false-alarm rates", "",
              "Brackets give approximate 95% intervals. Base thresholds are transferred from the first condition; own thresholds are recalibrated on a separate pool for the current condition.", "",
              "| Condition | Detector | Window (s) | Base calibration | Own calibration |", "|---|---|---:|---|---|"]
    for condition in summary["conditions"]:
        own = condition["own_calibration"]
        base = condition.get("base_calibration", own)
        focal = 30 if 30 in own["windows_s"] else own["windows_s"][-1]
        for detector, detail in own["detectors"].items():
            if not detector.startswith(("fused_", "tdoa_gls_")):
                continue
            row = next(x for x in detail["windows"] if x["window_s"] == focal)
            previous = next(x for x in base["detectors"][detector]["windows"] if x["window_s"] == focal)
            lines.append(f"| {condition['name']} | {detector} | {focal:g} | {_false_alarm(previous)} | {_false_alarm(row)} |")
    lines += ["", "All windows, methods, rates and radius intervals are available in `rates.csv` and `summary.json`. Compressed NPZ archives retain each trial's scores, environment ID and trial ID, with seed/config metadata and SHA-256 receipts.", "",
              "These runs do not retroactively finalize the paper's earlier developmental intervals, sequential decision-time summaries, or hardware claims.", ""]
    return "\n".join(lines)


def write_report(out):
    out = Path(out)
    summary = json.loads((out / "summary.json").read_text())
    manifest = json.loads((out / "manifest.json").read_text())
    (out / "report.md").write_text(render_report(summary, manifest))
    with (out / "rates.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["condition", "calibration", "detector", "window_s", "separation_m", "n", "rate", "ci_lo", "ci_hi", "radius_m", "radius_ci_lo_m", "radius_ci_hi_m"])
        for condition in summary["conditions"]:
            for calibration in ("own_calibration", "base_calibration"):
                if calibration not in condition:
                    continue
                result = condition[calibration]
                for detector, detail in result["detectors"].items():
                    for row in detail["windows"]:
                        for j, sep in enumerate(result["seps_m"]):
                            writer.writerow([condition["name"], calibration, detector, row["window_s"], sep, row["n"][j], row["pd"][j], row["pd_ci_lo"][j], row["pd_ci_hi"][j], row["radius_m"], *row["radius_ci_m"]])
    # Set the cache location before importing matplotlib; all outputs stay on SSD.
    os.environ.setdefault("MPLCONFIGDIR", str(out / "matplotlib-cache"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for condition in summary["conditions"]:
        result = condition["own_calibration"]
        focal = 30 if 30 in result["windows_s"] else result["windows_s"][-1]
        fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), sharey=True, constrained_layout=True)
        for ax, radius in zip(axes, (15, 50, 150)):
            for method, label, color in (("fused", "Fusion", "#2563eb"), ("tdoa_only", "Timing: mean distance", "#64748b"), ("tdoa_gls", "Timing: correlated GLS", "#d97706")):
                row = next(x for x in result["detectors"][f"{method}_{radius}"]["windows"] if x["window_s"] == focal)
                ax.plot(result["seps_m"], row["pd"], marker="o", markersize=3, color=color, label=label)
                ax.fill_between(result["seps_m"], row["pd_ci_lo"], row["pd_ci_hi"], color=color, alpha=.12)
            ax.axhline(.9, color="#111827", linewidth=.8, linestyle=":")
            ax.set_xscale("symlog", linthresh=5)
            ax.set_ylim(-.025, 1.025)
            ax.set_title(f"Module r95 = {radius} m")
            ax.set_xlabel("Separation (m)")
            ax.grid(alpha=.2)
        axes[0].set_ylabel("Alarm probability")
        axes[-1].legend(fontsize=8, loc="lower right")
        prefix = "SMOKE — " if summary["purpose"] == "smoke" else ""
        fig.suptitle(f"{prefix}{condition['name']} | {focal:g} s | approximate pointwise 95% intervals")
        for suffix in ("pdf", "png"):
            fig.savefig(out / f"{condition['name']}.{suffix}", dpi=180)
        plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory")
    args = parser.parse_args(argv)
    write_report(args.run_directory)


if __name__ == "__main__":
    main()
