"""Received-signal-strength observations of one emitter at all receivers."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ridbind.channel import pathloss
from ridbind.channel.antenna import AntennaPattern
from ridbind.config import SimConfig
from ridbind.scenario.environment import Environment, shadow_values
from ridbind.trajectories.paths import Trajectory


@dataclass
class Observations:
    packet: np.ndarray  # (n,) packet index; one packet is heard by several receivers
    t: np.ndarray  # (n,) transmit time, s
    rx: np.ndarray  # (n,) receiver index
    rssi: np.ndarray  # (n,) dBm, integer-valued
    n_rx: int


def emission_times(rng, rate_hz: float, duration_s: float) -> np.ndarray:
    period = 1.0 / rate_hz
    t = np.arange(0.0, duration_s, period) + rng.uniform(0, period)
    t = t + rng.uniform(-0.1 * period, 0.1 * period, size=t.shape)
    return np.sort(t[(t >= 0) & (t < duration_s)])


def mean_received_db(env: Environment, cfg: SimConfig, pos: np.ndarray, band: str, los=None):
    """Large-scale received level minus transmit power: -PL + shadowing, shape (n, K).

    Returns (level_db, los). Pass `los` to reuse a LOS draw.
    """
    fc = cfg.freq_m_ghz if band == "M" else cfg.freq_a_ghz
    k = len(env.rx)
    d_h = pos[:, None, :2] - env.rx[None, :, :2]
    d2d = np.linalg.norm(d_h, axis=-1)
    d3d = np.sqrt(d2d**2 + (pos[:, None, 2] - env.rx[None, :, 2]) ** 2)
    h = np.broadcast_to(pos[:, None, 2], d2d.shape)
    if los is None:
        u = np.column_stack([env.los_u[j].sample(pos[:, :2]) for j in range(k)])
        los = u < pathloss.p_los(d2d, h)
    if cfg.pl_model == "3gpp":
        pl = np.where(los, pathloss.pl_los(d3d, fc), pathloss.pl_nlos(d3d, h, fc))
    elif cfg.pl_model == "logdist":
        pl = pathloss.pl_logdist(d3d, fc, cfg.logdist_exponent)
    else:
        raise ValueError(f"unknown pl_model {cfg.pl_model!r}")
    z = np.column_stack([shadow_values(env, cfg, j, pos[:, :2], band, los[:, j]) for j in range(k)])
    return -pl + pathloss.sigma_sf(los, h) * z, los


def _fading_db(rng, los: np.ndarray, k_db: float, n_avg: int) -> np.ndarray:
    kf = 10 ** (k_db / 10)
    shape = los.shape + (n_avg,)
    scat = (rng.standard_normal(shape) + 1j * rng.standard_normal(shape)) / np.sqrt(2)
    los_amp = np.sqrt(kf / (kf + 1))
    nlos_amp = np.sqrt(1 / (kf + 1))
    h = np.where(los[..., None], los_amp + nlos_amp * scat, scat)
    return 10 * np.log10(np.mean(np.abs(h) ** 2, axis=-1))


def observe(
    rng,
    env: Environment,
    cfg: SimConfig,
    traj: Trajectory,
    band: str,
    pattern: AntennaPattern,
    ptx_jitter_db: float = 0.0,
) -> Observations:
    ptx = cfg.ptx_m_dbm if band == "M" else cfg.ptx_a_dbm
    rate = cfg.rate_m_hz if band == "M" else cfg.rate_a_hz
    n_avg = cfg.fading_avg_m if band == "M" else cfg.fading_avg_a
    t = emission_times(rng, rate, cfg.duration_s)
    pos = traj.at(t)
    level, los = mean_received_db(env, cfg, pos, band)
    az = np.arctan2(env.rx[None, :, 1] - pos[:, None, 1], env.rx[None, :, 0] - pos[:, None, 0])
    gain = pattern.gain_db(az - traj.heading(t)[:, None])
    p_t = ptx + rng.normal(0, ptx_jitter_db, size=(len(t), 1)) if ptx_jitter_db > 0 else ptx
    y = p_t + gain + level + _fading_db(rng, los, cfg.rician_k_db, n_avg)
    y = np.round(y + rng.normal(0, cfg.meas_sigma_db, size=y.shape))
    pk, rx = np.nonzero(y >= cfg.sensitivity_dbm)
    return Observations(packet=pk, t=t[pk], rx=rx, rssi=y[pk, rx], n_rx=len(env.rx))
