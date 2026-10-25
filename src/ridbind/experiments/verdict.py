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
    ap.add_argument("--factor", type=float, default=2.0)
    args = ap.parse_args(argv)
    path = Path(args.summary)
    summary = json.loads(path.read_text())
    spec = json.loads((path.parent / "config.json").read_text())["spec"]
    v = verdict(summary, args.window_s, args.factor)
    base = sim_config_from_dict(spec.get("base", {}))
    md = to_markdown(v, base.rho_los, base.rho_nlos)
    (path.parent / "verdict.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
