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
    claimed: Trajectory  # position the Remote ID broadcast reports
    poisoned: bool


def claimed_track(rng, true: Trajectory, cfg: SimConfig) -> Trajectory:
    """Remote ID position report: truth plus slowly varying horizontal error."""
    std = cfg.map_claim_r95_m / R95_PER_SIGMA
    return Trajectory(t=true.t, pos=true.pos + ou_noise(rng, true.t, std, cfg.map_claim_tau_s))


def training_flights(rng, env: Environment, cfg: SimConfig, n: int) -> list[TrainingFlight]:
    """n compliant flights; a fraction map_poison_frac report a shifted track."""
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
        claimed = claimed_track(rng, true, cfg)
        poisoned = bool(rng.random() < cfg.map_poison_frac)
        if poisoned:
            a = rng.uniform(0, 2 * np.pi)
            shift = cfg.map_poison_offset_m * np.array([np.cos(a), np.sin(a), 0.0])
            claimed = Trajectory(t=claimed.t, pos=claimed.pos + shift)
        out.append(TrainingFlight(obs_m=obs_m, obs_a=obs_a, claimed=claimed, poisoned=poisoned))
    return out
