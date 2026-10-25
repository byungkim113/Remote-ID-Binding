# Radio-Map Binding (Pivot) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Learn per-receiver radio maps from simulated routine Remote ID traffic, add three map-based detectors (joint-path test, learned-map localize-then-compare, claim check), run M1–M5, and apply the pre-registered pivot kill criterion.

**Architecture:** Extends `ridbind` on branch `impl/p0-p3`.
- **New modules:** `maps/` (training traffic, map learning) and `detectors/joint.py`.
- **Per environment:** the engine learns maps once from N_train flights before any test flight, and every trial then adds the three map-based detector series.
- **Experiments:** the E2 binding-radius CLI and the E1 mismatch CLI run M1–M5 unchanged, except that they iterate over whichever detectors are present.

**Tech Stack:** Python 3.12, numpy, scipy (ndimage gaussian_filter / minimum_filter), pyyaml, matplotlib, pytest.

**Spec:** `docs/superpowers/specs/2026-10-24-radio-map-binding-design.md` (approved 2026-10-24).

**Provenance:** All code below was prototyped and run before this plan was written: 59 tests pass, and the smoke pipeline runs end to end.

A feasibility run used N_train = 300, claim r95 = 30 m, 20 environments, P_FA = 0.05, and T = 30 s. Detection rates at three decoy separations:

| Detector | 40 m | 80 m | 160 m |
|---|---|---|---|
| Joint-path test | 0.61 | 0.81 | 0.95 |
| P3 proposed | 0.11 | 0.24 | 0.68 |
| Learned-map localize-then-compare | 0.04 | 0.18 | 0.53 |
| Claim check | 0.05 | 0.04 | 0.07 |

The claim check stays at P_FA by construction. These are feasibility numbers only, not results.

## Conventions

- Repo root `/Volumes/PortableSSD/rid-binding` (exFAT); run from there with `.venv/bin/python` / `.venv/bin/pytest`.
- Parallel code runs only via `python -m ridbind.experiments.<cli>` (macOS spawn).
- Commit messages are imperative and scoped, with no `Co-Authored-By` trailer.
- Push `impl/p0-p3` to `origin` at the end of each task that produces results.
- Thresholds use the environment-cluster bootstrap (`ci`) from P3, not Wilson (`ci_iid`).

## File map

| File | Change | Responsibility |
|---|---|---|
| `src/ridbind/config.py` | modify | Map and trajectory-fit settings (`map_*`, `track_vmax_mps`) |
| `src/ridbind/trajectories/attacks.py` | modify | `_ou_noise` → public `ou_noise` (reused for claim error) |
| `src/ridbind/maps/training.py` | create | Honest and poisoned training flights; Remote ID claimed tracks |
| `src/ridbind/maps/learn.py` | create | `RadioMap`, residual binning + smoothing + shrinkage, σ_D² from held-out flights |
| `src/ridbind/detectors/joint.py` | create | `MapDetector`: vectorized NLL, speed-limited path DP, joint / map_localize / claim_check series |
| `src/ridbind/experiments/engine.py` | modify | Learn maps per environment; `detector_names(cfg)`; trials emit map series |
| `src/ridbind/experiments/common.py`, `binding_radius.py`, `sequential.py` | modify | Iterate over detectors present instead of a fixed list |
| `src/ridbind/experiments/verdict.py` | modify | `map_verdict` + `--mode map` |
| `src/ridbind/experiments/plots.py` | modify | Six-detector styles; legend instead of direct labels beyond four series |
| `configs/smoke/m_radius.yaml`, `configs/m1_m4_radius.yaml`, `configs/m5_calibration.yaml` | create | Smoke and full specs |
| `docs/results/m-results.md` | create | Recorded M1–M5 numbers and verdict |

---

### Task 1: Map settings and public OU noise

**Files:**
- Replace: `src/ridbind/config.py`
- Replace: `src/ridbind/trajectories/attacks.py`
- Test: `tests/test_config.py` (replace whole file)

- [ ] **Step 1: Write the test file** — `tests/test_config.py`

```python
import pytest

from ridbind.config import AttackConfig, SimConfig, attack_config_from_dict, config_hash, sim_config_from_dict


def test_hash_is_stable_and_sensitive():
    assert config_hash(SimConfig()) == config_hash(SimConfig())
    assert config_hash(SimConfig()) != config_hash(SimConfig(rho_los=0.5))


def test_from_dict_rejects_unknown_keys():
    with pytest.raises(ValueError, match="unknown SimConfig keys"):
        sim_config_from_dict({"rho": 0.5})
    with pytest.raises(ValueError, match="unknown AttackConfig keys"):
        attack_config_from_dict({"separation": 3})


def test_replace_returns_new_config():
    a = AttackConfig(kind="follower")
    assert a.replace(sep_m=5.0).sep_m == 5.0 and a.sep_m == 0.0


def test_map_detectors_are_off_by_default():
    assert SimConfig().map_n_train == 0
    assert SimConfig().map_res_m < SimConfig().localizer_res_m
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_config.py -q`
Expected: `1 failed` — `AttributeError: 'SimConfig' object has no attribute 'map_n_train'`

- [ ] **Step 3: Write `src/ridbind/config.py` (full file)**

```python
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
```

- [ ] **Step 4: Write `src/ridbind/trajectories/attacks.py` (full file)**

```python
"""Trajectory of the Remote ID module M under each hypothesis."""
from __future__ import annotations

import numpy as np

from ridbind.config import AttackConfig, SimConfig
from ridbind.trajectories.paths import Trajectory


def _horizontal_unit(rng) -> np.ndarray:
    a = rng.uniform(0, 2 * np.pi)
    return np.array([np.cos(a), np.sin(a), 0.0])


def ou_noise(rng, t, std, tau_s=2.0) -> np.ndarray:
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
        pos = lagged + attack.sep_m * _horizontal_unit(rng) + ou_noise(rng, drone.t, attack.jitter_m)
    else:
        raise ValueError(f"unknown attack kind {attack.kind!r}")
    return Trajectory(t=drone.t.copy(), pos=pos)
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_config.py -q && .venv/bin/pytest -q`
Expected: `4 passed`, then the full suite passes with no failures

- [ ] **Step 6: Commit**

```bash
git add src/ridbind/config.py src/ridbind/trajectories/attacks.py tests/test_config.py
git commit -m "Add radio-map settings and expose OU noise for claim errors"
```

---

### Task 2: Training traffic

**Files:**
- Create: `src/ridbind/maps/__init__.py`
- Create: `src/ridbind/maps/training.py`
- Test: `tests/test_training.py` (replace whole file)

> Create the package marker first: `touch src/ridbind/maps/__init__.py` (empty file).

- [ ] **Step 1: Write the test file** — `tests/test_training.py`

```python
import numpy as np

from ridbind.config import SimConfig
from ridbind.maps.training import R95_PER_SIGMA, claimed_track, training_flights
from ridbind.scenario.environment import make_environment
from ridbind.trajectories.paths import Trajectory

SMALL = SimConfig(extent_m=300.0, grid_res_m=4.0, n_receivers=4, duration_s=30.0, map_res_m=10.0, map_bandwidth_m=10.0)


def test_claim_error_has_requested_95_percent_radius():
    cfg = SimConfig(map_claim_r95_m=30.0, map_claim_tau_s=1.0)
    t = np.arange(0.0, 20000.0, 1.0)
    true = Trajectory(t=t, pos=np.zeros((len(t), 3)))
    err = np.linalg.norm(claimed_track(np.random.default_rng(0), true, cfg).pos[:, :2], axis=1)
    assert abs(np.quantile(err, 0.95) - 30.0) < 2.0
    assert abs(R95_PER_SIGMA - np.sqrt(-2 * np.log(0.05))) < 1e-3


def test_poisoned_flights_shift_their_claimed_track():
    cfg = SMALL.replace(map_poison_frac=1.0, map_poison_offset_m=150.0, map_claim_r95_m=0.0)
    env = make_environment(np.random.default_rng(0), cfg)
    fl = training_flights(np.random.default_rng(1), env, cfg, 3)
    assert all(f.poisoned for f in fl)
    # Claimed track is the true track shifted by a constant 150 m; true track is not stored, so check via speed.
    for f in fl:
        step = np.linalg.norm(np.diff(f.claimed.pos[:, :2], axis=0), axis=1)
        assert np.allclose(step[step > 0].max(), cfg.speed_mps * cfg.dt_s, atol=1e-6)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_training.py -q`
Expected: collection error `ModuleNotFoundError: No module named 'ridbind.maps.training'`

- [ ] **Step 3: Write `src/ridbind/maps/training.py` (full file)**

```python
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_training.py -q && .venv/bin/pytest -q`
Expected: `2 passed`, then the full suite passes with no failures

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/maps/__init__.py src/ridbind/maps/training.py tests/test_training.py
git commit -m "Add Remote ID training traffic with claim error and poisoning"
```

---

### Task 3: Map learning

**Files:**
- Create: `src/ridbind/maps/learn.py`
- Test: `tests/test_learn.py` (replace whole file)

- [ ] **Step 1: Write the test file** — `tests/test_learn.py`

```python
import numpy as np

from ridbind.channel.simulate import mean_received_db
from ridbind.config import SimConfig
from ridbind.maps.learn import grid_axis, learn_maps
from ridbind.maps.training import training_flights
from ridbind.scenario.environment import make_environment

SMALL = SimConfig(extent_m=300.0, grid_res_m=4.0, n_receivers=4, duration_s=30.0, map_res_m=10.0, map_bandwidth_m=10.0)


def _centered_rmse(cfg, seed=0, n=150):
    env = make_environment(np.random.default_rng(seed), cfg)
    rng = np.random.default_rng(seed + 1)
    maps = learn_maps(training_flights(rng, env, cfg, n), training_flights(rng, env, cfg.replace(map_poison_frac=0.0), 10), cfg, env.rx)
    ax = grid_axis(cfg)
    gx, gy = np.meshgrid(ax, ax, indexing="ij")
    xy = np.column_stack([gx.ravel(), gy.ravel()])
    inner = np.all((xy > 60) & (xy < cfg.extent_m - 60), axis=1)
    truth, _ = mean_received_db(env, cfg, np.column_stack([xy, np.full(len(xy), cfg.altitude_m)]), "A")
    lm = maps["A"].mean.reshape(cfg.n_receivers, -1).T
    c = lambda x: x - x.mean(axis=1, keepdims=True)  # noqa: E731
    return float(np.sqrt(np.mean((c(lm) - c(truth))[inner] ** 2)))


def test_learned_map_recovers_noiseless_field():
    quiet = SMALL.replace(
        antenna_sigma_db=0.0, rician_k_db=80.0, meas_sigma_db=0.0, sensitivity_dbm=-200.0,
        map_ptx_spread_db=0.0, map_claim_r95_m=0.0, map_alt_jitter_m=0.0, altitude_m=150.0,
    )
    assert _centered_rmse(quiet) < 1.0


def test_robust_trimming_limits_poisoning_damage():
    poisoned = SMALL.replace(map_poison_frac=0.2, map_poison_offset_m=150.0, map_claim_r95_m=0.0)
    assert _centered_rmse(poisoned) < _centered_rmse(poisoned.replace(map_robust=False))
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_learn.py -q`
Expected: collection error `ModuleNotFoundError: No module named 'ridbind.maps.learn'`

> **Note:** `test_robust_trimming_limits_poisoning_damage` passes by a small margin (prototype: 1.71 vs 1.78 dB at seed 0; 1.66–1.71 vs 1.69–1.78 over seeds 0–2). Naive random-shift poisoning barely damages maps; that is a finding for M4, not a test to tune.

- [ ] **Step 3: Write `src/ridbind/maps/learn.py` (full file)**

```python
"""Per-receiver radio maps learned from Remote ID traffic at claimed positions."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import gaussian_filter

from ridbind.channel import pathloss
from ridbind.config import SimConfig
from ridbind.detectors.binning import bin_centers, pairwise_diffs, receiver_pairs
from ridbind.maps.training import TrainingFlight


@dataclass
class RadioMap:
    """Received level minus transmit power, per receiver, on a square grid of cell centres."""

    band: str
    res_m: float
    mean: np.ndarray  # (K, n, n) dB
    var: np.ndarray  # (K, n, n) variance of the mean estimate, dB^2
    sigma_d2: float  # per-bin variance of cross-receiver differences not explained by the map

    @property
    def n(self) -> int:
        return self.mean.shape[1]

    def cells(self, xy: np.ndarray) -> np.ndarray:
        """Flat index of the nearest cell for (..., 2) positions; edges are clamped."""
        ij = np.clip(np.rint(np.asarray(xy)[..., :2] / self.res_m).astype(int), 0, self.n - 1)
        return ij[..., 0] * self.n + ij[..., 1]


def grid_axis(cfg: SimConfig) -> np.ndarray:
    return np.arange(0.0, cfg.map_res_m * np.floor(cfg.extent_m / cfg.map_res_m) + 1e-9, cfg.map_res_m)


def model_level(xy: np.ndarray, alt: np.ndarray, rx: np.ndarray, fc_ghz: float) -> np.ndarray:
    """LOS 3GPP level toward each receiver, (n, K); LOS state and shadowing are left to the map."""
    d2 = np.sum((xy[:, None, :2] - rx[None, :, :2]) ** 2, axis=-1)
    d3d = np.sqrt(d2 + (np.asarray(alt)[..., None] - rx[None, :, 2]) ** 2)
    return -pathloss.pl_los(d3d, fc_ghz)


def _residuals(flights, band, cfg, rx):
    """Per-packet residuals after the LOS model and each flight's own power offset."""
    fc = cfg.freq_m_ghz if band == "M" else cfg.freq_a_ghz
    cells, rxs, res, fid = [], [], [], []
    g = cfg.map_res_m
    n = len(grid_axis(cfg))
    for f, fl in enumerate(flights):
        obs = fl.obs_m if band == "M" else fl.obs_a
        if len(obs.t) == 0:
            continue
        pos = fl.claimed.at(obs.t)
        lvl = model_level(pos[:, :2], pos[:, 2], rx, fc)[np.arange(len(obs.t)), obs.rx]
        r = obs.rssi - lvl
        r = r - np.median(r)  # transmit power differs per drone
        ij = np.clip(np.rint(pos[:, :2] / g).astype(int), 0, n - 1)
        cells.append(ij[:, 0] * n + ij[:, 1])
        rxs.append(obs.rx)
        res.append(r)
        fid.append(np.full(len(r), f))
    return np.concatenate(cells), np.concatenate(rxs), np.concatenate(res), np.concatenate(fid)


def _smooth_fit(cells, rxs, res, k, n, sigma_cells, lam):
    s = np.zeros((k, n * n))
    c = np.zeros((k, n * n))
    np.add.at(s, (rxs, cells), res)
    np.add.at(c, (rxs, cells), 1.0)
    s = np.stack([gaussian_filter(x.reshape(n, n), sigma_cells, mode="constant") for x in s])
    c = np.stack([gaussian_filter(x.reshape(n, n), sigma_cells, mode="constant") for x in c])
    return s, c, s / (c + lam)


def learn_band(flights: list[TrainingFlight], holdout: list[TrainingFlight], band: str, cfg: SimConfig, rx: np.ndarray) -> RadioMap:
    k, axis = len(rx), grid_axis(cfg)
    n, sig = len(axis), cfg.map_bandwidth_m / cfg.map_res_m
    cells, rxs, res, fid = _residuals(flights, band, cfg, rx)
    keep = np.ones(len(res), bool)
    for _ in range(2 if cfg.map_robust else 1):
        # Shrinkage toward the LOS model: lam = noise variance / field variance.
        _, _, f0 = _smooth_fit(cells[keep], rxs[keep], res[keep], k, n, sig, 1.0)
        e = res - f0.reshape(k, -1)[rxs, cells]
        s2_e = float(np.var(e[keep]))
        s2_f = max(float(np.var(res[keep])) - s2_e, 0.25)
        _, cnt, fhat = _smooth_fit(cells[keep], rxs[keep], res[keep], k, n, sig, s2_e / s2_f)
        if not cfg.map_robust:
            break
        # Drop flights whose residuals do not fit the map (e.g. false claimed tracks).
        score = np.array([np.median(np.abs(e[fid == f])) if np.any(fid == f) else 0.0 for f in range(len(flights))])
        med = np.median(score)
        mad = 1.4826 * np.median(np.abs(score - med)) + 1e-9
        keep = ~np.isin(fid, np.nonzero(score > med + 3.0 * mad)[0])
    lam = s2_e / s2_f
    gx, gy = np.meshgrid(axis, axis, indexing="ij")
    xy = np.column_stack([gx.ravel(), gy.ravel()])
    fc = cfg.freq_m_ghz if band == "M" else cfg.freq_a_ghz
    base = model_level(xy, np.full(len(xy), cfg.altitude_m), rx, fc).T.reshape(k, n, n)
    rmap = RadioMap(band=band, res_m=cfg.map_res_m, mean=base + fhat, var=s2_e / (cnt + lam), sigma_d2=0.0)
    rmap.sigma_d2 = _sigma_d2(rmap, holdout, band, cfg)
    return rmap


def _sigma_d2(rmap: RadioMap, holdout: list[TrainingFlight], band: str, cfg: SimConfig) -> float:
    """Variance of binned differences around the map at claimed positions, minus map variance."""
    i, j = receiver_pairs(rmap.mean.shape[0])
    mean, var = rmap.mean.reshape(len(rmap.mean), -1), rmap.var.reshape(len(rmap.var), -1)
    tc = bin_centers(cfg.bin_s, cfg.duration_s)
    r2, mv = [], []
    for fl in holdout:
        d = pairwise_diffs(fl.obs_m if band == "M" else fl.obs_a, cfg.bin_s, cfg.duration_s)
        c = rmap.cells(fl.claimed.at(tc))
        e = d - (mean[i][:, c] - mean[j][:, c]).T
        ok = ~np.isnan(e)
        r2.append((e[ok] - np.mean(e[ok])) ** 2 if ok.any() else np.empty(0))
        mv.append((var[i][:, c] + var[j][:, c]).T[ok])
    r2, mv = np.concatenate(r2), np.concatenate(mv)
    return float(max(np.mean(r2) - np.mean(mv), 0.25)) if len(r2) else 4.0


def learn_maps(flights, holdout, cfg: SimConfig, rx: np.ndarray) -> dict[str, RadioMap]:
    return {b: learn_band(flights, holdout, b, cfg, rx) for b in ("M", "A")}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_learn.py -q && .venv/bin/pytest -q`
Expected: `2 passed`, then the full suite passes with no failures

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/maps/learn.py tests/test_learn.py
git commit -m "Learn per-receiver radio maps from claimed-position traffic"
```

---

### Task 4: Map-based detectors

**Files:**
- Create: `src/ridbind/detectors/joint.py`
- Test: `tests/test_joint.py` (replace whole file)

- [ ] **Step 1: Write the test file** — `tests/test_joint.py`

```python
import numpy as np

from ridbind.config import SimConfig
from ridbind.detectors.joint import MapDetector, disk, path_min_costs
from ridbind.maps.learn import RadioMap


def _maps(k=4, n=12, res=10.0, seed=0):
    rng = np.random.default_rng(seed)
    out = {}
    for b in ("M", "A"):
        out[b] = RadioMap(band=b, res_m=res, mean=rng.normal(-80, 6, (k, n, n)), var=np.full((k, n, n), 0.5), sigma_d2=1.0)
    return out


def test_vectorized_nll_matches_per_bin_loop():
    maps = _maps()
    det = MapDetector(maps, SimConfig(map_res_m=10.0, track_vmax_mps=10.0))
    rng = np.random.default_rng(1)
    d = rng.normal(0, 5, (6, det.pred["M"].shape[1]))
    d[2, :3] = np.nan
    d[4] = np.nan
    got, npairs = det.nll(d, "M")
    for b in range(6):
        ok = ~np.isnan(d[b])
        v, e = det.var["M"][:, ok], d[b, ok] - det.pred["M"][:, ok]
        want = 0.5 * np.sum(e**2 / v + np.log(v), axis=1) if ok.any() else np.zeros(len(v))
        assert np.allclose(got[b], want)
        assert npairs[b] == ok.sum()


def test_path_min_costs_respects_speed_limit():
    n = 5
    nll = np.full((2, n * n), 10.0)
    nll[0, 0] = 0.0  # corner cell at t=0
    nll[1, n * n - 1] = 0.0  # opposite corner at t=1
    assert path_min_costs(nll, n, radius=1)[-1] == 10.0  # cannot jump across the grid
    assert path_min_costs(nll, n, radius=10)[-1] == 0.0


def test_joint_statistic_separates_known_tracks():
    # Noiseless: M and A at the true cells of their own maps.
    maps = _maps(k=6, n=15)
    for m in maps.values():
        m.var[:] = 1e-3
        m.sigma_d2 = 0.01
    det = MapDetector(maps, SimConfig(map_res_m=10.0, track_vmax_mps=10.0))
    km = maps["M"].mean.reshape(6, -1)
    ka = maps["A"].mean.reshape(6, -1)
    i, j = np.triu_indices(6, 1)
    path = [17, 18, 19, 20]
    far = [c + 9 for c in path]
    d_m = np.array([km[i, c] - km[j, c] for c in path])
    bound = det.series(d_m, np.array([ka[i, c] - ka[j, c] for c in path]), np.zeros((4, 2)))["joint"]
    apart = det.series(d_m, np.array([ka[i, c] - ka[j, c] for c in far]), np.zeros((4, 2)))["joint"]
    assert abs(bound.sum()) < 1e-6 and apart.sum() > 100.0
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_joint.py -q`
Expected: collection error `ModuleNotFoundError: No module named 'ridbind.detectors.joint'`

> **Note:** `test_vectorized_nll_matches_per_bin_loop` guards the matrix-product form of the likelihood against the direct per-bin loop. In the prototype, vectorizing cut run time 3× with identical detector outputs.

- [ ] **Step 3: Write `src/ridbind/detectors/joint.py` (full file)**

```python
"""Detectors that use learned radio maps."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import minimum_filter

from ridbind.config import SimConfig
from ridbind.detectors.binning import receiver_pairs
from ridbind.maps.learn import RadioMap


def disk(radius: int) -> np.ndarray:
    r = np.arange(-radius, radius + 1)
    return (r[:, None] ** 2 + r[None, :] ** 2) <= radius**2


def path_min_costs(nll: np.ndarray, n: int, radius: int) -> np.ndarray:
    """Minimum cumulative cost over speed-limited grid paths, after each bin.

    The transition allows any move within `radius` cells per bin at zero cost, so
    the dynamic programme is a running minimum filter.
    """
    fp = disk(radius)
    acc = nll[0].reshape(n, n)
    out = [acc.min()]
    for b in range(1, len(nll)):
        acc = nll[b].reshape(n, n) + minimum_filter(acc, footprint=fp, mode="constant", cval=np.inf)
        out.append(acc.min())
    return np.array(out)


class MapDetector:
    def __init__(self, maps: dict[str, RadioMap], cfg: SimConfig):
        self.n = maps["M"].n
        self.radius = int(np.ceil(cfg.track_vmax_mps * cfg.bin_s / cfg.map_res_m))
        self.maps = maps
        k = maps["M"].mean.shape[0]
        i, j = receiver_pairs(k)
        self.pred, self.var = {}, {}
        for b, m in maps.items():
            mean, var = m.mean.reshape(k, -1), m.var.reshape(k, -1)
            self.pred[b] = (mean[i] - mean[j]).T  # (C, P)
            self.var[b] = (var[i] + var[j]).T + m.sigma_d2
        # Terms of sum_p w_p [(d_p - pred_p)^2 / v_p + log v_p], expanded so each bin is a matrix product.
        self._inv_v = {b: 1.0 / v for b, v in self.var.items()}
        self._pred_over_v = {b: self.pred[b] / self.var[b] for b in self.var}
        self._const = {b: self.pred[b] ** 2 / self.var[b] + np.log(self.var[b]) for b in self.var}

    def nll(self, d: np.ndarray, band: str) -> tuple[np.ndarray, np.ndarray]:
        """(n_bins, C) Gaussian negative log-likelihood per cell, and valid-pair counts per bin."""
        w = (~np.isnan(d)).astype(float)
        x = np.where(w > 0, d, 0.0)
        out = 0.5 * ((x**2) @ self._inv_v[band].T - 2.0 * x @ self._pred_over_v[band].T + w @ self._const[band].T)
        return out, w.sum(axis=1).astype(int)

    def series(self, d_m: np.ndarray, d_a: np.ndarray, claimed_m_xy: np.ndarray) -> dict[str, np.ndarray]:
        nm, pm = self.nll(d_m, "M")
        na, pa = self.nll(d_a, "A")
        # Joint test: one shared path (H0) vs. separate paths (H1); per-bin increments
        # of the cumulative gain, so a window mean is proportional to the window total.
        g = path_min_costs(nm + na, self.n, self.radius) - path_min_costs(nm, self.n, self.radius) - path_min_costs(na, self.n, self.radius)
        joint = np.diff(g, prepend=0.0)
        # Fingerprint localization of each emitter, then distance between the fixes.
        res = self.maps["M"].res_m
        both = (pm > 0) & (pa > 0)
        cm, ca = np.argmin(nm, axis=1), np.argmin(na, axis=1)
        dxy = np.column_stack([cm // self.n - ca // self.n, cm % self.n - ca % self.n]) * res
        loc = np.where(both, np.linalg.norm(dxy, axis=1), np.nan)
        # Claim check: does M's signal fit the map at M's own reported position?
        c = self.maps["M"].cells(claimed_m_xy)
        claim = np.where(pm > 0, nm[np.arange(len(c)), c] / np.maximum(pm, 1), np.nan)
        return {"joint": joint, "map_localize": loc, "claim_check": claim}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_joint.py -q && .venv/bin/pytest -q`
Expected: `3 passed`, then the full suite passes with no failures

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/detectors/joint.py tests/test_joint.py
git commit -m "Add joint-path, learned-map localization, and claim-check detectors"
```

---

### Task 5: Engine integration

**Files:**
- Replace: `src/ridbind/experiments/engine.py`
- Replace: `src/ridbind/experiments/common.py`
- Replace: `src/ridbind/experiments/binding_radius.py`
- Replace: `src/ridbind/experiments/sequential.py`
- Test: `tests/test_engine.py` (replace whole file)

- [ ] **Step 1: Write the test file** — `tests/test_engine.py`

```python
import numpy as np
import pytest

from ridbind.config import AttackConfig, SimConfig
from ridbind.detectors.calibration import alarm_rate, threshold
from ridbind.experiments.engine import DETECTORS, Run, simulate, window_stats

SMALL = SimConfig(extent_m=400.0, grid_res_m=4.0, n_receivers=5, duration_s=10.0, localizer_res_m=20.0)


def _runs(n):
    return [Run("null", AttackConfig(), n, 0), Run("far", AttackConfig(kind="follower", sep_m=150.0), n, 1)]


def test_shapes_and_reproducibility():
    a = simulate(SMALL, _runs(6), n_env=2, seed=3)
    b = simulate(SMALL, _runs(6), n_env=2, seed=3)
    for d in DETECTORS:
        assert a["null"][d].shape == (6, 10)
        assert np.array_equal(a["null"][d], b["null"][d], equal_nan=True)


def test_parallel_matches_serial():
    a = simulate(SMALL, _runs(4), n_env=2, seed=3, workers=1)
    b = simulate(SMALL, _runs(4), n_env=2, seed=3, workers=2)
    assert np.array_equal(a["far"]["proposed"], b["far"]["proposed"], equal_nan=True)


def test_streams_differ():
    r = simulate(SMALL, [Run("x", AttackConfig(), 4, 0), Run("y", AttackConfig(), 4, 1)], n_env=1, seed=3)
    assert not np.array_equal(r["x"]["proposed"], r["y"]["proposed"], equal_nan=True)


@pytest.mark.slow
def test_calibrated_false_alarm_rate_holds_on_fresh_nulls():
    cal = simulate(SMALL, [Run("null", AttackConfig(), 600, 0)], n_env=20, seed=11, workers=4)
    fresh = simulate(SMALL, [Run("null", AttackConfig(), 600, 1)], n_env=20, seed=11, workers=4)
    for d in DETECTORS:
        thr = threshold(window_stats(cal["null"][d], SMALL, [10])[:, 0], 0.1, n_min=600)
        rate = alarm_rate(window_stats(fresh["null"][d], SMALL, [10])[:, 0], thr)
        assert 0.05 < rate < 0.15, (d, rate)


def test_trial_envs_match_simulate_order():
    from ridbind.experiments.engine import trial_envs

    e = trial_envs(7, 3)
    assert e.tolist() == [0, 0, 0, 1, 1, 2, 2]
    r = simulate(SMALL, [Run("x", AttackConfig(), 7, 0)], n_env=3, seed=3)
    assert r["x"]["proposed"].shape[0] == len(e)


def test_map_detectors_appear_only_when_maps_are_trained():
    from ridbind.experiments.engine import MAP_DETECTORS, detector_names

    assert detector_names(SMALL) == DETECTORS
    cfg = SMALL.replace(map_n_train=5, map_n_holdout=2, map_res_m=20.0, map_bandwidth_m=20.0)
    assert detector_names(cfg) == DETECTORS + MAP_DETECTORS
    r = simulate(cfg, _runs(2), n_env=1, seed=3)
    for d in DETECTORS + MAP_DETECTORS:
        assert r["far"][d].shape == (2, 10)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_engine.py -q`
Expected: `1 failed` — `ImportError: cannot import name 'MAP_DETECTORS'`

- [ ] **Step 3: Write `src/ridbind/experiments/engine.py` (full file)**

```python
"""Trial generation shared by all experiments."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np

from ridbind.channel.antenna import random_pattern
from ridbind.channel.simulate import observe
from ridbind.config import AttackConfig, SimConfig
from ridbind.detectors.binning import bin_centers, pairwise_diffs
from ridbind.detectors.joint import MapDetector
from ridbind.detectors.localize import Localizer, track_distance_series
from ridbind.detectors.statistics import consistency_series, oracle_series, window_stat
from ridbind.maps.learn import learn_maps
from ridbind.maps.training import claimed_track, training_flights
from ridbind.scenario.environment import Environment, make_environment
from ridbind.trajectories.attacks import module_trajectory
from ridbind.trajectories.paths import random_waypoints, waypoint_path

DETECTORS = ("proposed", "baseline", "oracle")
MAP_DETECTORS = ("joint", "map_localize", "claim_check")


def detector_names(cfg: SimConfig) -> tuple[str, ...]:
    return DETECTORS + (MAP_DETECTORS if cfg.map_n_train > 0 else ())


@dataclass(frozen=True)
class Run:
    """A batch of trials under one hypothesis. `stream` keeps its random draws distinct."""

    name: str
    attack: AttackConfig
    n_trials: int
    stream: int


def run_trial(rng, env: Environment, cfg: SimConfig, attack: AttackConfig, localizer: Localizer, mapdet: MapDetector | None = None) -> dict:
    """Per-bin series for each detector from one simulated flight."""
    wps = random_waypoints(rng, cfg.extent_m, cfg.n_waypoints, cfg.altitude_m)
    drone = waypoint_path(wps, cfg.speed_mps, cfg.dt_s, cfg.duration_s)
    module = module_trajectory(rng, drone, attack, cfg)
    obs_a = observe(rng, env, cfg, drone, "A", random_pattern(rng, cfg.antenna_sigma_db))
    obs_m = observe(rng, env, cfg, module, "M", random_pattern(rng, cfg.antenna_sigma_db), attack.ptx_jitter_db)
    d_m = pairwise_diffs(obs_m, cfg.bin_s, cfg.duration_s)
    d_a = pairwise_diffs(obs_a, cfg.bin_s, cfg.duration_s)
    out = {
        "proposed": consistency_series(d_m, d_a),
        "baseline": track_distance_series(localizer.locate(d_m), localizer.locate(d_a)),
        "oracle": oracle_series(env, cfg, drone, d_m),
    }
    if mapdet is not None:
        # The module reports its own (true) position with Remote ID error.
        claimed = claimed_track(rng, module, cfg).at(bin_centers(cfg.bin_s, cfg.duration_s))
        out.update(mapdet.series(d_m, d_a, claimed[:, :2]))
    return out


def _split(n: int, parts: int) -> np.ndarray:
    out = np.full(parts, n // parts)
    out[: n % parts] += 1
    return out


def trial_envs(n_trials: int, n_env: int) -> np.ndarray:
    """Environment index of each trial, in the order `simulate` returns them."""
    return np.repeat(np.arange(n_env), _split(n_trials, n_env))


def _env_job(args):
    cfg, runs, seed, env_idx, n_env = args
    env_rng = np.random.default_rng(np.random.SeedSequence([seed, env_idx]))
    env = make_environment(env_rng, cfg)
    rx_known = env.rx.copy()
    if cfg.rx_pos_error_m > 0:
        # The localizer only knows the surveyed receiver positions.
        rx_known[:, :2] += env_rng.normal(0, cfg.rx_pos_error_m, size=(len(env.rx), 2))
    loc = Localizer(rx_known, cfg, cfg.altitude_m)
    mapdet = None
    if cfg.map_n_train > 0:
        # Maps are learned once per site from its routine traffic, before any test flight.
        train_rng = np.random.default_rng(np.random.SeedSequence([seed, env_idx, 999_999]))
        flights = training_flights(train_rng, env, cfg, cfg.map_n_train)
        holdout = training_flights(train_rng, env, cfg.replace(map_poison_frac=0.0), cfg.map_n_holdout)
        mapdet = MapDetector(learn_maps(flights, holdout, cfg, rx_known), cfg)
    result = {}
    for run in runs:
        n = int(_split(run.n_trials, n_env)[env_idx])
        rng = np.random.default_rng(np.random.SeedSequence([seed, env_idx, run.stream]))
        out = [run_trial(rng, env, cfg, run.attack, loc, mapdet) for _ in range(n)]
        n_bins = int(np.ceil(cfg.duration_s / cfg.bin_s))
        result[run.name] = {
            d: np.stack([o[d] for o in out]) if out else np.empty((0, n_bins)) for d in detector_names(cfg)
        }
    return result


def simulate(cfg: SimConfig, runs: list[Run], n_env: int, seed: int, workers: int = 1) -> dict:
    """{run name: {detector: (n_trials, n_bins) series}}.

    Each environment is built once and shared by every run, so hypotheses are
    compared on the same receiver layouts and radio maps.
    """
    jobs = [(cfg, runs, seed, e, n_env) for e in range(n_env)]
    if workers > 1:
        with ProcessPoolExecutor(workers) as ex:
            parts = list(ex.map(_env_job, jobs))
    else:
        parts = [_env_job(j) for j in jobs]
    return {
        r.name: {d: np.concatenate([p[r.name][d] for p in parts]) for d in detector_names(cfg)} for r in runs
    }


def window_stats(series: np.ndarray, cfg: SimConfig, windows_s) -> np.ndarray:
    """(n_trials, n_windows) mean of each series over the first T seconds."""
    return np.array([[window_stat(s, cfg, w) for w in windows_s] for s in series]).reshape(len(series), len(windows_s))
```

- [ ] **Step 4: Write `src/ridbind/experiments/common.py` (full file)**

```python
"""Shared pieces of experiment specs."""
from __future__ import annotations

import numpy as np

from ridbind.config import AttackConfig, SimConfig, attack_config_from_dict, sim_config_from_dict
from ridbind.detectors.calibration import alarm_rate, bootstrap_rate_interval, threshold, wilson_interval
from ridbind.experiments.engine import window_stats


def base_and_attack(spec: dict) -> tuple[SimConfig, AttackConfig]:
    return sim_config_from_dict(spec.get("base", {})), attack_config_from_dict(spec.get("attack", {}))


def null_attack(attack: AttackConfig) -> AttackConfig:
    # Under H0 the module is on the airframe but its power can still be modulated.
    return AttackConfig(kind="bound", ptx_jitter_db=attack.ptx_jitter_db)


def thresholds(null_series: dict, cfg: SimConfig, windows, p_fa: float, n_min: int) -> dict:
    """{detector: [threshold per window]}."""
    out = {}
    for d in null_series:
        w = window_stats(null_series[d], cfg, windows)
        out[d] = [threshold(w[:, i], p_fa, n_min) for i in range(len(windows))]
    return out


def rates(
    series: dict,
    cfg: SimConfig,
    windows,
    thr: dict,
    *,
    null_series: dict,
    env_null,
    env_test,
    paired: bool,
    p_fa: float,
    n_boot: int = 400,
) -> dict:
    """{detector: [{rate, ci, ci_iid, n} per window]} of alarms at the given thresholds.

    `ci` is the environment-cluster bootstrap interval that also re-estimates the
    threshold from `null_series`; `ci_iid` is the Wilson interval, which treats
    trials as independent and the threshold as known, and is too narrow here.
    """
    out = {}
    for d in series:
        w = window_stats(series[d], cfg, windows)
        nw = window_stats(null_series[d], cfg, windows)
        row = []
        for i in range(len(windows)):
            r = alarm_rate(w[:, i], thr[d][i])
            n = w.shape[0]
            ci = bootstrap_rate_interval(nw[:, i], env_null, w[:, i], env_test, p_fa, paired=paired, n_boot=n_boot, seed=i)
            row.append({"rate": r, "ci": ci, "ci_iid": wilson_interval(int(round(r * n)), n), "n": n})
        out[d] = row
    return out


def finite_or_none(x: float):
    return None if not np.isfinite(x) else float(x)
```

- [ ] **Step 5: Write `src/ridbind/experiments/binding_radius.py` (full file)**

```python
"""E2: smallest decoy separation detected at the target P_D, per detector and window."""
from __future__ import annotations

import argparse
import dataclasses

import numpy as np

from ridbind.config import load_yaml
from ridbind.experiments.common import base_and_attack, null_attack, rates, thresholds
from ridbind.experiments.engine import Run, simulate, trial_envs
from ridbind.experiments.io import make_run_dir, write_json


def binding_radius(seps, pd, target: float) -> float:
    """First separation where P_D reaches target, interpolated in log separation.

    Returns inf if the target is never reached and seps[0] if it is reached at once.
    """
    seps, pd = np.asarray(seps, float), np.asarray(pd, float)
    hit = np.nonzero(pd >= target)[0]
    if len(hit) == 0:
        return float("inf")
    i = hit[0]
    if i == 0:
        return float(seps[0])
    s0, s1, p0, p1 = seps[i - 1], seps[i], pd[i - 1], pd[i]
    f = (target - p0) / (p1 - p0)
    if s0 <= 0:
        return float(s0 + f * (s1 - s0))
    return float(np.exp(np.log(s0) + f * (np.log(s1) - np.log(s0))))


def evaluate_config(cfg, attack, spec: dict, workers: int) -> dict:
    seps, windows = spec["seps_m"], spec["windows_s"]
    runs = [Run("null", null_attack(attack), spec["n_null"], 0)]
    runs += [Run(f"sep_{s}", attack.replace(sep_m=float(s)), spec["n_alt"], i + 1) for i, s in enumerate(seps)]
    res = simulate(cfg, runs, spec["n_env"], spec["seed"], workers)
    thr = thresholds(res["null"], cfg, windows, spec["p_fa"], spec.get("n_min", 2000))
    env_null, env_alt = trial_envs(spec["n_null"], spec["n_env"]), trial_envs(spec["n_alt"], spec["n_env"])
    # Null and attack runs share environments, so the bootstrap resamples them jointly.
    per_sep = {
        s: rates(res[f"sep_{s}"], cfg, windows, thr, null_series=res["null"], env_null=env_null, env_test=env_alt, paired=True, p_fa=spec["p_fa"])
        for s in seps
    }
    out = {}
    for d in thr:
        det = {"threshold": thr[d], "windows": []}
        for i, w in enumerate(windows):
            pd = [per_sep[s][d][i]["rate"] for s in seps]
            lo = [per_sep[s][d][i]["ci"][0] for s in seps]
            hi = [per_sep[s][d][i]["ci"][1] for s in seps]
            det["windows"].append(
                {
                    "window_s": w,
                    "pd": pd,
                    "pd_ci_lo": lo,
                    "pd_ci_hi": hi,
                    "radius_m": binding_radius(seps, pd, spec["target_pd"]),
                    # Upper P_D bound gives the optimistic (small) radius.
                    "radius_ci_m": [binding_radius(seps, hi, spec["target_pd"]), binding_radius(seps, lo, spec["target_pd"])],
                }
            )
        out[d] = det
    return out


def sweep_points(base, sweep: dict):
    """The base config, then one-at-a-time changes along each sweep axis."""
    pts = [("base", None, base)]
    for axis, values in sweep.items():
        for v in values:
            if getattr(base, axis) != v:
                pts.append((axis, v, base.replace(**{axis: v})))
    return pts


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config")
    ap.add_argument("--out", default="results/e2")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args(argv)
    spec = load_yaml(args.config)
    base, attack = base_and_attack(spec)
    out_dir = make_run_dir(args.out, "e2", spec)
    entries = []
    for axis, value, cfg in sweep_points(base, spec.get("sweep", {})):
        r = evaluate_config(cfg, attack, spec, args.workers)
        entries.append({"axis": axis, "value": value, "cfg": dataclasses.asdict(cfg), "results": r})
        radii = {d: round(r[d]["windows"][-1]["radius_m"], 1) for d in r}
        print(f"{axis}={value}: radius at {spec['windows_s'][-1]} s {radii}", flush=True)
        write_json(out_dir / "summary.json", {"seps_m": spec["seps_m"], "windows_s": spec["windows_s"], "entries": entries})
    print(f"wrote {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Write `src/ridbind/experiments/sequential.py` (full file)**

```python
"""E3: time to decision with a CUSUM on standardized per-bin detector series."""
from __future__ import annotations

import argparse

import numpy as np

from ridbind.config import attack_config_from_dict, load_yaml
from ridbind.experiments.common import base_and_attack, null_attack
from ridbind.experiments.engine import Run, detector_names, simulate
from ridbind.experiments.io import make_run_dir, write_json


def cusum_paths(series: np.ndarray, mu0: float, sd0: float, drift: float) -> np.ndarray:
    """S_b = max(0, S_{b-1} + (x_b - mu0)/sd0 - drift); a missing bin leaves S unchanged."""
    z = (series - mu0) / sd0 - drift
    s = np.zeros_like(series)
    prev = np.zeros(series.shape[0])
    for b in range(series.shape[1]):
        step = np.where(np.isnan(z[:, b]), 0.0, z[:, b])
        prev = np.where(np.isnan(z[:, b]), prev, np.maximum(0.0, prev + step))
        s[:, b] = prev
    return s


def first_alarm_s(paths: np.ndarray, h: float, bin_s: float) -> np.ndarray:
    hit = paths > h
    t = (np.argmax(hit, axis=1) + 1) * bin_s
    return np.where(hit.any(axis=1), t, np.inf)


def evaluate(spec: dict, workers: int) -> dict:
    base, attack = base_and_attack(spec)
    attacks = [(a["name"], attack_config_from_dict(a["attack"])) for a in spec["attacks"]]
    runs = [Run("null_fit", null_attack(attack), spec["n_null"] // 2, 0), Run("null_cal", null_attack(attack), spec["n_null"] // 2, 1)]
    runs += [Run(name, a, spec["n_alt"], i + 2) for i, (name, a) in enumerate(attacks)]
    res = simulate(base, runs, spec["n_env"], spec["seed"], workers)
    out = {}
    for d in detector_names(base):
        fit = res["null_fit"][d]
        mu0, sd0 = float(np.nanmean(fit)), float(np.nanstd(fit))
        cal = cusum_paths(res["null_cal"][d], mu0, sd0, spec["drift"])
        h = float(np.quantile(cal.max(axis=1), 1.0 - spec["p_fa"], method="higher"))
        det = {"mu0": mu0, "sd0": sd0, "h": h, "attacks": {}}
        for name, _ in attacks:
            ttd = first_alarm_s(cusum_paths(res[name][d], mu0, sd0, spec["drift"]), h, base.bin_s)
            found = np.isfinite(ttd)
            det["attacks"][name] = {
                "frac_detected": float(found.mean()),
                "median_ttd_s": float(np.median(ttd)) if found.mean() >= 0.5 else None,
                "median_ttd_detected_s": float(np.median(ttd[found])) if found.any() else None,
            }
        out[d] = det
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config")
    ap.add_argument("--out", default="results/e3")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args(argv)
    spec = load_yaml(args.config)
    out_dir = make_run_dir(args.out, "e3", spec)
    r = evaluate(spec, args.workers)
    write_json(out_dir / "summary.json", r)
    for d in detector_names(base):
        print(d, {k: v["frac_detected"] for k, v in r[d]["attacks"].items()})
    print(f"wrote {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 7: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_engine.py -q && .venv/bin/pytest -q`
Expected: `6 passed`, then the full suite passes with no failures

- [ ] **Step 8: Commit**

```bash
git add src/ridbind/experiments/engine.py src/ridbind/experiments/common.py src/ridbind/experiments/binding_radius.py src/ridbind/experiments/sequential.py tests/test_engine.py
git commit -m "Learn maps per environment and emit map-based detector series"
```

---

### Task 6: Pivot verdict

**Files:**
- Replace: `src/ridbind/experiments/verdict.py`
- Test: `tests/test_verdict.py` (replace whole file)

- [ ] **Step 1: Write the test file** — `tests/test_verdict.py`

```python
import json
import math

from ridbind.experiments.verdict import ratio_check, verdict


def test_ratio_check():
    assert ratio_check(20.0, 50.0, 2.0) == (2.5, True)
    assert ratio_check(30.0, 50.0, 2.0)[1] is False
    assert ratio_check(math.inf, math.inf, 2.0)[1] is False
    assert ratio_check(20.0, math.inf, 2.0) == (math.inf, True)


def test_verdict_reads_base_and_rho_los_entries():
    def entry(axis, rho, rp, rb):
        w = lambda r: {"windows": [{"radius_m": r}]}  # noqa: E731
        res = {"proposed": w(rp), "baseline": w(rb), "oracle": w(1.0)}
        return {"axis": axis, "value": None if axis == "base" else rho, "cfg": {"rho_los": rho}, "results": res}

    summary = {
        "windows_s": [30],
        "entries": [entry("base", 0.0, 90, 120), entry("rho_los", 0.3, 40, 60), entry("rho_los", 0.6, 20, 60), entry("n_receivers", 0.0, 1, 1)],
    }
    v = verdict(json.loads(json.dumps(summary)), 30, 2.0)
    assert [r["rho_los"] for r in v["rows"]] == [0.0, 0.3, 0.6]
    assert v["pass"] is False and v["break_even_rho_los"] == 0.6


def test_map_verdict_applies_all_three_conditions():
    from ridbind.experiments.verdict import map_verdict

    def summary(joint, oracle, loc):
        w = lambda r: {"windows": [{"radius_m": r}]}  # noqa: E731
        res = {"joint": w(joint), "oracle": w(oracle), "map_localize": w(loc)}
        cfg = {"map_n_train": 300, "map_claim_r95_m": 30.0, "map_poison_frac": 0.0}
        return {"windows_s": [30], "entries": [{"axis": "base", "value": None, "cfg": cfg, "results": res}]}

    assert map_verdict(summary(80.0, 50.0, 120.0), 30, 100.0, 2.0)["pass"] is True
    assert map_verdict(summary(110.0, 60.0, 200.0), 30, 100.0, 2.0)["checks"]["radius_le_max"] is False
    assert map_verdict(summary(90.0, 40.0, 200.0), 30, 100.0, 2.0)["checks"]["within_oracle_factor"] is False
    assert map_verdict(summary(90.0, 50.0, 90.0), 30, 100.0, 2.0)["checks"]["beats_map_localize"] is False
    assert map_verdict(summary(math.inf, 50.0, math.inf), 30, 100.0, 2.0)["pass"] is False
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_verdict.py -q`
Expected: `1 failed` — `ImportError: cannot import name 'map_verdict'`

- [ ] **Step 3: Write `src/ridbind/experiments/verdict.py` (full file)**

```python
"""Kill criterion: proposed binding radius must be at least `factor` times smaller than the baseline's."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from ridbind.config import sim_config_from_dict


def ratio_check(r_proposed: float, r_baseline: float, factor: float) -> tuple[float, bool]:
    if not math.isfinite(r_proposed):
        return (float("nan"), False)  # the proposed test never reached the target P_D
    if r_proposed == 0:
        return (float("inf"), r_baseline > 0)
    ratio = r_baseline / r_proposed
    return (ratio, ratio >= factor)


def verdict(summary: dict, window_s: float, factor: float) -> dict:
    wi = summary["windows_s"].index(window_s)
    rows = []
    for e in summary["entries"]:
        if e["axis"] not in ("base", "rho_los"):
            continue
        rp = e["results"]["proposed"]["windows"][wi]["radius_m"]
        rb = e["results"]["baseline"]["windows"][wi]["radius_m"]
        ratio, ok = ratio_check(rp, rb, factor)
        rows.append({"rho_los": e["cfg"]["rho_los"], "base": e["axis"] == "base", "r_proposed": rp, "r_baseline": rb, "ratio": ratio, "pass": ok})
    rows.sort(key=lambda r: r["rho_los"])
    base = next(r for r in rows if r["base"])
    # Break-even: the lowest swept rho_los from which the criterion holds at every higher value.
    break_even = None
    for i, r in enumerate(rows):
        if all(x["pass"] for x in rows[i:]):
            break_even = r["rho_los"]
            break
    return {"window_s": window_s, "factor": factor, "pass": base["pass"], "break_even_rho_los": break_even, "rows": rows}


def map_verdict(summary: dict, window_s: float, r_max: float, oracle_factor: float) -> dict:
    """Pivot kill criterion (radio-map spec §5), evaluated at the base config."""
    wi = summary["windows_s"].index(window_s)
    base = next(e for e in summary["entries"] if e["axis"] == "base")
    r = {d: base["results"][d]["windows"][wi]["radius_m"] for d in ("joint", "oracle", "map_localize")}
    checks = {
        "radius_le_max": r["joint"] <= r_max,
        "within_oracle_factor": r["joint"] <= oracle_factor * r["oracle"],
        "beats_map_localize": r["joint"] < r["map_localize"],
    }
    used = {k: base["cfg"].get(k) for k in ("map_n_train", "map_claim_r95_m", "map_poison_frac")}
    return {"window_s": window_s, "r_max": r_max, "oracle_factor": oracle_factor, "config": used, "radii": r, "checks": checks, "pass": all(checks.values())}


def map_markdown(v: dict) -> str:
    head = "PASS" if v["pass"] else "FAIL"
    r = v["radii"]
    lines = [
        f"# Radio-map kill-criterion verdict: {head}",
        "",
        f"At T = {v['window_s']} s, base config {v['config']} (spec §5 requires map_n_train 300, map_claim_r95_m 30, map_poison_frac 0):",
        "",
        "| condition | value | pass |",
        "|---|---|---|",
        f"| joint radius ≤ {v['r_max']:g} m | {r['joint']:.1f} m | {v['checks']['radius_le_max']} |",
        f"| joint ≤ {v['oracle_factor']:g}× oracle ({r['oracle']:.1f} m) | {r['joint']:.1f} m | {v['checks']['within_oracle_factor']} |",
        f"| joint < learned-map localize-then-compare ({r['map_localize']:.1f} m) | {r['joint']:.1f} m | {v['checks']['beats_map_localize']} |",
    ]
    if not v["pass"]:
        lines += ["", "Per spec: retire RSSI binding; next spec is timing-based binding with synchronized receivers."]
    return "\n".join(lines) + "\n"


def to_markdown(v: dict, rho_los: float, rho_nlos: float) -> str:
    head = "PASS" if v["pass"] else "FAIL"
    lines = [
        f"# Kill-criterion verdict: {head}",
        "",
        f"Criterion: at the literature-based rho_los = {rho_los}, rho_nlos = {rho_nlos}, the proposed binding radius "
        f"must be at least {v['factor']}x smaller than localize-then-compare, at T = {v['window_s']} s.",
        "",
        f"Break-even rho_los (criterion holds from here upward): {v['break_even_rho_los']}",
        "",
        "| rho_los | proposed radius (m) | baseline radius (m) | ratio | pass |",
        "|---|---|---|---|---|",
    ]
    for r in v["rows"]:
        name = f"{r['rho_los']} (base)" if r["base"] else f"{r['rho_los']}"
        lines.append(f"| {name} | {r['r_proposed']:.1f} | {r['r_baseline']:.1f} | {r['ratio']:.2f} | {r['pass']} |")
    if not v["pass"]:
        lines += ["", "Pivot per spec: same-band emitter pairs, or TDOA with synchronized receivers. Do not tune the detector to pass."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("summary", help="results/e2/<run>/summary.json")
    ap.add_argument("--window-s", type=float, default=30.0)
    ap.add_argument("--factor", type=float, default=2.0)
    ap.add_argument("--mode", choices=("binding", "map"), default="binding")
    ap.add_argument("--r-max", type=float, default=100.0, help="map mode: radius bar in metres")
    args = ap.parse_args(argv)
    path = Path(args.summary)
    summary = json.loads(path.read_text())
    if args.mode == "map":
        md = map_markdown(map_verdict(summary, args.window_s, args.r_max, args.factor))
        (path.parent / "verdict_map.md").write_text(md)
        print(md)
        return
    spec = json.loads((path.parent / "config.json").read_text())["spec"]
    v = verdict(summary, args.window_s, args.factor)
    base = sim_config_from_dict(spec.get("base", {}))
    md = to_markdown(v, base.rho_los, base.rho_nlos)
    (path.parent / "verdict.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_verdict.py -q && .venv/bin/pytest -q`
Expected: `3 passed`, then the full suite passes with no failures

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/experiments/verdict.py tests/test_verdict.py
git commit -m "Add pre-registered radio-map kill criterion (--mode map)"
```

---

### Task 7: Six-detector figures

**Files:**
- Replace: `src/ridbind/experiments/plots.py`

The plots now:
- skip detectors absent from a summary, so P3 summaries still plot;
- switch from direct labels to a legend beyond four series;
- widen the radius figure when its legend is outside;
- put `map_n_train` on a log axis ticked at the swept values.

The colors are dataviz slots 1–6. They passed the validator for CVD separation. Aqua, yellow, and magenta are below 3:1 contrast, so every line keeps a distinct marker.

- [ ] **Step 1: Write `src/ridbind/experiments/plots.py` (full file)**

```python
"""Figures from E2 summaries: P_D vs separation, and binding radius along a sweep axis."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, NullLocator, ScalarFormatter  # noqa: E402

# Categorical slots 1-6 of the dataviz reference palette, validated for CVD
# separation. Aqua, yellow, and magenta are below 3:1 contrast, so every line
# also gets a direct label and a distinct marker.
STYLE = {
    "proposed": {"color": "#2a78d6", "marker": "o", "label": "Cross-receiver consistency (P3)"},
    "baseline": {"color": "#eb6834", "marker": "s", "label": "Localize-then-compare (model)"},
    "oracle": {"color": "#1baf7a", "marker": "^", "label": "Oracle (true radio map)"},
    "joint": {"color": "#eda100", "marker": "D", "label": "Joint path test (learned maps)"},
    "map_localize": {"color": "#e87ba4", "marker": "v", "label": "Localize-then-compare (learned maps)"},
    "claim_check": {"color": "#008300", "marker": "P", "label": "Claim check (learned maps)"},
}
INK, MUTED, GRID = "#1f1f1e", "#6b6a64", "#e4e3dd"
# Vertical label offsets (points) so direct labels of coinciding lines stay readable.
LABEL_DY = {"proposed": 9, "baseline": 0, "oracle": -9, "joint": 18, "map_localize": -18, "claim_check": -27}
# Beyond four series, direct labels collide; the legend and markers carry identity.
MAX_DIRECT_LABELS = 4


def _axes_style(ax):
    ax.grid(True, color=GRID, linewidth=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelcolor=INK)


def plot_pd_curves(summary: dict, entry: int, target_pd: float, out: Path) -> None:
    seps, windows = summary["seps_m"], summary["windows_s"]
    res = summary["entries"][entry]["results"]
    fig, axes = plt.subplots(1, len(windows), figsize=(4.2 * len(windows), 3.6), sharey=True)
    for ax, (wi, w) in zip(axes, enumerate(windows)):
        for d, st in STYLE.items():
            if d not in res:
                continue
            r = res[d]["windows"][wi]
            ax.fill_between(seps, r["pd_ci_lo"], r["pd_ci_hi"], color=st["color"], alpha=0.12, linewidth=0)
            ax.plot(seps, r["pd"], color=st["color"], marker=st["marker"], markersize=6, linewidth=1.5)
            if len(res) <= MAX_DIRECT_LABELS:
                ax.annotate(d, (seps[-1], r["pd"][-1]), xytext=(4, LABEL_DY[d]), textcoords="offset points", color=INK, fontsize=8, va="center")
        ax.axhline(target_pd, color=MUTED, linestyle="--", linewidth=0.8)
        ax.set_xscale("symlog", linthresh=2)
        ax.set_xlim(0, max(seps) * 1.05)
        ax.xaxis.set_major_locator(FixedLocator(seps))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.set_ylim(0, 1.02)
        ax.set_title(f"T = {w:g} s", color=INK, fontsize=10)
        ax.set_xlabel("Module carrier separation d (m)", color=INK)
        _axes_style(ax)
    axes[0].set_ylabel("Detection rate P_D", color=INK)
    handles = [plt.Line2D([], [], color=s["color"], marker=s["marker"], label=s["label"]) for d, s in STYLE.items() if d in res]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.08 if len(handles) <= 3 else 0.14, 1, 1))
    fig.savefig(out, dpi=200)
    plt.close(fig)


def plot_radius_sweep(summary: dict, axis: str, window_s: float, out: Path) -> None:
    wi = summary["windows_s"].index(window_s)
    cap = max(summary["seps_m"])
    # The base point sits on every sweep line.
    pts = [e for e in summary["entries"] if e["axis"] in (axis, "base")]
    wide = len(pts[0]["results"]) > MAX_DIRECT_LABELS
    fig, ax = plt.subplots(figsize=(7.6 if wide else 4.8, 3.6))
    for k, (d, st) in enumerate(STYLE.items()):
        if d not in pts[0]["results"]:
            continue
        xs, ys, unreached = [], [], []
        for e in pts:
            r = e["results"][d]["windows"][wi]["radius_m"]
            xs.append(e["cfg"][axis])
            # Unreached radii sit above the largest tested separation, staggered per
            # detector so coinciding hollow markers stay visible.
            ys.append(r if math.isfinite(r) else cap * (1.1 + 0.1 * k))
            unreached.append(not math.isfinite(r))
        order = sorted(range(len(xs)), key=lambda i: xs[i])
        xs, ys, unreached = [xs[i] for i in order], [ys[i] for i in order], [unreached[i] for i in order]
        ax.plot(xs, ys, color=st["color"], linewidth=1.5)
        for x, y, u in zip(xs, ys, unreached):
            ax.plot(x, y, marker=st["marker"], markersize=7, color=st["color"], markerfacecolor="white" if u else st["color"])
        if len(pts[0]["results"]) <= MAX_DIRECT_LABELS:
            ax.annotate(d, (xs[-1], ys[-1]), xytext=(4, LABEL_DY[d]), textcoords="offset points", color=INK, fontsize=8, va="center")
    ax.axhline(cap, color=MUTED, linestyle=":", linewidth=0.8)
    if len(pts[0]["results"]) > MAX_DIRECT_LABELS:
        ax.legend(
            handles=[plt.Line2D([], [], color=s["color"], marker=s["marker"], label=s["label"]) for d, s in STYLE.items() if d in pts[0]["results"]],
            fontsize=7, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0),
        )
    ax.set_yscale("log")
    if axis == "map_n_train":
        ax.set_xscale("log")  # training volume spans 10-1000 flights
        ax.xaxis.set_major_locator(FixedLocator(sorted({e["cfg"][axis] for e in pts})))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.set_minor_formatter(ScalarFormatter())
    ax.set_xlabel(axis, color=INK)
    ax.set_ylabel(f"Binding radius at T = {window_s:g} s (m)", color=INK)
    ax.set_title(f"Hollow marker above dotted line: P_D target not reached by {cap:g} m", color=MUTED, fontsize=8)
    _axes_style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("summary")
    ap.add_argument("--target-pd", type=float, default=0.9)
    ap.add_argument("--window-s", type=float, default=30.0)
    args = ap.parse_args(argv)
    path = Path(args.summary)
    summary = json.loads(path.read_text())
    fig_dir = path.parent / "figures"
    fig_dir.mkdir(exist_ok=True)
    plot_pd_curves(summary, 0, args.target_pd, fig_dir / "pd_vs_separation_base.png")
    for axis in sorted({e["axis"] for e in summary["entries"]} - {"base"}):
        plot_radius_sweep(summary, axis, args.window_s, fig_dir / f"radius_vs_{axis}.png")
    print(f"wrote figures to {fig_dir}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Re-plot the P3 summary to confirm backward compatibility**

Run: `.venv/bin/python -m ridbind.experiments.plots results/e2/e2_bd2dc8e2a8/summary.json --window-s 30`
Expected: `wrote figures to results/e2/e2_bd2dc8e2a8/figures`. Three-detector figures keep their direct labels.

- [ ] **Step 3: Commit**

```bash
git add src/ridbind/experiments/plots.py
git commit -m "Plot six detectors with legend beyond four series"
```

---

### Task 8: Smoke config and end-to-end smoke run

**Files:**
- Create: `configs/smoke/m_radius.yaml`

- [ ] **Step 1: Write `configs/smoke/m_radius.yaml`**

```yaml
base: {extent_m: 400.0, grid_res_m: 4.0, n_receivers: 5, duration_s: 20.0, localizer_res_m: 20.0, map_n_train: 20, map_n_holdout: 5, map_res_m: 10.0, map_bandwidth_m: 10.0}
attack: {kind: follower}
sweep: {map_n_train: [10], map_poison_frac: [0.2]}
seps_m: [0, 40, 160]
windows_s: [10, 20]
p_fa: 0.1
target_pd: 0.9
n_null: 60
n_alt: 30
n_env: 3
n_min: 50
seed: 1
```

- [ ] **Step 2: Run the pipeline**

```bash
P=.venv/bin/python
$P -m ridbind.experiments.binding_radius configs/smoke/m_radius.yaml --out results/smoke_m --workers 3
R=$(ls -d results/smoke_m/e2_* | tail -1)
$P -m ridbind.experiments.verdict $R/summary.json --mode map --window-s 20
$P -m ridbind.experiments.plots $R/summary.json --window-s 20
```
Expected:
- three `radius at 20 s` lines, each listing six detectors;
- a `# Radio-map kill-criterion verdict:` table whose header shows the config actually used (`map_n_train: 20`);
- figures `pd_vs_separation_base.png`, `radius_vs_map_n_train.png`, and `radius_vs_map_poison_frac.png`.

Smoke numbers are meaningless.

- [ ] **Step 3: Look at the figures**

Check that the legend lists six detectors without overlapping the axes, and that the `map_n_train` axis shows ticks 10 and 20.

- [ ] **Step 4: Run the full suite and commit**

Run: `.venv/bin/pytest -q`
Expected: `59 passed`

```bash
git add configs/smoke/m_radius.yaml
git commit -m "Add radio-map smoke config"
```

---

### Task 9: Full configs and M5 calibration validity

**Files:**
- Create: `configs/m1_m4_radius.yaml`, `configs/m5_calibration.yaml`

- [ ] **Step 1: Write `configs/m1_m4_radius.yaml`**

```yaml
# M1-M4: binding radius with learned radio maps vs. training volume, claim error, and poisoning.
# Base point = spec §5 kill-criterion config (N_train 300, claim r95 30 m, no poisoning); also M2.
base: {map_n_train: 300}
attack: {kind: follower, lag_s: 0.0, jitter_m: 0.0}
sweep:
  map_n_train: [10, 30, 100, 1000]
  map_claim_r95_m: [0.0, 10.0]
  map_poison_frac: [0.05, 0.1, 0.2]
seps_m: [0, 5, 10, 20, 40, 80, 160, 320]
windows_s: [10, 30, 60]
p_fa: 0.01
target_pd: 0.9
n_null: 4000
n_alt: 300
n_env: 400
n_min: 2000
seed: 20261110
```

- [ ] **Step 2: Write `configs/m5_calibration.yaml`**

```yaml
# M5: calibration validity with learned maps (E1 suite); maps are learned in each test world.
name: m5_calibration
base: {map_n_train: 300}
attack: {kind: follower}
seps_m: []
windows_s: [10, 30, 60]
p_fa: 0.01
n_null: 4000
n_alt: 0
n_env: 400
n_min: 2000
seed: 20261111
tests:
  - {name: control, overrides: {}}
  - {name: decorr_10m, overrides: {shadow_decorr_m: 10.0, los_decorr_m: 10.0}}
  - {name: decorr_50m, overrides: {shadow_decorr_m: 50.0, los_decorr_m: 50.0}}
  - {name: logdist_pathloss, overrides: {pl_model: logdist}}
  - {name: rayleigh_like_fading, overrides: {rician_k_db: 0.0}}
```

- [ ] **Step 3: Commit the configs**

```bash
git add configs/m1_m4_radius.yaml configs/m5_calibration.yaml
git commit -m "Add M1-M5 experiment configs"
```

- [ ] **Step 4: Run M5 in the background**

Run: `.venv/bin/python -m ridbind.experiments.mismatch configs/m5_calibration.yaml --out results/m5 --workers 8 > results/m5_run.log 2>&1; echo EXIT=$? >> results/m5_run.log`
Expected: five test lines, `wrote results/m5/m5_calibration_<hash>/summary.json`, and `EXIT=0`. Rough runtime: 1–2 h on an unloaded machine. Each of 2,400 environments learns maps from 320 flights.

- [ ] **Step 5: Check calibration validity**

The `control` test's cluster `ci` must contain 0.01 for every detector (all six) and every window. If any control cell fails, stop and use superpowers:systematic-debugging before Task 10. Mismatch tests are findings; record them, do not fix them.

---

### Task 10: M1–M4 run, verdict, figures

- [ ] **Step 1: Run M1–M4 in the background**

Run: `.venv/bin/python -m ridbind.experiments.binding_radius configs/m1_m4_radius.yaml --out results/m --workers 8 > results/m_run.log 2>&1; echo EXIT=$? >> results/m_run.log`
Expected: 10 lines `<axis>=<value>: radius at 60 s {...six detectors...}`, then `wrote ...summary.json` and `EXIT=0`. Rough runtime: 2–3 h unloaded, longer if the machine is shared.

- [ ] **Step 2: Apply the pre-registered criterion**

Run: `R=$(ls -d results/m/e2_* | tail -1); .venv/bin/python -m ridbind.experiments.verdict $R/summary.json --mode map --window-s 30`
Expected: `# Radio-map kill-criterion verdict: PASS` or `FAIL`, written to `$R/verdict_map.md`. The header must show `map_n_train: 300, map_claim_r95_m: 30.0, map_poison_frac: 0.0`.

- [ ] **Step 3: Sanity checks**

Run a short script over `$R/summary.json` that checks two things:
- at 0 m separation, every detector/window/sweep cell has `pd_ci_lo ≤ 0.01 ≤ pd_ci_hi`;
- the oracle radius is ≤ the joint radius at every sweep point and window.

Any violation is a bug to diagnose, not a result.

- [ ] **Step 4: Figures**

Run: `.venv/bin/python -m ridbind.experiments.plots $R/summary.json --window-s 30`
Open `pd_vs_separation_base.png`, `radius_vs_map_n_train.png`, `radius_vs_map_claim_r95_m.png`, and `radius_vs_map_poison_frac.png`.

- [ ] **Step 5: If FAIL, stop and report**

Do not change detectors, map settings, or thresholds to reach PASS. Per spec §5, a FAIL retires RSSI binding; timing-based binding becomes the next spec.

---

### Task 11: Record results, update PLAN.md, push

**Files:**
- Create: `docs/results/m-results.md`
- Modify: `PLAN.md`

- [ ] **Step 1: Generate tables from the summaries**

Generate the tables with a script that reads `results/m/<run>/summary.json` and `results/m5/<run>/summary.json`, as was done for `p3-results.md`. Do not copy numbers by hand. Sections:
1. **Verdict** (three conditions with values).
2. **M1** radius vs. N_train for joint, map_localize, oracle, and P3 proposed.
3. **M2** detector comparison at the base point (P_D table by separation with cluster intervals).
4. **M3** claim error.
5. **M4** poisoning, with the naive-poisoning limitation stated beside it.
6. **M5** calibration table.
7. **Limits:** single altitude band, statistical channel, no strategic poisoning, simulation only.

Follow research-writing-voice: numbers beside metrics, conditions beside claims. Then re-read every claim against the tables before committing.

- [ ] **Step 2: Update `PLAN.md`**

Record the progress percentage, a pivot stage checklist, the verdict headline, and next actions. On PASS, next actions are: E3/E4 with the joint detector; a strategic-poisoning attacker; the altitude extension; the paper outline. On FAIL, the next action is a timing-based binding spec.

- [ ] **Step 3: Commit and push**

```bash
git add docs/results/m-results.md PLAN.md
git commit -m "Record radio-map pivot results and verdict"
git push origin impl/p0-p3
```
