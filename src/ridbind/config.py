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
    # Learned radio maps (0 training flights disables the map-based detectors)
    map_n_train: int = 0
    map_n_holdout: int = 20
    map_claim_r95_m: float = 30.0  # Remote ID horizontal error, 95% radius (FAA: 100 ft)
    map_claim_tau_s: float = 30.0  # correlation time of the claim error
    map_alt_jitter_m: float = 10.0  # training flights fly altitude +/- this
    map_ptx_spread_db: float = 3.0  # per-flight transmit-power spread of training drones
    map_bandwidth_m: float = 5.0  # Gaussian smoothing of binned residuals
    map_poison_frac: float = 0.0
    map_poison_offset_m: float = 200.0  # poisoned flights shift their claimed track by this
    map_robust: bool = True  # drop training flights whose residuals are outliers
    map_res_m: float = 5.0  # radio-map and trajectory-fit grid
    # Hybrid binding: downlink TDOA fixes the airframe (spec 2026-10-25-hybrid-binding-design.md)
    hyb_enabled: bool = False
    hyb_label_source: str = "claim"  # "claim" (Remote ID positions) | "tdoa" (airframe TDOA fixes)
    hyb_track_r95_m: float = 10.0  # 95% horizontal error of a per-bin airframe TDOA fix
    hyb_tdoa_tau_s: float = 0.0  # correlation time of TDOA fix errors; 0 = independent per bin
    timing_gls_enabled: bool = False  # known-simulator-covariance constant-displacement comparator
    map_nll_whiten: bool = False  # scale map NLL by 2/K_b (fused v2 spec): pairs are not independent
    hyb_soft_anchor: bool = False  # Gaussian airframe-fix likelihood instead of a hard corridor (fused v3 spec)
    track_vmax_mps: float = 20.0  # speed limit for trajectory fits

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
