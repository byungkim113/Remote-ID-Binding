"""Simulation configuration and run hashing."""
from __future__ import annotations

import dataclasses
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class SimConfig:
    # Scenario
    extent_m: float = 800.0
    grid_res_m: float = 2.0
    n_receivers: int = 8
    receiver_height_m: float = 25.0
    receiver_layout: str = "random"  # "random" | "ring"
    shadow_decorr_m: float = 20.0
    los_decorr_m: float = 20.0
    # Cross-band shadowing correlation between M's and A's bands, by link state.
    # P0 (docs/literature/p0-parameters.md): ~0 in LOS, ~0.85 in NLOS.
    rho_los: float = 0.0
    rho_nlos: float = 0.85
    # Flight
    altitude_m: float = 60.0
    speed_mps: float = 10.0
    duration_s: float = 60.0
    dt_s: float = 0.1
    n_waypoints: int = 6
    mount_offset_m: float = 0.3
    # Emitters: M = Remote ID module, A = airframe downlink
    freq_m_ghz: float = 2.44
    freq_a_ghz: float = 5.8
    ptx_m_dbm: float = 10.0
    ptx_a_dbm: float = 20.0
    rate_m_hz: float = 3.0
    rate_a_hz: float = 10.0
    fading_avg_m: int = 1
    fading_avg_a: int = 10
    antenna_sigma_db: float = 2.0
    # Channel
    pl_model: str = "3gpp"  # "3gpp" | "logdist"
    logdist_exponent: float = 2.7
    rician_k_db: float = 10.0
    meas_sigma_db: float = 1.0
    sensitivity_dbm: float = -95.0
    # What detectors are told about receiver positions (E4 robustness)
    rx_pos_error_m: float = 0.0
    # Detection
    bin_s: float = 1.0
    localizer_res_m: float = 10.0

    def replace(self, **changes) -> "SimConfig":
        return dataclasses.replace(self, **changes)


@dataclass(frozen=True)
class AttackConfig:
    kind: str = "bound"  # "bound" | "ground_static" | "follower"
    sep_m: float = 0.0
    lag_s: float = 0.0
    jitter_m: float = 0.0
    ground_height_m: float = 1.5
    # Per-packet transmit-power modulation by whoever controls the module.
    ptx_jitter_db: float = 0.0

    def replace(self, **changes) -> "AttackConfig":
        return dataclasses.replace(self, **changes)


def sim_config_from_dict(d: dict) -> SimConfig:
    known = {f.name for f in dataclasses.fields(SimConfig)}
    unknown = set(d) - known
    if unknown:
        raise ValueError(f"unknown SimConfig keys: {sorted(unknown)}")
    return SimConfig(**d)


def attack_config_from_dict(d: dict) -> AttackConfig:
    known = {f.name for f in dataclasses.fields(AttackConfig)}
    unknown = set(d) - known
    if unknown:
        raise ValueError(f"unknown AttackConfig keys: {sorted(unknown)}")
    return AttackConfig(**d)


def load_yaml(path: str | Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def config_hash(obj) -> str:
    """Stable short hash of a dataclass or JSON-serializable dict."""
    if dataclasses.is_dataclass(obj):
        obj = dataclasses.asdict(obj)
    blob = json.dumps(obj, sort_keys=True, default=str).encode()
    return hashlib.sha1(blob).hexdigest()[:10]
