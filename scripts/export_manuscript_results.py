#!/usr/bin/env python3
"""Export numerical tables and figures from the saved frozen production summary.

Run from the repository root:
    python3 scripts/export_manuscript_results.py

This exporter reads saved estimates and intervals. It does not import the
simulator, recalibrate thresholds, or recompute scientific results.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import csv
import hashlib
import io
import json
import math
import os
import shlex
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CONDITIONS = (
    "independent",
    "persistent",
    "decorr_10m",
    "decorr_50m",
    "logdist_pathloss",
    "rayleigh_like_fading",
    "antenna_sigma_4db",
    "rx_survey_error_20m",
    "altitude_120m",
)
LABELS = {
    "independent": "Independent errors (base)",
    "persistent": r"Persistent errors ($\tau=5$\,s)",
    "decorr_10m": r"Decorrelation length 10\,m",
    "decorr_50m": r"Decorrelation length 50\,m",
    "logdist_pathloss": "Log-distance path loss",
    "rayleigh_like_fading": "Rayleigh-like fading",
    "antenna_sigma_4db": r"Antenna variation $\sigma=4$\,dB",
    "rx_survey_error_20m": r"Receiver survey error 20\,m",
    "altitude_120m": r"Altitude 120\,m",
}
PRIMARY_CONDITIONS = CONDITIONS[:2]
RADII = (15, 50, 150)
SEPARATIONS = (0, 5, 10, 20, 40, 80, 160, 320)
WINDOW = 30.0
METHODS = (
    ("fused", "Fusion", "#0072B2", "o", "-"),
    ("tdoa_only", "Legacy mean-distance timing", "#D55E00", "s", "--"),
    ("tdoa_gls", "Correlated GLS timing", "#009E73", "^", "-."),
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def window(summary: dict, detector: str) -> dict:
    matches = [w for w in summary["detectors"][detector]["windows"] if w["window_s"] == WINDOW]
    require(len(matches) == 1, f"Expected one {WINDOW:g} s window for {detector}")
    return matches[0]


def comparison(summary: dict, radius: int) -> dict:
    matches = [
        c for c in summary["comparisons"]
        if c["fused"] == f"fused_{radius}"
        and c["baseline"] == f"tdoa_gls_{radius}"
        and c["window_s"] == WINDOW
    ]
    require(len(matches) == 1, f"Expected one paired comparison for r95={radius}")
    return matches[0]


def validate(summary: dict) -> dict:
    require(summary["purpose"] == "production", "Only the frozen production summary may be exported")
    require(len(summary["conditions"]) == 9, "Expected all nine production conditions")
    conditions = {c["name"]: c for c in summary["conditions"]}
    require(set(conditions) == set(CONDITIONS), "Production condition names differ from the frozen design")
    require(len(summary["manifest"]) == 64, "Missing manifest SHA-256")
    for name in CONDITIONS:
        condition = conditions[name]
        for calibration in ("own_calibration", "base_calibration"):
            if calibration not in condition:
                require(name == "independent", f"Missing {calibration} for {name}")
                continue
            saved = condition[calibration]
            require(saved["seps_m"] == list(SEPARATIONS), f"Unexpected separation grid in {name}")
            require(saved["p_fa_target"] == 0.01, f"Unexpected false-alarm target in {name}")
            require(saved["target_pd"] == 0.9, f"Unexpected detection target in {name}")
            require(saved["false_alarm_upper_limit"] == 0.02, f"Unexpected false-alarm check in {name}")
            require("approximate pointwise 95%" in saved["interval_method"], "Interval method changed")
            require(saved["n_boot"] > 0, "Missing bootstrap replicates")
            for prefix, *_ in METHODS:
                for radius in RADII:
                    value = window(saved, f"{prefix}_{radius}")
                    for field in ("pd", "pd_ci_lo", "pd_ci_hi", "n"):
                        require(len(value[field]) == len(SEPARATIONS), f"Incomplete {field} for {name}")
                    for point, lo, hi in zip(value["pd"], value["pd_ci_lo"], value["pd_ci_hi"]):
                        require(all(math.isfinite(x) for x in (point, lo, hi)), "Non-finite rate")
                        require(0 <= lo <= point <= hi <= 1, f"Invalid rate interval in {name}")
                    require(all(n > 0 for n in value["n"]), f"Missing trial counts in {name}")
                    require("radius_status" in value and "radius_ci_m" in value, "Missing radius status or interval")
                    require(len(value["radius_ci_m"]) == 2, "Missing radius interval endpoints")
                    require(
                        value["false_alarm_control"] == (value["pd_ci_hi"][0] <= saved["false_alarm_upper_limit"]),
                        f"False-alarm flag disagrees with saved bound in {name}",
                    )
            for radius in RADII:
                pair = comparison(saved, radius)
                require("identified_bootstrap_fraction" in pair, "Missing paired identification fraction")
                require(0 <= pair["identified_bootstrap_fraction"] <= 1, "Invalid paired identification fraction")
                require("radius_difference_ci_m" in pair, "Missing paired difference interval")
                pair_interval = pair["radius_difference_ci_m"]
                require(pair_interval is None or len(pair_interval) == 2, "Missing paired interval endpoints")
                fused = window(saved, f"fused_{radius}")
                gls = window(saved, f"tdoa_gls_{radius}")
                if fused["radius_m"] is not None and gls["radius_m"] is not None:
                    require(
                        math.isclose(pair["radius_difference_m"], fused["radius_m"] - gls["radius_m"], abs_tol=1e-9),
                        f"Paired point difference disagrees with saved radii in {name}",
                    )
                require(
                    pair["both_false_alarm_bounds_at_most_002"] == (fused["false_alarm_control"] and gls["false_alarm_control"]),
                    f"Paired false-alarm flag disagrees with saved bounds in {name}",
                )
    return conditions


def number(value: float | None, *, unidentified: bool = False) -> str:
    if value is None or not math.isfinite(value):
        return r"\mathrm{unidentified}" if unidentified else r">320"
    # Avoid a signed zero in rounded table cells; the audit CSV retains full precision.
    return f"{0.0 if abs(value) < 0.05 else value:.1f}"


def radius_cell(value: dict) -> str:
    lo, hi = value["radius_ci_m"]
    return rf"${number(value['radius_m'])}\;[{number(lo)},\,{number(hi)}]$"


def difference_cell(pair: dict) -> str:
    value = number(pair["radius_difference_m"], unidentified=True)
    bounds = pair["radius_difference_ci_m"]
    if bounds is None or None in bounds:
        interval = r"\mathrm{unidentified}"
    else:
        lo, hi = bounds
        interval = rf"[{number(lo)},\,{number(hi)}]"
    cell = rf"${value}\;{interval}$"
    if pair["identified_bootstrap_fraction"] < 1:
        cell += rf" (identified {100 * pair['identified_bootstrap_fraction']:.1f}\%)"
    if not pair["both_false_alarm_bounds_at_most_002"]:
        cell += r"$^{\dagger}$"
    return cell


def rate_cell(value: dict) -> str:
    # Percent units keep the calibration table readable at manuscript width.
    point, lo, hi = (100 * value[field][0] for field in ("pd", "pd_ci_lo", "pd_ci_hi"))
    return rf"${point:.2f}\;[{lo:.2f},\,{hi:.2f}]$"


def table(caption: str, label: str, columns: str, header: str, rows: list[str], note: str = "") -> str:
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        rf"\caption{{{caption}}}",
        rf"\label{{{label}}}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{5pt}",
        rf"\begin{{tabular}}{{@{{}}{columns}@{{}}}}",
        r"\toprule",
        header + r"\\",
        r"\midrule",
        *rows,
        r"\bottomrule",
        r"\end{tabular}",
    ]
    if note:
        lines += [r"\par\smallskip", rf"\parbox{{0.98\textwidth}}{{\footnotesize {note}}}"]
    lines += [r"\end{table*}", ""]
    return "\n".join(lines)


def comparison_note(pairs: list[dict]) -> str:
    checks = [p["both_false_alarm_bounds_at_most_002"] for p in pairs]
    note = (
        r"Negative differences favor fusion. The false-alarm check requires both approximate "
        r"upper bounds to be at most 2\%; it does not establish an exact 1\% rate. "
    )
    if all(checks):
        note += "All rows shown pass this check."
    else:
        note += r"$\dagger$ marks a row that fails this check."
    if any(
        p["identified_bootstrap_fraction"] < 1
        or p["radius_difference_ci_m"] is None
        or None in p["radius_difference_ci_m"]
        for p in pairs
    ):
        note += " Unidentified paired intervals and the fraction of identified bootstrap replicates are retained."
    return note


def export_tables(conditions: dict, destination: Path, preamble: str) -> dict:
    primary_rows, primary_pairs = [], []
    for name in PRIMARY_CONDITIONS:
        saved = conditions[name]["own_calibration"]
        for radius in RADII:
            pair = comparison(saved, radius)
            primary_pairs.append(pair)
            label = "Independent" if name == "independent" else r"Persistent ($\tau=5$\,s)"
            primary_rows.append(" & ".join((
                label, str(radius), radius_cell(window(saved, f"fused_{radius}")),
                radius_cell(window(saved, f"tdoa_gls_{radius}")), difference_cell(pair),
            )) + r"\\")
    require(len(primary_rows) == 6, "Expected six primary comparison rows")
    primary = table(
        r"Frozen primary comparisons for 30\,s windows. Each condition uses its own "
        r"thresholds calibrated at a nominal 1\% false-alarm target. Entries give binding "
        r"radii or paired fused-minus-GLS differences, with approximate pointwise 95\% "
        r"environment-cluster bootstrap intervals in brackets. All distances are in metres.",
        "tab:frozen-primary", "lrrrr",
        r"Timing-error model & Module $r_{95}$ & Fused radius & GLS radius & Fused minus GLS",
        primary_rows, comparison_note(primary_pairs),
    )

    stress_rows, stress_pairs = [], []
    for name in CONDITIONS:
        saved = conditions[name]["own_calibration"]
        pair = comparison(saved, 150)
        stress_pairs.append(pair)
        stress_rows.append(" & ".join((
            LABELS[name], radius_cell(window(saved, "fused_150")),
            radius_cell(window(saved, "tdoa_gls_150")), difference_cell(pair),
        )) + r"\\")
    require(len(stress_rows) == 9, "Expected all nine stress comparison rows")
    stress = table(
        r"Frozen comparisons across all nine conditions at a module $r_{95}$ of 150\,m "
        r"and a 30\,s window. Each row uses its own calibration pool and nominal 1\% "
        r"false-alarm target. Brackets give approximate pointwise 95\% environment-cluster "
        r"bootstrap intervals; differences are paired within trials. All distances are in metres.",
        "tab:frozen-stress", "lrrr",
        "Condition & Fused radius & GLS radius & Fused minus GLS",
        stress_rows, comparison_note(stress_pairs),
    )

    calibration_rows = []
    for name in CONDITIONS:
        condition = conditions[name]
        own = condition["own_calibration"]
        base = condition.get("base_calibration", own)
        calibration_rows.append(" & ".join((
            LABELS[name], rate_cell(window(base, "fused_50")), rate_cell(window(own, "fused_50")),
            rate_cell(window(base, "tdoa_gls_50")), rate_cell(window(own, "tdoa_gls_50")),
        )) + r"\\")
    require(len(calibration_rows) == 9, "Expected all nine calibration rows")
    calibration = table(
        r"Held-out honest-test false-alarm rates (\%) at a module $r_{95}$ of 50\,m "
        r"and a 30\,s window; the nominal calibration target is 1\%. Base thresholds "
        r"are transferred from the independent-error base condition. Own thresholds are "
        r"calibrated for the current condition on a separate pool from the honest test. "
        r"Brackets give approximate pointwise 95\% environment-cluster bootstrap intervals "
        r"with a binomial floor, not exact or simultaneous coverage.",
        "tab:mismatch", "lrrrr",
        r"Condition & Fusion: base & Fusion: own & GLS: base & GLS: own",
        calibration_rows,
        "The base and own columns coincide for the independent-error base condition. "
        "Each reported rate uses held-out honest trials; recalibration does not reuse those trials.",
    )
    for filename, content in (
        ("primary_comparisons.tex", primary),
        ("stress_comparisons.tex", stress),
        ("calibration.tex", calibration),
    ):
        (destination / filename).write_text(preamble + content)
    return {"primary_comparisons": len(primary_rows), "stress_comparisons": len(stress_rows), "calibration": len(calibration_rows)}


def export_figure(conditions: dict, destination: Path, generated: Path) -> int:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FixedLocator, NullLocator, ScalarFormatter
    import numpy as np

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 9,
        "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#444444", "axes.labelcolor": "#222222",
        "text.color": "#222222", "xtick.color": "#444444", "ytick.color": "#444444",
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
    })
    fig, axes = plt.subplots(2, 3, figsize=(8.8, 5.4), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.07, right=0.975, bottom=0.125, top=0.855, hspace=0.35, wspace=0.17)
    points = []
    for row, name in enumerate(PRIMARY_CONDITIONS):
        saved = conditions[name]["own_calibration"]
        separations = np.asarray(saved["seps_m"])
        for col, radius in enumerate(RADII):
            ax = axes[row, col]
            for prefix, label, color, marker, linestyle in METHODS:
                detector = f"{prefix}_{radius}"
                value = window(saved, detector)
                ax.fill_between(separations, value["pd_ci_lo"], value["pd_ci_hi"], color=color, alpha=0.14, linewidth=0)
                line, = ax.plot(separations, value["pd"], color=color, marker=marker, linestyle=linestyle,
                                linewidth=1.6, markersize=3.6, markeredgewidth=0.6,
                                markerfacecolor="white", label=label, zorder=3)
                np.testing.assert_array_equal(line.get_xdata(), saved["seps_m"])
                np.testing.assert_array_equal(line.get_ydata(), value["pd"])
                for index, separation in enumerate(saved["seps_m"]):
                    points.append({
                        "condition": name, "module_r95_m": radius, "window_s": int(WINDOW),
                        "calibration": "own", "detector": detector, "separation_m": separation,
                        "pd": value["pd"][index], "pd_ci_lo": value["pd_ci_lo"][index],
                        "pd_ci_hi": value["pd_ci_hi"][index], "n": value["n"][index],
                    })
            ax.axhline(saved["target_pd"], color="#555555", linestyle=(0, (2, 2)), linewidth=0.9, zorder=2)
            ax.set_xscale("asinh", linear_width=5, base=2)
            ax.set_xlim(0, 320)
            ax.set_ylim(0, 1.04)
            ax.xaxis.set_major_locator(FixedLocator(SEPARATIONS))
            ax.xaxis.set_major_formatter(ScalarFormatter())
            ax.xaxis.set_minor_locator(NullLocator())
            ax.set_yticks([0, 0.25, 0.5, 0.75, 0.9, 1])
            ax.set_yticklabels(["0", "0.25", "0.50", "0.75", "0.90", "1.00"])
            ax.tick_params(axis="x", labelbottom=True, length=3)
            ax.tick_params(axis="y", length=3)
            ax.grid(axis="y", color="#D9D9D9", linewidth=0.5, zorder=0)
            error_label = "Independent" if row == 0 else r"Persistent ($\tau=5$ s)"
            panel = chr(ord("a") + row * 3 + col)
            ax.set_title(rf"({panel}) {error_label}; $r_{{95}}={radius}$ m", pad=8)
            if col == 0:
                ax.set_ylabel("Detection probability")
    handles = [
        Line2D([0], [0], color=color, marker=marker, linestyle=style, linewidth=1.6,
               markersize=4, markerfacecolor="white", label=label)
        for _, label, color, marker, style in METHODS
    ]
    handles.append(Line2D([0], [0], color="#555555", linestyle=(0, (2, 2)), linewidth=0.9, label="0.90 target"))
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.53, 0.998), ncol=4,
               frameon=False, fontsize=8.5, handlelength=2.6, columnspacing=1.2)
    fig.text(0.53, 0.922, "30 s windows; own calibration; shaded bands: approximate pointwise 95% intervals",
             ha="center", fontsize=8.5)
    fig.supxlabel("Carrier separation (m; asinh scale, linear width 5 m)", y=0.026, fontsize=9)
    require(len(points) == 144, "Expected 144 plotted estimates across six panels")
    fig.savefig(destination / "frozen_primary.pdf", metadata={"Creator": "Frozen manuscript export", "CreationDate": None, "ModDate": None})
    fig.savefig(destination / "frozen_primary.png", dpi=300, metadata={"Software": "Frozen manuscript export"})
    plt.close(fig)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(points[0]))
    writer.writeheader()
    writer.writerows(points)
    (generated / "frozen_primary_points.csv").write_text(buffer.getvalue())
    return len(points)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=ROOT / "results/frozen-production/summary.json")
    parser.add_argument(
        "--out", "--manuscript", dest="out", type=Path,
        default=ROOT / "reproduced/exports",
        help="Directory for generated tables, plot data, and figures.",
    )
    args = parser.parse_args()
    source = args.summary.resolve()
    payload = source.read_bytes()
    summary = json.loads(payload)
    conditions = validate(summary)
    source_hash = hashlib.sha256(payload).hexdigest()
    generated = args.out.resolve() / "generated"
    figures = args.out.resolve() / "figures"
    generated.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    preamble = (
        "% Generated by scripts/export_manuscript_results.py; do not edit by hand.\n"
        f"% Frozen production summary SHA-256: {source_hash}\n"
        f"% Frozen run manifest SHA-256: {summary['manifest']}\n"
    )
    counts = export_tables(conditions, generated, preamble)
    # Font discovery and plotting caches stay beside the outputs and are removed.
    with tempfile.TemporaryDirectory(prefix=".export-cache-", dir=generated) as cache:
        os.environ["MPLCONFIGDIR"] = str(Path(cache) / "matplotlib")
        os.environ["XDG_CACHE_HOME"] = str(Path(cache) / "xdg")
        os.environ["TMPDIR"] = cache
        tempfile.tempdir = cache
        points = export_figure(conditions, figures, generated)
        tempfile.tempdir = None
    receipt = {
        "source": str(source.relative_to(ROOT) if source.is_relative_to(ROOT) else source),
        "source_sha256": source_hash,
        "manifest_sha256": summary["manifest"],
        "purpose": summary["purpose"],
        "condition_count": len(conditions),
        "table_rows": counts,
        "plotted_estimates": points,
        "interval_method": conditions["independent"]["own_calibration"]["interval_method"],
        "radius_interval_method": conditions["independent"]["own_calibration"]["radius_interval_method"],
        "n_boot": conditions["independent"]["own_calibration"]["n_boot"],
        "nominal_false_alarm_target": 0.01,
        "detection_target": 0.9,
        "regeneration_command": shlex.join(["python3", "scripts/export_manuscript_results.py", *sys.argv[1:]]),
    }
    (generated / "export_manifest.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    require(source.read_bytes() == payload, "The frozen summary changed during export")
    print(f"Validated {len(conditions)} production conditions; exported table rows {counts}; plotted {points} saved estimates.")
    print(f"Summary SHA-256: {source_hash}")
    print(f"Tables and audit files: {generated}")
    print(f"Figure: {figures / 'frozen_primary.pdf'} (.png also written)")


if __name__ == "__main__":
    main()
