"""Receiver layout plus per-receiver shadowing and LOS fields."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.special import ndtr

from ridbind.config import SimConfig
from ridbind.scenario.fields import GridField, gaussian_field


@dataclass
class Environment:
    rx: np.ndarray  # (K, 3) true receiver positions
    shadow_m: list[GridField]  # unit-variance shadowing, band of emitter M, per receiver
    shadow_w: list[GridField]  # independent field; mixed with shadow_m to form band A's shadowing
    los_u: list[GridField]  # uniform(0,1) fields; LOS where u < P_LOS


def receiver_positions(rng: np.random.Generator, cfg: SimConfig) -> np.ndarray:
    k, e, h = cfg.n_receivers, cfg.extent_m, cfg.receiver_height_m
    if cfg.receiver_layout == "random":
        xy = rng.uniform(0.1 * e, 0.9 * e, size=(k, 2))
    elif cfg.receiver_layout == "ring":
        ang = 2 * np.pi * np.arange(k) / k
        xy = 0.5 * e + 0.4 * e * np.column_stack([np.cos(ang), np.sin(ang)])
    else:
        raise ValueError(f"unknown receiver_layout {cfg.receiver_layout!r}")
    return np.column_stack([xy, np.full(k, h)])


def make_environment(rng: np.random.Generator, cfg: SimConfig) -> Environment:
    n = int(round(cfg.extent_m / cfg.grid_res_m)) + 1
    rx = receiver_positions(rng, cfg)
    shadow_m, shadow_w, los_u = [], [], []
    for _ in range(cfg.n_receivers):
        shadow_m.append(GridField(gaussian_field(rng, n, cfg.grid_res_m, cfg.shadow_decorr_m), cfg.grid_res_m))
        shadow_w.append(GridField(gaussian_field(rng, n, cfg.grid_res_m, cfg.shadow_decorr_m), cfg.grid_res_m))
        # LOS is geometric, so both bands share it.
        zl = gaussian_field(rng, n, cfg.grid_res_m, cfg.los_decorr_m)
        los_u.append(GridField(ndtr(zl), cfg.grid_res_m))
    return Environment(rx=rx, shadow_m=shadow_m, shadow_w=shadow_w, los_u=los_u)


def shadow_values(env: Environment, cfg: SimConfig, j: int, xy: np.ndarray, band: str, los: np.ndarray) -> np.ndarray:
    """Unit-variance shadowing toward receiver j for emitter band "M" or "A".

    Band A's field is rho * z_M + sqrt(1 - rho^2) * w, with rho set by the link's
    LOS state, so the cross-band correlation is rho_los or rho_nlos per link.
    """
    zm = env.shadow_m[j].sample(xy)
    if band == "M":
        return zm
    rho = np.where(los, cfg.rho_los, cfg.rho_nlos)
    return rho * zm + np.sqrt(1.0 - rho**2) * env.shadow_w[j].sample(xy)
