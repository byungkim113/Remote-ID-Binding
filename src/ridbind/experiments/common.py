"""Shared pieces of experiment specs."""
from __future__ import annotations

import numpy as np

from ridbind.config import AttackConfig, SimConfig, attack_config_from_dict, sim_config_from_dict
from ridbind.detectors.calibration import alarm_rate, threshold, wilson_interval
from ridbind.experiments.engine import DETECTORS, window_stats


def base_and_attack(spec: dict) -> tuple[SimConfig, AttackConfig]:
    return sim_config_from_dict(spec.get("base", {})), attack_config_from_dict(spec.get("attack", {}))


def null_attack(attack: AttackConfig) -> AttackConfig:
    # Under H0 the module is on the airframe but its power can still be modulated.
    return AttackConfig(kind="bound", ptx_jitter_db=attack.ptx_jitter_db)


def thresholds(null_series: dict, cfg: SimConfig, windows, p_fa: float, n_min: int) -> dict:
    """{detector: [threshold per window]}."""
    out = {}
    for d in DETECTORS:
        w = window_stats(null_series[d], cfg, windows)
        out[d] = [threshold(w[:, i], p_fa, n_min) for i in range(len(windows))]
    return out


def rates(series: dict, cfg: SimConfig, windows, thr: dict) -> dict:
    """{detector: [{rate, ci, n} per window]} of alarms at the given thresholds."""
    out = {}
    for d in DETECTORS:
        w = window_stats(series[d], cfg, windows)
        row = []
        for i in range(len(windows)):
            r = alarm_rate(w[:, i], thr[d][i])
            n = w.shape[0]
            row.append({"rate": r, "ci": wilson_interval(int(round(r * n)), n), "n": n})
        out[d] = row
    return out


def finite_or_none(x: float):
    return None if not np.isfinite(x) else float(x)
