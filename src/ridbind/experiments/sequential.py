"""E3: time to decision with a CUSUM on standardized per-bin detector series."""
from __future__ import annotations

import argparse

import numpy as np

from ridbind.config import attack_config_from_dict, load_yaml
from ridbind.experiments.common import base_and_attack, null_attack
from ridbind.experiments.engine import Run, detector_names, simulate
from ridbind.experiments.io import make_run_dir, write_json


def cusum_paths(series: np.ndarray, mu0: float, sd0: float, drift: float) -> np.ndarray:
    """S_b = max(0, S_{b-1} + (x_b - mu0)/sd0 - drift); a missing bin leaves S unchanged."""
    z = (series - mu0) / sd0 - drift
    s = np.zeros_like(series)
    prev = np.zeros(series.shape[0])
    for b in range(series.shape[1]):
        step = np.where(np.isnan(z[:, b]), 0.0, z[:, b])
        prev = np.where(np.isnan(z[:, b]), prev, np.maximum(0.0, prev + step))
        s[:, b] = prev
    return s


def first_alarm_s(paths: np.ndarray, h: float, bin_s: float) -> np.ndarray:
    hit = paths > h
    t = (np.argmax(hit, axis=1) + 1) * bin_s
    return np.where(hit.any(axis=1), t, np.inf)


def evaluate(spec: dict, workers: int) -> dict:
    base, attack = base_and_attack(spec)
    attacks = [(a["name"], attack_config_from_dict(a["attack"])) for a in spec["attacks"]]
    runs = [Run("null_fit", null_attack(attack), spec["n_null"] // 2, 0), Run("null_cal", null_attack(attack), spec["n_null"] // 2, 1)]
    runs += [Run(name, a, spec["n_alt"], i + 2) for i, (name, a) in enumerate(attacks)]
    res = simulate(base, runs, spec["n_env"], spec["seed"], workers)
    out = {}
    for d in detector_names(base):
        fit = res["null_fit"][d]
        mu0, sd0 = float(np.nanmean(fit)), float(np.nanstd(fit))
        cal = cusum_paths(res["null_cal"][d], mu0, sd0, spec["drift"])
        h = float(np.quantile(cal.max(axis=1), 1.0 - spec["p_fa"], method="higher"))
        det = {"mu0": mu0, "sd0": sd0, "h": h, "attacks": {}}
        for name, _ in attacks:
            ttd = first_alarm_s(cusum_paths(res[name][d], mu0, sd0, spec["drift"]), h, base.bin_s)
            found = np.isfinite(ttd)
            det["attacks"][name] = {
                "frac_detected": float(found.mean()),
                "median_ttd_s": float(np.median(ttd)) if found.mean() >= 0.5 else None,
                "median_ttd_detected_s": float(np.median(ttd[found])) if found.any() else None,
            }
        out[d] = det
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config")
    ap.add_argument("--out", default="results/e3")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args(argv)
    spec = load_yaml(args.config)
    out_dir = make_run_dir(args.out, "e3", spec)
    r = evaluate(spec, args.workers)
    write_json(out_dir / "summary.json", r)
    for d in detector_names(base):
        print(d, {k: v["frac_detected"] for k, v in r[d]["attacks"].items()})
    print(f"wrote {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
