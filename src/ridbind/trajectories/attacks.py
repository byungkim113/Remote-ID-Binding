"""Trajectory of the Remote ID module M under each hypothesis."""
from __future__ import annotations

import numpy as np

from ridbind.config import AttackConfig, SimConfig
from ridbind.trajectories.paths import Trajectory


def _horizontal_unit(rng) -> np.ndarray:
    a = rng.uniform(0, 2 * np.pi)
    return np.array([np.cos(a), np.sin(a), 0.0])


def _ou_noise(rng, t, std, tau_s=2.0) -> np.ndarray:
    """Ornstein-Uhlenbeck position jitter (N, 3) with stationary std per horizontal axis."""
    out = np.zeros((len(t), 3))
    if std <= 0:
        return out
    dt = np.diff(t, prepend=t[0])
    x = rng.normal(0, std, size=2)
    for i, d in enumerate(dt):
        a = np.exp(-d / tau_s)
        x = a * x + np.sqrt(1 - a**2) * rng.normal(0, std, size=2)
        out[i, :2] = x
    return out


def module_trajectory(rng, drone: Trajectory, attack: AttackConfig, cfg: SimConfig) -> Trajectory:
    if attack.kind == "bound":
        pos = drone.pos + cfg.mount_offset_m * _horizontal_unit(rng)
    elif attack.kind == "ground_static":
        e = cfg.extent_m
        p = np.array([*rng.uniform(0.15 * e, 0.85 * e, size=2), attack.ground_height_m])
        pos = np.tile(p, (len(drone.t), 1))
    elif attack.kind == "follower":
        lagged = drone.at(np.maximum(drone.t - attack.lag_s, drone.t[0]))
        pos = lagged + attack.sep_m * _horizontal_unit(rng) + _ou_noise(rng, drone.t, attack.jitter_m)
    else:
        raise ValueError(f"unknown attack kind {attack.kind!r}")
    return Trajectory(t=drone.t.copy(), pos=pos)
