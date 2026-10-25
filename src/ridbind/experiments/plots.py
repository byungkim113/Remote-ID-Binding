"""Figures from E2 summaries: P_D vs separation, and binding radius along a sweep axis."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, NullLocator, ScalarFormatter  # noqa: E402

# Categorical slots 1-6 of the dataviz reference palette, validated for CVD
# separation. Aqua, yellow, and magenta are below 3:1 contrast, so every line
# also gets a direct label and a distinct marker.
STYLE = {
    "proposed": {"color": "#2a78d6", "marker": "o", "label": "Cross-receiver consistency (P3)"},
    "baseline": {"color": "#eb6834", "marker": "s", "label": "Localize-then-compare (model)"},
    "oracle": {"color": "#1baf7a", "marker": "^", "label": "Map oracle (true radio map, no timing)"},
    "joint": {"color": "#eda100", "marker": "D", "label": "Joint path test (learned maps)"},
    "map_localize": {"color": "#e87ba4", "marker": "v", "label": "Localize-then-compare (learned maps)"},
    "claim_check": {"color": "#008300", "marker": "P", "label": "Claim check (learned maps)"},
    "hybrid": {"color": "#4a3aa7", "marker": "X", "ls": "--", "label": "Hybrid: TDOA airframe track + learned map"},
    # Ninth entity: the palette has eight hues, so the fused test shares the hybrid's
    # violet and is told apart by line style and marker (composite encoding).
    "fused_50": {"color": "#4a3aa7", "marker": "h", "ls": "-", "label": "Fused: hybrid + module timing (r95 50 m)"},
    "tdoa_only_50": {"color": "#e34948", "marker": "*", "label": "Pure timing (module fix r95 50 m)"},
}
# Hybrid summaries carry ten detectors; figures show the six the comparison needs
# (palette subset validated), the rest stay in the tables.
HYBRID_FIGURE = ("proposed", "oracle", "joint", "hybrid", "tdoa_only_50", "claim_check")


FUSED_FIGURE = ("proposed", "oracle", "joint", "hybrid", "tdoa_only_50", "fused_50")


def shown(results: dict) -> list[str]:
    keys = FUSED_FIGURE if "fused_50" in results else HYBRID_FIGURE if "hybrid" in results else tuple(STYLE)
    return [d for d in keys if d in results]
INK, MUTED, GRID = "#1f1f1e", "#6b6a64", "#e4e3dd"
# Vertical label offsets (points) so direct labels of coinciding lines stay readable.
LABEL_DY = {"proposed": 9, "baseline": 0, "oracle": -9, "joint": 18, "map_localize": -18, "claim_check": -27}
# Beyond four series, direct labels collide; the legend and markers carry identity.
MAX_DIRECT_LABELS = 4


def _axes_style(ax):
    ax.grid(True, color=GRID, linewidth=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelcolor=INK)


def plot_pd_curves(summary: dict, entry: int, target_pd: float, out: Path) -> None:
    seps, windows = summary["seps_m"], summary["windows_s"]
    res = summary["entries"][entry]["results"]
    fig, axes = plt.subplots(1, len(windows), figsize=(4.2 * len(windows), 3.6), sharey=True)
    for ax, (wi, w) in zip(axes, enumerate(windows)):
        for d in shown(res):
            st = STYLE[d]
            r = res[d]["windows"][wi]
            ax.fill_between(seps, r["pd_ci_lo"], r["pd_ci_hi"], color=st["color"], alpha=0.12, linewidth=0)
            ax.plot(seps, r["pd"], color=st["color"], marker=st["marker"], markersize=6, linewidth=1.5, linestyle=st.get("ls", "-"))
            if len(shown(res)) <= MAX_DIRECT_LABELS:
                ax.annotate(d, (seps[-1], r["pd"][-1]), xytext=(4, LABEL_DY[d]), textcoords="offset points", color=INK, fontsize=8, va="center")
        ax.axhline(target_pd, color=MUTED, linestyle="--", linewidth=0.8)
        ax.set_xscale("symlog", linthresh=2)
        ax.set_xlim(0, max(seps) * 1.05)
        ax.xaxis.set_major_locator(FixedLocator(seps))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.set_ylim(0, 1.02)
        ax.set_title(f"T = {w:g} s", color=INK, fontsize=10)
        ax.set_xlabel("Module carrier separation d (m)", color=INK)
        _axes_style(ax)
    axes[0].set_ylabel("Detection rate P_D", color=INK)
    handles = [plt.Line2D([], [], color=STYLE[d]["color"], marker=STYLE[d]["marker"], linestyle=STYLE[d].get("ls", "-"), label=STYLE[d]["label"]) for d in shown(res)]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.08 if len(handles) <= 3 else 0.14, 1, 1))
    fig.savefig(out, dpi=200)
    plt.close(fig)


def plot_radius_sweep(summary: dict, axis: str, window_s: float, out: Path) -> None:
    wi = summary["windows_s"].index(window_s)
    cap = max(summary["seps_m"])
    # The base point sits on every sweep line.
    pts = [e for e in summary["entries"] if e["axis"] in (axis, "base")]
    keep = shown(pts[0]["results"])
    wide = len(keep) > MAX_DIRECT_LABELS
    fig, ax = plt.subplots(figsize=(7.6 if wide else 4.8, 3.6))
    for k, d in enumerate(keep):
        st = STYLE[d]
        xs, ys, unreached = [], [], []
        for e in pts:
            r = e["results"][d]["windows"][wi]["radius_m"]
            xs.append(e["cfg"][axis])
            # Unreached radii sit above the largest tested separation, staggered per
            # detector so coinciding hollow markers stay visible.
            ys.append(r if math.isfinite(r) else cap * (1.1 + 0.1 * k))
            unreached.append(not math.isfinite(r))
        order = sorted(range(len(xs)), key=lambda i: xs[i])
        xs, ys, unreached = [xs[i] for i in order], [ys[i] for i in order], [unreached[i] for i in order]
        ax.plot(xs, ys, color=st["color"], linewidth=1.5, linestyle=st.get("ls", "-"))
        for x, y, u in zip(xs, ys, unreached):
            ax.plot(x, y, marker=st["marker"], markersize=7, color=st["color"], markerfacecolor="white" if u else st["color"])
        if not wide:
            ax.annotate(d, (xs[-1], ys[-1]), xytext=(4, LABEL_DY[d]), textcoords="offset points", color=INK, fontsize=8, va="center")
    ax.axhline(cap, color=MUTED, linestyle=":", linewidth=0.8)
    if wide:
        ax.legend(
            handles=[plt.Line2D([], [], color=STYLE[d]["color"], marker=STYLE[d]["marker"], linestyle=STYLE[d].get("ls", "-"), label=STYLE[d]["label"]) for d in keep],
            fontsize=7, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0),
        )
    ax.set_yscale("log")
    if axis == "map_n_train":
        ax.set_xscale("log")  # training volume spans 10-1000 flights
        ax.xaxis.set_major_locator(FixedLocator(sorted({e["cfg"][axis] for e in pts})))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.set_minor_formatter(ScalarFormatter())
    ax.set_xlabel(axis, color=INK)
    ax.set_ylabel(f"Binding radius at T = {window_s:g} s (m)", color=INK)
    ax.set_title(f"Hollow marker above dotted line: P_D target not reached by {cap:g} m", color=MUTED, fontsize=8)
    _axes_style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("summary")
    ap.add_argument("--target-pd", type=float, default=0.9)
    ap.add_argument("--window-s", type=float, default=30.0)
    args = ap.parse_args(argv)
    path = Path(args.summary)
    summary = json.loads(path.read_text())
    fig_dir = path.parent / "figures"
    fig_dir.mkdir(exist_ok=True)
    plot_pd_curves(summary, 0, args.target_pd, fig_dir / "pd_vs_separation_base.png")
    for axis in sorted({e["axis"] for e in summary["entries"]} - {"base"}):
        plot_radius_sweep(summary, axis, args.window_s, fig_dir / f"radius_vs_{axis}.png")
    print(f"wrote figures to {fig_dir}")


if __name__ == "__main__":
    main()
