"""E2: smallest decoy separation detected at the target P_D, per detector and window."""
from __future__ import annotations

import argparse
import dataclasses

import numpy as np

from ridbind.config import load_yaml
from ridbind.experiments.common import base_and_attack, null_attack, rates, thresholds
from ridbind.experiments.engine import DETECTORS, Run, simulate, trial_envs
from ridbind.experiments.io import make_run_dir, write_json


def binding_radius(seps, pd, target: float) -> float:
    """First separation where P_D reaches target, interpolated in log separation.

    Returns inf if the target is never reached and seps[0] if it is reached at once.
    """
    seps, pd = np.asarray(seps, float), np.asarray(pd, float)
    hit = np.nonzero(pd >= target)[0]
    if len(hit) == 0:
        return float("inf")
    i = hit[0]
    if i == 0:
        return float(seps[0])
    s0, s1, p0, p1 = seps[i - 1], seps[i], pd[i - 1], pd[i]
    f = (target - p0) / (p1 - p0)
    if s0 <= 0:
        return float(s0 + f * (s1 - s0))
    return float(np.exp(np.log(s0) + f * (np.log(s1) - np.log(s0))))


def evaluate_config(cfg, attack, spec: dict, workers: int) -> dict:
    seps, windows = spec["seps_m"], spec["windows_s"]
    runs = [Run("null", null_attack(attack), spec["n_null"], 0)]
    runs += [Run(f"sep_{s}", attack.replace(sep_m=float(s)), spec["n_alt"], i + 1) for i, s in enumerate(seps)]
    res = simulate(cfg, runs, spec["n_env"], spec["seed"], workers)
    thr = thresholds(res["null"], cfg, windows, spec["p_fa"], spec.get("n_min", 2000))
    env_null, env_alt = trial_envs(spec["n_null"], spec["n_env"]), trial_envs(spec["n_alt"], spec["n_env"])
    # Null and attack runs share environments, so the bootstrap resamples them jointly.
    per_sep = {
        s: rates(res[f"sep_{s}"], cfg, windows, thr, null_series=res["null"], env_null=env_null, env_test=env_alt, paired=True, p_fa=spec["p_fa"])
        for s in seps
    }
    out = {}
    for d in DETECTORS:
        det = {"threshold": thr[d], "windows": []}
        for i, w in enumerate(windows):
            pd = [per_sep[s][d][i]["rate"] for s in seps]
            lo = [per_sep[s][d][i]["ci"][0] for s in seps]
            hi = [per_sep[s][d][i]["ci"][1] for s in seps]
            det["windows"].append(
                {
                    "window_s": w,
                    "pd": pd,
                    "pd_ci_lo": lo,
                    "pd_ci_hi": hi,
                    "radius_m": binding_radius(seps, pd, spec["target_pd"]),
                    # Upper P_D bound gives the optimistic (small) radius.
                    "radius_ci_m": [binding_radius(seps, hi, spec["target_pd"]), binding_radius(seps, lo, spec["target_pd"])],
                }
            )
        out[d] = det
    return out


def sweep_points(base, sweep: dict):
    """The base config, then one-at-a-time changes along each sweep axis."""
    pts = [("base", None, base)]
    for axis, values in sweep.items():
        for v in values:
            if getattr(base, axis) != v:
                pts.append((axis, v, base.replace(**{axis: v})))
    return pts


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config")
    ap.add_argument("--out", default="results/e2")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args(argv)
    spec = load_yaml(args.config)
    base, attack = base_and_attack(spec)
    out_dir = make_run_dir(args.out, "e2", spec)
    entries = []
    for axis, value, cfg in sweep_points(base, spec.get("sweep", {})):
        r = evaluate_config(cfg, attack, spec, args.workers)
        entries.append({"axis": axis, "value": value, "cfg": dataclasses.asdict(cfg), "results": r})
        radii = {d: r[d]["windows"][-1]["radius_m"] for d in DETECTORS}
        print(f"{axis}={value}: radius at {spec['windows_s'][-1]} s {radii}", flush=True)
        write_json(out_dir / "summary.json", {"seps_m": spec["seps_m"], "windows_s": spec["windows_s"], "entries": entries})
    print(f"wrote {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
