"""Kill criterion: proposed binding radius must be at least `factor` times smaller than the baseline's."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from ridbind.config import sim_config_from_dict


def ratio_check(r_proposed: float, r_baseline: float, factor: float) -> tuple[float, bool]:
    if not math.isfinite(r_proposed):
        return (float("nan"), False)  # the proposed test never reached the target P_D
    if r_proposed == 0:
        return (float("inf"), r_baseline > 0)
    ratio = r_baseline / r_proposed
    return (ratio, ratio >= factor)


def verdict(summary: dict, window_s: float, factor: float) -> dict:
    wi = summary["windows_s"].index(window_s)
    rows = []
    for e in summary["entries"]:
        if e["axis"] not in ("base", "rho_los"):
            continue
        rp = e["results"]["proposed"]["windows"][wi]["radius_m"]
        rb = e["results"]["baseline"]["windows"][wi]["radius_m"]
        ratio, ok = ratio_check(rp, rb, factor)
        rows.append({"rho_los": e["cfg"]["rho_los"], "base": e["axis"] == "base", "r_proposed": rp, "r_baseline": rb, "ratio": ratio, "pass": ok})
    rows.sort(key=lambda r: r["rho_los"])
    base = next(r for r in rows if r["base"])
    # Break-even: the lowest swept rho_los from which the criterion holds at every higher value.
    break_even = None
    for i, r in enumerate(rows):
        if all(x["pass"] for x in rows[i:]):
            break_even = r["rho_los"]
            break
    return {"window_s": window_s, "factor": factor, "pass": base["pass"], "break_even_rho_los": break_even, "rows": rows}


def map_verdict(summary: dict, window_s: float, r_max: float, oracle_factor: float) -> dict:
    """Pivot kill criterion (radio-map spec §5), evaluated at the base config."""
    wi = summary["windows_s"].index(window_s)
    base = next(e for e in summary["entries"] if e["axis"] == "base")
    r = {d: base["results"][d]["windows"][wi]["radius_m"] for d in ("joint", "oracle", "map_localize")}
    checks = {
        "radius_le_max": r["joint"] <= r_max,
        "within_oracle_factor": r["joint"] <= oracle_factor * r["oracle"],
        "beats_map_localize": r["joint"] < r["map_localize"],
    }
    used = {k: base["cfg"].get(k) for k in ("map_n_train", "map_claim_r95_m", "map_poison_frac")}
    return {"window_s": window_s, "r_max": r_max, "oracle_factor": oracle_factor, "config": used, "radii": r, "checks": checks, "pass": all(checks.values())}


def map_markdown(v: dict) -> str:
    head = "PASS" if v["pass"] else "FAIL"
    r = v["radii"]
    lines = [
        f"# Radio-map kill-criterion verdict: {head}",
        "",
        f"At T = {v['window_s']} s, base config {v['config']} (spec §5 requires map_n_train 300, map_claim_r95_m 30, map_poison_frac 0):",
        "",
        "| condition | value | pass |",
        "|---|---|---|",
        f"| joint radius ≤ {v['r_max']:g} m | {r['joint']:.1f} m | {v['checks']['radius_le_max']} |",
        f"| joint ≤ {v['oracle_factor']:g}× oracle ({r['oracle']:.1f} m) | {r['joint']:.1f} m | {v['checks']['within_oracle_factor']} |",
        f"| joint < learned-map localize-then-compare ({r['map_localize']:.1f} m) | {r['joint']:.1f} m | {v['checks']['beats_map_localize']} |",
    ]
    if not v["pass"]:
        lines += ["", "Per spec: retire RSSI binding; next spec is timing-based binding with synchronized receivers."]
    return "\n".join(lines) + "\n"


def hybrid_verdict(summary: dict, window_s: float, r_max: float, oracle_factor: float) -> dict:
    """Hybrid kill criterion (hybrid spec §5), evaluated at the base config."""
    wi = summary["windows_s"].index(window_s)
    base = next(e for e in summary["entries"] if e["axis"] == "base")
    r = {d: base["results"][d]["windows"][wi]["radius_m"] for d in ("hybrid", "oracle", "joint", "tdoa_only_50")}
    checks = {
        "radius_le_max": r["hybrid"] <= r_max,
        "within_oracle_factor": r["hybrid"] <= oracle_factor * r["oracle"],
        "beats_joint_and_tdoa": r["hybrid"] < r["joint"] and r["hybrid"] < r["tdoa_only_50"],
    }
    used = {k: base["cfg"].get(k) for k in ("map_n_train", "hyb_label_source", "hyb_track_r95_m", "map_poison_frac")}
    return {"window_s": window_s, "r_max": r_max, "oracle_factor": oracle_factor, "config": used, "radii": r, "checks": checks, "pass": all(checks.values())}


def hybrid_markdown(v: dict) -> str:
    head = "PASS" if v["pass"] else "FAIL"
    r, c = v["radii"], v["checks"]
    lines = [
        f"# Hybrid kill-criterion verdict: {head}",
        "",
        f"At T = {v['window_s']} s, base config {v['config']} (spec §5 base: map_n_train 300, labels tdoa, track r95 10 m, no poisoning):",
        "",
        "| condition | value | pass |",
        "|---|---|---|",
        f"| hybrid radius ≤ {v['r_max']:g} m | {r['hybrid']:.1f} m | {c['radius_le_max']} |",
        f"| hybrid ≤ {v['oracle_factor']:g}× oracle ({r['oracle']:.1f} m) | {r['hybrid']:.1f} m | {c['within_oracle_factor']} |",
        f"| hybrid < joint ({r['joint']:.1f} m) and < tdoa_only_50 ({r['tdoa_only_50']:.1f} m) | {r['hybrid']:.1f} m | {c['beats_joint_and_tdoa']} |",
    ]
    if not v["pass"]:
        lines += ["", "Per spec: retire RSSI-map binding and write up the results as they stand."]
    return "\n".join(lines) + "\n"


def _fused_point(res: dict, wi: int, r_max: float, oracle_factor: float) -> dict:
    rad = lambda d: res[d]["windows"][wi]["radius_m"]  # noqa: E731
    checks = {
        "radius_le_max": rad("fused_50") <= r_max,
        "within_oracle_factor": rad("fused_50") <= oracle_factor * rad("oracle"),
        "strictly_better_50": rad("fused_50") < min(rad("hybrid"), rad("tdoa_only_50")),
    }
    for r in (15, 50, 150):
        bound = 1.10 * min(rad("hybrid"), rad(f"tdoa_only_{r}"))
        checks[f"never_worse_{r}"] = rad(f"fused_{r}") <= bound
    radii = {d: rad(d) for d in res if d.startswith(("fused_", "tdoa_only_")) or d in ("hybrid", "oracle")}
    return {"checks": checks, "radii": radii, "pass": all(checks.values())}


def fused_verdict(summary: dict, window_s: float, r_max: float, oracle_factor: float) -> dict:
    """Fused kill criterion (fused spec §4): gating on the base point (F1) and the tau = 5 s point (F2)."""
    wi = summary["windows_s"].index(window_s)
    base = next(e for e in summary["entries"] if e["axis"] == "base")
    corr = next(e for e in summary["entries"] if e["axis"] == "hyb_tdoa_tau_s" and e["value"] == 5.0)
    points = {"base": _fused_point(base["results"], wi, r_max, oracle_factor), "tau_5s": _fused_point(corr["results"], wi, r_max, oracle_factor)}
    return {"window_s": window_s, "r_max": r_max, "oracle_factor": oracle_factor, "points": points, "pass": all(p["pass"] for p in points.values())}


def fused_markdown(v: dict) -> str:
    lines = [f"# Fused kill-criterion verdict: {'PASS' if v['pass'] else 'FAIL'}", "", f"T = {v['window_s']} s; gating points F1 (independent TDOA errors) and F2 (AR(1), tau 5 s).", ""]
    for name, p in v["points"].items():
        lines += [f"## {name}: {'PASS' if p['pass'] else 'FAIL'}", "", "| check | pass |", "|---|---|"]
        lines += [f"| {k} | {ok} |" for k, ok in p["checks"].items()]
        lines += ["", "| detector | radius (m) |", "|---|---|"] + [f"| {d} | {r:.1f} |" for d, r in sorted(p["radii"].items())] + [""]
    if not v["pass"]:
        lines += ["Per spec: use the better single tool for the measured timing accuracy; write up as is."]
    return "\n".join(lines) + "\n"


def to_markdown(v: dict, rho_los: float, rho_nlos: float) -> str:
    head = "PASS" if v["pass"] else "FAIL"
    lines = [
        f"# Kill-criterion verdict: {head}",
        "",
        f"Criterion: at the literature-based rho_los = {rho_los}, rho_nlos = {rho_nlos}, the proposed binding radius "
        f"must be at least {v['factor']}x smaller than localize-then-compare, at T = {v['window_s']} s.",
        "",
        f"Break-even rho_los (criterion holds from here upward): {v['break_even_rho_los']}",
        "",
        "| rho_los | proposed radius (m) | baseline radius (m) | ratio | pass |",
        "|---|---|---|---|---|",
    ]
    for r in v["rows"]:
        name = f"{r['rho_los']} (base)" if r["base"] else f"{r['rho_los']}"
        lines.append(f"| {name} | {r['r_proposed']:.1f} | {r['r_baseline']:.1f} | {r['ratio']:.2f} | {r['pass']} |")
    if not v["pass"]:
        lines += ["", "Pivot per spec: same-band emitter pairs, or TDOA with synchronized receivers. Do not tune the detector to pass."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("summary", help="results/e2/<run>/summary.json")
    ap.add_argument("--window-s", type=float, default=30.0)
    ap.add_argument("--factor", type=float, default=None, help="radius ratio bar; default 2.0, or 1.5 in hybrid mode (hybrid spec §5)")
    ap.add_argument("--mode", choices=("binding", "map", "hybrid", "fused"), default="binding")
    ap.add_argument("--r-max", type=float, default=100.0, help="map mode: radius bar in metres")
    args = ap.parse_args(argv)
    if args.factor is None:
        args.factor = 1.5 if args.mode in ("hybrid", "fused") else 2.0
    path = Path(args.summary)
    summary = json.loads(path.read_text())
    if args.mode == "fused":
        md = fused_markdown(fused_verdict(summary, args.window_s, args.r_max, args.factor))
        (path.parent / "verdict_fused.md").write_text(md)
        print(md)
        return
    if args.mode == "hybrid":
        md = hybrid_markdown(hybrid_verdict(summary, args.window_s, args.r_max, args.factor))
        (path.parent / "verdict_hybrid.md").write_text(md)
        print(md)
        return
    if args.mode == "map":
        md = map_markdown(map_verdict(summary, args.window_s, args.r_max, args.factor))
        (path.parent / "verdict_map.md").write_text(md)
        print(md)
        return
    spec = json.loads((path.parent / "config.json").read_text())["spec"]
    v = verdict(summary, args.window_s, args.factor)
    base = sim_config_from_dict(spec.get("base", {}))
    md = to_markdown(v, base.rho_los, base.rho_nlos)
    (path.parent / "verdict.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
