"""Per-bin detector series. Larger values mean less evidence that M and A share an airframe."""
from __future__ import annotations

import numpy as np

from ridbind.channel.simulate import mean_received_db
from ridbind.config import SimConfig
from ridbind.detectors.binning import bin_centers, receiver_pairs
from ridbind.scenario.environment import Environment
from ridbind.trajectories.paths import Trajectory


def _nanmean_rows(x: np.ndarray) -> np.ndarray:
    cnt = np.sum(~np.isnan(x), axis=1)
    with np.errstate(invalid="ignore"):
        s = np.nansum(x, axis=1) / np.where(cnt > 0, cnt, np.nan)
    return s


def consistency_series(d_m: np.ndarray, d_a: np.ndarray) -> np.ndarray:
    """Proposed: mean squared mismatch of M and A cross-receiver differences, per bin."""
    return _nanmean_rows((d_m - d_a) ** 2)


def oracle_series(env: Environment, cfg: SimConfig, airframe: Trajectory, d_m: np.ndarray) -> np.ndarray:
    """Reference: M's differences against the true band-M radio map at the airframe position."""
    tc = bin_centers(cfg.bin_s, cfg.duration_s)
    level, _ = mean_received_db(env, cfg, airframe.at(tc), "M")
    i, j = receiver_pairs(len(env.rx))
    pred = level[:, i] - level[:, j]
    return _nanmean_rows((d_m - pred) ** 2)


def window_stat(series: np.ndarray, cfg: SimConfig, window_s: float) -> float:
    n = int(np.ceil(window_s / cfg.bin_s))
    s = series[:n]
    s = s[~np.isnan(s)]
    return float(s.mean()) if len(s) else np.nan
