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


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / den
    return (max(0.0, c - h), min(1.0, c + h))
