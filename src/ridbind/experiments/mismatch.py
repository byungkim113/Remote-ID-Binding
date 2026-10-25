"""E1/E4: calibrate on the base config, then measure P_FA and P_D when the world differs."""
from __future__ import annotations

import argparse

from ridbind.config import load_yaml
from ridbind.experiments.common import base_and_attack, null_attack, rates, thresholds
from ridbind.experiments.engine import Run, simulate
from ridbind.experiments.io import make_run_dir, write_json


def _runs(attack, spec):
    runs = [Run("null", null_attack(attack), spec["n_null"], 0)]
    runs += [Run(f"sep_{s}", attack.replace(sep_m=float(s)), spec["n_alt"], i + 1) for i, s in enumerate(spec.get("seps_m", []))]
    return runs


def evaluate(spec: dict, workers: int) -> dict:
    base, attack = base_and_attack(spec)
    windows, n_min = spec["windows_s"], spec.get("n_min", 2000)
    calib = simulate(base, [Run("null", null_attack(attack), spec["n_null"], 0)], spec["n_env"], spec["seed"], workers)
    thr = thresholds(calib["null"], base, windows, spec["p_fa"], n_min)
    tests = []
    for k, test in enumerate(spec["tests"]):
        cfg = base.replace(**test.get("overrides", {}))
        # A different seed gives fresh environments and flights for every test.
        res = simulate(cfg, _runs(attack, spec), spec["n_env"], spec["seed"] + 1000 * (k + 1), workers)
        own_thr = thresholds(res["null"], cfg, windows, spec["p_fa"], n_min)
        entry = {"name": test["name"], "overrides": test.get("overrides", {}), "p_fa": rates(res["null"], cfg, windows, thr)}
        entry["pd_calibrated_on_base"] = {s: rates(res[f"sep_{s}"], cfg, windows, thr) for s in spec.get("seps_m", [])}
        entry["pd_calibrated_on_test"] = {s: rates(res[f"sep_{s}"], cfg, windows, own_thr) for s in spec.get("seps_m", [])}
        tests.append(entry)
        print(entry["name"], {d: [round(x["rate"], 4) for x in v] for d, v in entry["p_fa"].items()}, flush=True)
    return {"thresholds": thr, "tests": tests}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config")
    ap.add_argument("--out", default="results/mismatch")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args(argv)
    spec = load_yaml(args.config)
    out_dir = make_run_dir(args.out, spec.get("name", "mismatch"), spec)
    write_json(out_dir / "summary.json", evaluate(spec, args.workers))
    print(f"wrote {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
