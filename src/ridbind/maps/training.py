"""Routine Remote ID traffic used to learn radio maps."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ridbind.channel.antenna import random_pattern
from ridbind.channel.simulate import Observations, observe
from ridbind.config import SimConfig
from ridbind.scenario.environment import Environment
from ridbind.trajectories.attacks import ou_noise
from ridbind.trajectories.paths import Trajectory, random_waypoints, waypoint_path

# A 2-D Gaussian error with per-axis std s has 95% of its radius within 2.448 s.
R95_PER_SIGMA = 2.448


@dataclass
class TrainingFlight:
    obs_m: Observations  # Remote ID module
    obs_a: Observations  # airframe downlink
    claimed: Trajectory  # position label for map learning: Remote ID claim or airframe TDOA fix
    poisoned: bool


def claimed_track(rng, true: Trajectory, cfg: SimConfig) -> Trajectory:
    """Remote ID position report: truth plus slowly varying horizontal error."""
    std = cfg.map_claim_r95_m / R95_PER_SIGMA
    return Trajectory(t=true.t, pos=true.pos + ou_noise(rng, true.t, std, cfg.map_claim_tau_s))


def fix_errors(rng, n: int, std: float, tau_s: float, step_s: float) -> np.ndarray:
    """(n, 2) horizontal fix errors: independent if tau_s == 0, else AR(1) with correlation time tau_s.

    Multipath and blocked-path biases persist while the geometry changes slowly, so
    real TDOA errors do not average away like independent noise.
    """
    if tau_s <= 0:
        return rng.normal(0.0, std, size=(n, 2))
    a = np.exp(-step_s / tau_s)
    e = np.empty((n, 2))
    e[0] = rng.normal(0.0, std, size=2)
    for i in range(1, n):
        e[i] = a * e[i - 1] + np.sqrt(1 - a**2) * rng.normal(0.0, std, size=2)
    return e


def tdoa_track(rng, true: Trajectory, r95: float, bin_s: float, tau_s: float = 0.0) -> Trajectory:
    """Airframe fixes from downlink TDOA: one horizontal error per bin (see fix_errors)."""
    std = r95 / R95_PER_SIGMA
    b = np.floor(true.t / bin_s).astype(int)
    noise = fix_errors(rng, b.max() + 1, std, tau_s, bin_s)
    pos = true.pos.copy()
    pos[:, :2] += noise[b]
    return Trajectory(t=true.t, pos=pos)


def training_flights(rng, env: Environment, cfg: SimConfig, n: int) -> list[TrainingFlight]:
    """n compliant flights labelled by Remote ID claims or by airframe TDOA fixes.

    With claim labels a fraction map_poison_frac report a shifted track; with TDOA
    labels the verifier measures positions itself, so a false claim cannot reach the map.
    """
    out = []
    for _ in range(n):
        alt = cfg.altitude_m + rng.uniform(-cfg.map_alt_jitter_m, cfg.map_alt_jitter_m)
        wps = random_waypoints(rng, cfg.extent_m, cfg.n_waypoints, alt)
        true = waypoint_path(wps, cfg.speed_mps, cfg.dt_s, cfg.duration_s)
        # Different drones transmit at different powers; the offset is shared by both radios.
        dp = rng.normal(0.0, cfg.map_ptx_spread_db)
        fcfg = cfg.replace(ptx_m_dbm=cfg.ptx_m_dbm + dp, ptx_a_dbm=cfg.ptx_a_dbm + dp)
        obs_a = observe(rng, env, fcfg, true, "A", random_pattern(rng, cfg.antenna_sigma_db))
        obs_m = observe(rng, env, fcfg, true, "M", random_pattern(rng, cfg.antenna_sigma_db))
        if cfg.hyb_label_source == "tdoa":
            out.append(TrainingFlight(obs_m=obs_m, obs_a=obs_a, claimed=tdoa_track(rng, true, cfg.hyb_track_r95_m, cfg.bin_s, cfg.hyb_tdoa_tau_s), poisoned=False))
            continue
        claimed = claimed_track(rng, true, cfg)
        poisoned = bool(rng.random() < cfg.map_poison_frac)
        if poisoned:
            a = rng.uniform(0, 2 * np.pi)
            shift = cfg.map_poison_offset_m * np.array([np.cos(a), np.sin(a), 0.0])
            claimed = Trajectory(t=claimed.t, pos=claimed.pos + shift)
        out.append(TrainingFlight(obs_m=obs_m, obs_a=obs_a, claimed=claimed, poisoned=poisoned))
    return out
