"""Freeze, execute, and replay a disjoint-environment carrier-binding evaluation."""
from __future__ import annotations

import argparse
import dataclasses
import json
from pathlib import Path
import re
import time

import numpy as np

from ridbind.config import attack_config_from_dict, load_yaml, sim_config_from_dict
from ridbind.experiments.common import null_attack
from ridbind.experiments.engine import Run, simulate, trial_envs, window_stats
from ridbind.experiments.frozen_analysis import summarize_condition
from ridbind.experiments.frozen_io import freeze_manifest, read_archive, write_archive, write_json_atomic

SCORE_NAMES = [f"{method}_{r}" for r in (15, 50, 150)
               for method in ("fused", "tdoa_only", "tdoa_gls")]
PROTOCOL_KEYS = {"purpose", "seed", "bootstrap_seed", "n_boot", "base", "attack", "conditions",
                 "windows_s", "seps_m", "p_fa", "target_pd", "n_cal", "n_honest", "n_alt", "n_env", "n_min"}


def resolve_protocol(spec: dict) -> dict:
    if not isinstance(spec, dict) or set(spec) != PROTOCOL_KEYS:
        raise ValueError(f"protocol keys must be {sorted(PROTOCOL_KEYS)}")
    p = json.loads(json.dumps(spec, allow_nan=False))
    if p["purpose"] not in ("smoke", "production"):
        raise ValueError("purpose must be smoke or production")
    for k in ("seed", "bootstrap_seed", "n_boot", "n_cal", "n_honest", "n_alt", "n_env", "n_min"):
        if type(p[k]) is not int or p[k] < (0 if k.endswith("seed") else 1):
            raise ValueError(f"invalid {k}")
    if p["seed"] >= 9_000_000_000_000 or p["n_env"] >= 1_000_000 or p["n_boot"] < 2:
        raise ValueError("invalid seed, environment, or bootstrap range")
    if p["n_cal"] < max(p["n_min"], p["n_env"]) or p["n_honest"] < p["n_env"]:
        raise ValueError("too few calibration or honest trials")
    if not 0 < p["p_fa"] < 1 or not 0 < p["target_pd"] < 1:
        raise ValueError("invalid probability")
    cfg = sim_config_from_dict({**p["base"], "timing_gls_enabled": True})
    if not cfg.hyb_enabled or cfg.map_n_train <= 0:
        raise ValueError("frozen comparison requires the hybrid and learned-map detectors")
    attack = attack_config_from_dict(p["attack"])
    if attack.kind != "follower" or attack.lag_s != 0 or attack.jitter_m != 0:
        raise ValueError("this protocol evaluates constant-offset follower attacks")
    for name in ("windows_s", "seps_m"):
        values = p[name]
        if not values or any(not np.isfinite(v) or v <= 0 for v in values) or any(a >= b for a, b in zip(values, values[1:])):
            raise ValueError(f"{name} must be positive and strictly increasing")
    if max(p["windows_s"]) > cfg.duration_s:
        raise ValueError("window exceeds flight duration")
    if not p["conditions"]:
        raise ValueError("at least one condition is required")
    names = set()
    for i, c in enumerate(p["conditions"]):
        if set(c) - {"name", "overrides"} or not re.fullmatch(r"[a-z][a-z0-9_]*", c.get("name", "")) or c["name"] in names:
            raise ValueError("conditions need unique safe names and explicit overrides")
        names.add(c["name"])
        c.setdefault("overrides", {})
        cc = cfg.replace(**c["overrides"])
        if not cc.hyb_enabled or not cc.timing_gls_enabled or cc.map_n_train <= 0 or cc.duration_s < max(p["windows_s"]):
            raise ValueError("condition disables a required detector or shortens its window")
        c["config"] = dataclasses.asdict(cc)
        c["calibration_seed"] = p["seed"] + 10 * i
        c["evaluation_seed"] = p["seed"] + 10 * i + 1
    if p["conditions"][0]["config"] != dataclasses.asdict(cfg):
        raise ValueError("the first condition must match the reference base configuration")
    p["base"] = dataclasses.asdict(cfg)
    p["attack"] = dataclasses.asdict(attack)
    p["detector_names"] = SCORE_NAMES
    p["analysis"] = {"false_alarm_upper_limit": .02, "interval_level": .95,
                     "method": "paired environment bootstrap with independent calibration/test pools",
                     "covariance": "known simulator AR(1) covariance; constant-offset GLS comparator"}
    return p


def _metadata(p, condition, manifest, name, seed, stream, n):
    return {"manifest": manifest["fingerprint"], "purpose": p["purpose"],
            "condition": condition["name"], "pool": name, "seed": seed, "stream": stream,
            "n_trials": n, "n_env": p["n_env"], "detector_names": SCORE_NAMES,
            "windows_s": p["windows_s"], "config": condition["config"]}


def _arrays(series, cfg, p, n, seed):
    scores = np.stack([window_stats(series[d], cfg, p["windows_s"]) for d in SCORE_NAMES], axis=1)
    if not np.isfinite(scores).all():
        raise ValueError("nonfinite detector scores; no valid archived evaluation can be reported")
    return {"scores": scores, "env": trial_envs(n, p["n_env"]) + seed * 1_000_000,
            "trial": np.arange(n, dtype=np.int64)}


def _load(path, metadata):
    arrays, saved = read_archive(path)
    n = metadata["n_trials"]
    expected_env = trial_envs(n, metadata["n_env"]) + metadata["seed"] * 1_000_000
    if (saved != metadata or set(arrays) != {"scores", "env", "trial"}
            or arrays["scores"].shape != (n, len(SCORE_NAMES), len(metadata["windows_s"]))
            or not np.isfinite(arrays["scores"]).all()
            or not np.array_equal(arrays["env"], expected_env)
            or not np.array_equal(arrays["trial"], np.arange(n))):
        raise ValueError(f"archive does not match frozen metadata/schema: {path}")
    return arrays


def _ensure_json(path, value, *, must_exist=False):
    if path.exists():
        if json.loads(path.read_text()) != value:
            raise ValueError(f"saved thresholds disagree with calibration archive: {path}")
    elif must_exist:
        raise FileNotFoundError(f"missing frozen threshold record: {path}")
    else:
        write_json_atomic(path, value)


def run_protocol(spec: dict, out, workers=1, analysis_only=False, progress=None):
    if type(workers) is not int or workers < 1:
        raise ValueError("workers must be positive")
    p = resolve_protocol(spec)
    out = Path(out)
    if analysis_only and not (out / "manifest.json").exists():
        raise FileNotFoundError("analysis-only requires an existing frozen manifest and archives")
    manifest = freeze_manifest(out, p)
    attack = attack_config_from_dict(p["attack"])
    result = {"manifest": manifest["fingerprint"], "purpose": p["purpose"], "conditions": []}
    base_cal = None
    for i, condition in enumerate(p["conditions"]):
        started = time.monotonic()
        directory = out / condition["name"]
        cfg = sim_config_from_dict(condition["config"])
        cseed, tseed = condition["calibration_seed"], condition["evaluation_seed"]
        cm = _metadata(p, condition, manifest, "calibration", cseed, 100, p["n_cal"])
        cal_path = directory / "calibration.npz"
        evaluated = (directory / "honest.npz").exists() or any(directory.glob("sep_*.npz"))
        if evaluated and (not cal_path.exists() or not (directory / "thresholds.json").exists()):
            raise FileNotFoundError("missing calibration/threshold prerequisite for existing evaluation archives")
        if cal_path.exists():
            cal = _load(cal_path, cm)
        elif analysis_only:
            raise FileNotFoundError(f"missing calibration archive: {cal_path}")
        else:
            print(f"{condition['name']}: calibrating {p['n_cal']} flights in {p['n_env']} environments", flush=True)
            raw = simulate(cfg, [Run("calibration", null_attack(attack), p["n_cal"], 100)], p["n_env"], cseed, workers)
            cal = _arrays(raw["calibration"], cfg, p, p["n_cal"], cseed)
            write_archive(cal_path, cal, cm)
            del raw
        thresholds = np.quantile(cal["scores"], 1 - p["p_fa"], axis=0, method="higher")
        threshold_record = {"manifest": manifest["fingerprint"], "calibration_seed": cseed,
                            "detector_names": SCORE_NAMES, "windows_s": p["windows_s"], "values": thresholds.tolist()}
        _ensure_json(directory / "thresholds.json", threshold_record, must_exist=analysis_only)
        runs = [Run("honest", null_attack(attack), p["n_honest"], 200)]
        runs += [Run(f"sep_{j}", attack.replace(sep_m=float(s)), p["n_alt"], 300 + j) for j, s in enumerate(p["seps_m"])]
        metadata = {r.name: _metadata(p, condition, manifest, r.name, tseed, r.stream, r.n_trials) for r in runs}
        paths = {r.name: directory / f"{r.name}.npz" for r in runs}
        saved = {name: _load(path, metadata[name]) for name, path in paths.items() if path.exists()}
        missing = [r for r in runs if r.name not in saved]
        if missing:
            if analysis_only:
                raise FileNotFoundError(f"missing evaluation archives: {[r.name for r in missing]}")
            print(f"{condition['name']}: evaluating {sum(r.n_trials for r in missing)} held-out flights", flush=True)
            raw = simulate(cfg, missing, p["n_env"], tseed, workers)
            for r in missing:
                arrays = _arrays(raw[r.name], cfg, p, r.n_trials, tseed)
                write_archive(paths[r.name], arrays, metadata[r.name])
                saved[r.name] = arrays
            del raw
        tests = {0.: saved["honest"]["scores"], **{float(s): saved[f"sep_{j}"]["scores"] for j, s in enumerate(p["seps_m"])}}
        envs = {0.: saved["honest"]["env"], **{float(s): saved[f"sep_{j}"]["env"] for j, s in enumerate(p["seps_m"])}}
        if any(np.intersect1d(cal["env"], e).size for e in envs.values()):
            raise ValueError("calibration/evaluation environments overlap")
        args = (tests, envs, SCORE_NAMES, p["windows_s"], p["p_fa"], p["target_pd"], p["n_boot"], p["bootstrap_seed"] + i)
        summary = summarize_condition(cal["scores"], cal["env"], *args)
        entry = {"name": condition["name"], "overrides": condition["overrides"], "own_calibration": summary}
        if base_cal is None:
            base_cal = cal
        else:
            entry["base_calibration"] = summarize_condition(base_cal["scores"], base_cal["env"], *args)
        write_json_atomic(directory / "summary.json", entry)
        result["conditions"].append(entry)
        write_json_atomic(out / "summary.json", result)
        if progress is not None:
            progress(len(result["conditions"]), manifest["fingerprint"])
        print(f"{condition['name']}: archived and analyzed ({time.monotonic() - started:.1f} s)", flush=True)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--analysis-only", action="store_true")
    args = ap.parse_args(argv)
    run_protocol(load_yaml(args.config), args.out, args.workers, args.analysis_only)


if __name__ == "__main__":
    main()
