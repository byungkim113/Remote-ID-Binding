"""Thresholds from simulated H0 statistics and detection rates."""
from __future__ import annotations

import numpy as np


class InsufficientNullError(ValueError):
    pass


def _alarm_ready(stats) -> np.ndarray:
    # A trial with no usable data cannot raise an alarm.
    s = np.asarray(stats, dtype=float)
    return np.where(np.isnan(s), -np.inf, s)


def threshold(null_stats, p_fa: float, n_min: int = 2000) -> float:
    s = _alarm_ready(null_stats)
    if len(s) < n_min:
        raise InsufficientNullError(f"{len(s)} null samples < n_min={n_min}")
    return float(np.quantile(s, 1.0 - p_fa, method="higher"))


def alarm_rate(stats, thr: float) -> float:
    return float(np.mean(_alarm_ready(stats) > thr))


def clopper_pearson(k: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Exact binomial interval; unlike a percentile bootstrap it stays open when k = 0 or k = n."""
    from scipy.stats import beta

    if n == 0:
        return (np.nan, np.nan)
    a = (1.0 - level) / 2
    lo = 0.0 if k == 0 else float(beta.ppf(a, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a, k + 1, n - k))
    return (lo, hi)


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def bootstrap_rate_interval(
    cal_stats,
    cal_env,
    test_stats,
    test_env,
    p_fa: float,
    paired: bool,
    n_boot: int = 400,
    seed: int = 0,
    level: float = 0.95,
) -> tuple[float, float]:
    """Alarm-rate interval that re-estimates the threshold and resamples environments.

    Trials in one environment share a receiver layout and radio maps, so they are
    not independent, and the threshold is itself an estimate. Each replicate draws
    environments with replacement, recalibrates on the drawn null trials, and
    measures the alarm rate on the drawn test trials. `paired` draws the same
    environments for both, for runs that share environments (E2); a test run may
    cover only some of them.
    """
    cal, test = _alarm_ready(cal_stats), _alarm_ready(test_stats)
    cal_env, test_env = np.asarray(cal_env), np.asarray(test_env)
    cal_ids, test_ids = np.unique(cal_env), np.unique(test_env)
    if paired and not np.isin(test_ids, cal_ids).all():
        raise ValueError("paired bootstrap needs test environments drawn from the calibration environments")
    cal_groups = {e: cal[cal_env == e] for e in cal_ids}
    test_groups = {e: test[test_env == e] for e in test_ids}
    empty = np.empty(0)
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_boot):
        draw_c = rng.choice(cal_ids, size=len(cal_ids))
        draw_t = draw_c if paired else rng.choice(test_ids, size=len(test_ids))
        c = np.concatenate([cal_groups[e] for e in draw_c])
        t = np.concatenate([test_groups.get(e, empty) for e in draw_t])
        if len(t) == 0:
            continue
        thr = np.quantile(c, 1.0 - p_fa, method="higher")
        out.append(np.mean(t > thr))
    a = (1.0 - level) / 2
    lo, hi = np.quantile(out, [a, 1.0 - a])
    return (float(lo), float(hi))
