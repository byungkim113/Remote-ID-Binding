"""Shared pieces of experiment specs."""
from __future__ import annotations

import numpy as np

from ridbind.config import AttackConfig, SimConfig, attack_config_from_dict, sim_config_from_dict
from ridbind.detectors.calibration import alarm_rate, bootstrap_rate_interval, clopper_pearson, threshold, wilson_interval
from ridbind.experiments.engine import window_stats


def base_and_attack(spec: dict) -> tuple[SimConfig, AttackConfig]:
    return sim_config_from_dict(spec.get("base", {})), attack_config_from_dict(spec.get("attack", {}))


def null_attack(attack: AttackConfig) -> AttackConfig:
    # Under H0 the module is on the airframe but its power can still be modulated.
    return AttackConfig(kind="bound", ptx_jitter_db=attack.ptx_jitter_db)


def thresholds(null_series: dict, cfg: SimConfig, windows, p_fa: float, n_min: int) -> dict:
    """{detector: [threshold per window]}."""
    out = {}
    for d in null_series:
        w = window_stats(null_series[d], cfg, windows)
        out[d] = [threshold(w[:, i], p_fa, n_min) for i in range(len(windows))]
    return out


def rates(
    series: dict,
    cfg: SimConfig,
    windows,
    thr: dict,
    *,
    null_series: dict,
    env_null,
    env_test,
    paired: bool,
    p_fa: float,
    n_boot: int = 400,
) -> dict:
    """{detector: [{rate, ci, ci_iid, n} per window]} of alarms at the given thresholds.

    `ci` is the environment-cluster bootstrap interval that also re-estimates the
    threshold from `null_series`, widened to at least the Clopper-Pearson interval;
    `ci_iid` is the Wilson interval, which treats trials as independent and the
    threshold as known, and is too narrow here.
    """
    out = {}
    for d in series:
        w = window_stats(series[d], cfg, windows)
        nw = window_stats(null_series[d], cfg, windows)
        row = []
        for i in range(len(windows)):
            r = alarm_rate(w[:, i], thr[d][i])
            n = w.shape[0]
            boot = bootstrap_rate_interval(nw[:, i], env_null, w[:, i], env_test, p_fa, paired=paired, n_boot=n_boot, seed=i)
            # Never narrower than the exact binomial interval: the percentile bootstrap
            # collapses to [0, 0] when no trial alarms.
            exact = clopper_pearson(int(round(r * n)), n)
            ci = (min(boot[0], exact[0]), max(boot[1], exact[1]))
            row.append({"rate": r, "ci": ci, "ci_iid": wilson_interval(int(round(r * n)), n), "n": n})
        out[d] = row
    return out


def finite_or_none(x: float):
    return None if not np.isfinite(x) else float(x)
