# Remote ID Airframe Binding — P0–P3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a simulator and three detectors that measure the *binding radius*: the smallest separation between a Remote ID module's carrier and the real airframe that passive RSSI can detect at P_FA = 0.01 and P_D ≥ 0.9. Then apply the spec's kill criterion.

**Architecture:** Python package `ridbind` (src layout) on the PortableSSD. YAML experiment specs drive a shared trial engine: `scenario → trajectories → channel → detectors`. Environments are shared across hypotheses for paired comparisons, and work runs in parallel per environment. Each run writes `results/<name>_<hash>/` with the resolved spec and git commit.

**Tech Stack:** Python 3.12 (Homebrew), numpy, scipy, pyyaml, matplotlib, pytest.

**Spec:** `docs/superpowers/specs/2026-10-24-rid-airframe-binding-design.md`

**Scope:** Phases P0–P3 only. E5 (fingerprint), E6 (UTM loop), the paper, and hardware each get their own plan after the verdict in Task 23.

**Provenance:** All code below was prototyped and run before this plan was written: 44 tests pass, and every CLI ran end to end on smoke configs. Prototype runs (P_FA = 0.05, T = 30 s, 200 trials per separation, one ρ for all links) gave proposed/baseline P_D at 80 m of 0.93/0.23 at ρ = 0.85, but only 0.29/0.10 at ρ = 0. P0 puts LOS links near ρ = 0, so a FAIL for 2.4/5.8 GHz pairs is likely; see Task 2.

## Conventions

- Repo root: `/Volumes/PortableSSD/rid-binding` (exFAT). Run everything from the repo root: `cd /Volumes/PortableSSD/rid-binding`.
- Python: always `.venv/bin/python` / `.venv/bin/pytest`. The venv is created with `--copies` because exFAT has no symlinks.
- macOS parallelism uses `spawn`, so `ProcessPoolExecutor` code must only run from an importable module or a `__main__` guard. Never run it from a heredoc or `python -`.
- Commits: imperative, scoped messages. Do **not** add a `Co-Authored-By` trailer. Repo-local git identity is already set to `byungkim113 <185626561+byungkim113@users.noreply.github.com>`.
- `results/` is gitignored. Numbers that matter are copied into `docs/results/p3-results.md` (Task 23).

## File map

| File | Responsibility |
|---|---|
| `pyproject.toml` | Package metadata, deps, pytest config |
| `src/ridbind/config.py` | `SimConfig`, `AttackConfig`, YAML loading, config hashing |
| `src/ridbind/scenario/fields.py` | Correlated Gaussian fields and bilinear lookup |
| `src/ridbind/scenario/environment.py` | Receiver layout; per-receiver shadowing (two bands) and LOS fields |
| `src/ridbind/channel/pathloss.py` | 3GPP TR 36.777 UMa-AV / TR 38.901 UMa path loss, LOS probability, shadowing σ |
| `src/ridbind/channel/antenna.py` | Random smooth azimuth gain patterns |
| `src/ridbind/channel/simulate.py` | `Observations`, packet timing, RSSI generation |
| `src/ridbind/trajectories/paths.py` | `Trajectory`, waypoint flight paths |
| `src/ridbind/trajectories/attacks.py` | Module trajectory under H0 and attacks A0–A2 |
| `src/ridbind/detectors/binning.py` | Per-packet cross-receiver differences, binned |
| `src/ridbind/detectors/statistics.py` | Proposed consistency series, oracle series, window statistic |
| `src/ridbind/detectors/localize.py` | Baseline grid localizer and track distance |
| `src/ridbind/detectors/calibration.py` | Thresholds, alarm rate, Wilson interval |
| `src/ridbind/experiments/engine.py` | `Run`, `run_trial`, parallel `simulate`, `window_stats` |
| `src/ridbind/experiments/io.py` | Result directories with spec + git commit |
| `src/ridbind/experiments/common.py` | Shared spec helpers: thresholds and rates per detector |
| `src/ridbind/experiments/binding_radius.py` | E2 CLI |
| `src/ridbind/experiments/mismatch.py` | E1 / E4 CLI |
| `src/ridbind/experiments/sequential.py` | E3 CLI (CUSUM) |
| `src/ridbind/experiments/verdict.py` | Kill-criterion CLI |
| `src/ridbind/experiments/plots.py` | Figures from E2 summaries |
| `configs/smoke/*.yaml`, `configs/e*.yaml` | Smoke and full experiment specs |
| `docs/literature/p0-parameters.md` | Sourced parameter values (P0) |
| `docs/results/p3-results.md` | Recorded P3 numbers and verdict |

---

### Task 1: Project scaffold

**Files:**
- Create: `pyproject.toml`, `src/ridbind/__init__.py`, `src/ridbind/{scenario,channel,trajectories,detectors,experiments}/__init__.py`, `tests/`, `configs/smoke/`

- [x] **Step 1: Create directories and empty package files**

```bash
cd /Volumes/PortableSSD/rid-binding
mkdir -p src/ridbind/{scenario,channel,trajectories,detectors,experiments} tests configs/smoke docs/literature docs/results
touch src/ridbind/__init__.py src/ridbind/{scenario,channel,trajectories,detectors,experiments}/__init__.py
```

- [ ] **Step 2: Write `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "ridbind"
version = "0.1.0"
description = "Passive-RF tests of whether a Remote ID module rides the airframe it claims"
requires-python = ">=3.11"
dependencies = ["numpy>=2.0", "scipy>=1.13", "pyyaml>=6.0", "matplotlib>=3.8"]

[project.optional-dependencies]
dev = ["pytest>=8.0"]

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
markers = ["slow: statistical tests that take more than a few seconds"]
```

- [ ] **Step 3: Create the venv and install**

```bash
/opt/homebrew/bin/python3.12 -m venv --copies .venv
.venv/bin/pip install -q -e '.[dev]'
.venv/bin/python -c "import ridbind, numpy, scipy, yaml, matplotlib; print('ok')"
```
Expected: `ok`

- [ ] **Step 4: Confirm pytest runs**

Run: `.venv/bin/pytest -q`
Expected: `no tests ran` (exit code 5 is fine here)

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml src tests configs docs
git commit -m "Scaffold ridbind package and test layout"
```

---

### Task 2: P0 literature parameters ✅ (done 2026-10-24, commit 155288d)

**Files:** `docs/literature/p0-parameters.md`

- [x] Sourced values for every simulator parameter, the 3GPP constants check, ESM related work, and the novelty re-check.

**Outcome that changed the design:** cross-band shadowing correlation is about 0 on LOS links and about 0.85 on NLOS links, and drone links are mostly LOS. The spec now splits ρ into `rho_los` / `rho_nlos`, and the code below already uses that split. The 3GPP check removed an extra `max()` from UMa-AV NLOS path loss (Table B-2 has none) and documented the omitted terrestrial breakpoint. The code below already includes both changes.

---

### Task 3: Configuration

**Files:**
- Create: `src/ridbind/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write the failing test** — `tests/test_config.py`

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
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_config.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

> **Note:** The defaults below already equal the P0 "Value used" column of `docs/literature/p0-parameters.md`.

- [ ] **Step 3: Write `src/ridbind/config.py`**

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

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_config.py -q`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/config.py tests/test_config.py
git commit -m "Add SimConfig, AttackConfig, and config hashing"
```

---

### Task 4: Correlated fields

**Files:**
- Create: `src/ridbind/scenario/fields.py`
- Test: `tests/test_fields.py`

- [ ] **Step 1: Write the failing test** — `tests/test_fields.py`

```python
import numpy as np

from ridbind.scenario.fields import GridField, gaussian_field


def test_field_has_unit_variance():
    z = gaussian_field(np.random.default_rng(0), 200, 2.0, 20.0)
    assert abs(z.mean()) < 1e-9 and abs(z.std() - 1) < 1e-9


def test_correlation_at_decorrelation_distance_is_about_one_over_e():
    rng = np.random.default_rng(1)
    lag = 10  # 10 cells * 2 m = decorrelation distance 20 m
    cors = []
    for _ in range(20):
        z = gaussian_field(rng, 200, 2.0, 20.0)
        cors.append(np.mean(z[:-lag] * z[lag:]))
    assert abs(np.mean(cors) - np.exp(-1)) < 0.08


def test_bilinear_sample():
    f = GridField(np.array([[0.0, 1.0], [2.0, 3.0]]), res_m=10.0)
    assert np.allclose(f.sample(np.array([[0.0, 0.0], [10.0, 10.0], [5.0, 5.0]])), [0.0, 3.0, 1.5])
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_fields.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/scenario/fields.py`**

```python
"""Spatially correlated Gaussian fields on a square grid."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.fft import next_fast_len
from scipy.ndimage import map_coordinates


def gaussian_field(rng: np.random.Generator, n: int, res_m: float, decorr_m: float) -> np.ndarray:
    """Unit-variance field with correlation approximately exp(-r / decorr_m).

    Spectral synthesis on a periodic grid of at least twice the size; the crop removes most
    wrap-around correlation.
    """
    m = next_fast_len(2 * n)
    k = np.fft.fftfreq(m, d=res_m)  # cycles per metre
    kx, ky = np.meshgrid(k, k, indexing="ij")
    k2 = kx**2 + ky**2
    # 2-D Fourier transform of exp(-r/L) is proportional to (1 + (2 pi k L)^2)^(-3/2).
    psd = (1.0 + (2.0 * np.pi * decorr_m) ** 2 * k2) ** -1.5
    white = rng.standard_normal((m, m))
    field = np.real(np.fft.ifft2(np.fft.fft2(white) * np.sqrt(psd)))[:n, :n]
    field -= field.mean()
    return field / field.std()


@dataclass
class GridField:
    values: np.ndarray  # (n, n), index [ix, iy]
    res_m: float

    def sample(self, xy: np.ndarray) -> np.ndarray:
        """Bilinear lookup at (..., 2) positions in metres; edges are clamped."""
        xy = np.asarray(xy, dtype=float)
        idx = xy[..., :2] / self.res_m
        n = self.values.shape[0]
        idx = np.clip(idx, 0, n - 1)
        flat = idx.reshape(-1, 2).T
        out = map_coordinates(self.values, flat, order=1, mode="nearest")
        return out.reshape(xy.shape[:-1])
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_fields.py -q`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/scenario/fields.py tests/test_fields.py
git commit -m "Add correlated Gaussian fields with bilinear lookup"
```

---

### Task 5: 3GPP path loss

**Files:**
- Create: `src/ridbind/channel/pathloss.py`
- Test: `tests/test_pathloss.py`

- [ ] **Step 1: Write the failing test** — `tests/test_pathloss.py`

```python
import numpy as np

from ridbind.channel import pathloss as pl


def test_los_pathloss_reference_value():
    # 28 + 22 log10(100) + 20 log10(2.4)
    assert np.isclose(pl.pl_los(100.0, 2.4), 28 + 44 + 20 * np.log10(2.4))


def test_aerial_p_los():
    assert pl.p_los(50.0, 60.0) == 1.0  # inside d1 = 460 log10(60) - 700 = 118 m
    d1, p1 = 460 * np.log10(60) - 700, 4300 * np.log10(60) - 3800
    assert np.isclose(pl.p_los(400.0, 60.0), d1 / 400 + np.exp(-400 / p1) * (1 - d1 / 400))
    assert pl.p_los(2000.0, 150.0) == 1.0


def test_terrestrial_p_los_close_in():
    assert pl.p_los(10.0, 1.5) == 1.0
    assert np.isclose(pl.p_los(100.0, 1.5), 18 / 100 + np.exp(-100 / 63) * (1 - 18 / 100))


def test_terrestrial_nlos_never_below_los():
    # TR 38.901 Table 7.4.1-1: PL_UMa-NLOS = max(PL_UMa-LOS, PL'_UMa-NLOS).
    d = np.linspace(10, 2000, 50)
    assert np.all(pl.pl_nlos(d, 1.5, 2.4) >= pl.pl_los(d, 2.4) - 1e-12)


def test_aerial_nlos_matches_table_b2():
    # TR 36.777 Table B-2, UMa-AV NLOS, no max() with LOS.
    h, d, fc = 60.0, 300.0, 2.4
    expect = -17.5 + (46 - 7 * np.log10(h)) * np.log10(d) + 20 * np.log10(40 * np.pi * fc / 3)
    assert np.isclose(pl.pl_nlos(d, h, fc), expect)


def test_shadowing_sigma():
    assert np.isclose(pl.sigma_sf(True, 60.0), 4.64 * np.exp(-0.0066 * 60))
    assert pl.sigma_sf(False, 60.0) == 6.0
    assert pl.sigma_sf(True, 1.5) == 4.0
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_pathloss.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

> **Note:** Constants are verified against the standards (Task 2). Aerial NLOS has no max() with LOS, per TR 36.777 Table B-2.

- [ ] **Step 3: Write `src/ridbind/channel/pathloss.py`**

```python
"""3GPP path loss: TR 36.777 Annex B UMa-AV for aerial UEs, TR 38.901 UMa below 22.5 m.

Constants checked against TR 36.777 v15.0.0 Tables B-1 to B-3 and TR 38.901 v16.1.0
Tables 7.4.1-1 and 7.4.2-1 (docs/literature/p0-parameters.md). Simplification: the
terrestrial LOS breakpoint (PL2) is omitted; it only affects ground links beyond ~390 m.
"""
from __future__ import annotations

import numpy as np

AERIAL_MIN_H = 22.5


def p_los(d2d, h_ut):
    d2d = np.maximum(np.asarray(d2d, dtype=float), 1.0)
    h = np.broadcast_to(np.asarray(h_ut, dtype=float), d2d.shape)
    # Terrestrial UMa (TR 38.901 Table 7.4.2-1), C'(h)=0 for h <= 13 m.
    hc = np.clip(h, 13.0, 23.0)
    c_prime = np.where(h <= 13.0, 0.0, ((hc - 13.0) / 10.0) ** 1.5)
    terr = np.where(
        d2d <= 18.0,
        1.0,
        (18.0 / d2d + np.exp(-d2d / 63.0) * (1 - 18.0 / d2d))
        * (1 + c_prime * 1.25 * (d2d / 100.0) ** 3 * np.exp(-d2d / 150.0)),
    )
    # UMa-AV (TR 36.777 Table B-1), 22.5 < h <= 100 m; P_LOS = 1 above 100 m.
    hs = np.clip(h, AERIAL_MIN_H, 100.0)
    d1 = np.maximum(460.0 * np.log10(hs) - 700.0, 18.0)
    p1 = 4300.0 * np.log10(hs) - 3800.0
    aer = np.where(d2d <= d1, 1.0, d1 / d2d + np.exp(-d2d / p1) * (1 - d1 / d2d))
    aer = np.where(h > 100.0, 1.0, aer)
    return np.clip(np.where(h <= AERIAL_MIN_H, terr, aer), 0.0, 1.0)


def pl_los(d3d, fc_ghz):
    return 28.0 + 22.0 * np.log10(np.maximum(d3d, 1.0)) + 20.0 * np.log10(fc_ghz)


def pl_nlos(d3d, h_ut, fc_ghz):
    d3d = np.maximum(np.asarray(d3d, dtype=float), 1.0)
    h = np.broadcast_to(np.asarray(h_ut, dtype=float), d3d.shape)
    los = pl_los(d3d, fc_ghz)
    hs = np.maximum(h, AERIAL_MIN_H)
    aer = -17.5 + (46.0 - 7.0 * np.log10(hs)) * np.log10(d3d) + 20.0 * np.log10(40.0 * np.pi * fc_ghz / 3.0)
    terr = 13.54 + 39.08 * np.log10(d3d) + 20.0 * np.log10(fc_ghz) - 0.6 * (h - 1.5)
    # TR 38.901 takes max(LOS, NLOS') for UMa; TR 36.777 Table B-2 does not for UMa-AV.
    return np.where(h <= AERIAL_MIN_H, np.maximum(los, terr), aer)


def sigma_sf(los, h_ut):
    los = np.asarray(los, dtype=bool)
    h = np.broadcast_to(np.asarray(h_ut, dtype=float), los.shape)
    aer_los = 4.64 * np.exp(-0.0066 * h)
    s_los = np.where(h <= AERIAL_MIN_H, 4.0, aer_los)
    return np.where(los, s_los, 6.0)


def pl_logdist(d3d, fc_ghz, exponent):
    """Alternative model for E4 mismatch: free space at 1 m, then exponent n."""
    d3d = np.maximum(np.asarray(d3d, dtype=float), 1.0)
    fspl_1m = 20.0 * np.log10(4.0 * np.pi * fc_ghz * 1e9 / 299_792_458.0)
    return fspl_1m + 10.0 * exponent * np.log10(d3d)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_pathloss.py -q`
Expected: `6 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/channel/pathloss.py tests/test_pathloss.py
git commit -m "Add 3GPP aerial and terrestrial path-loss models"
```

---

### Task 6: Environment

**Files:**
- Create: `src/ridbind/scenario/environment.py`
- Test: `tests/test_environment.py`

- [ ] **Step 1: Write the failing test** — `tests/test_environment.py`

```python
import numpy as np

from ridbind.config import SimConfig
from ridbind.scenario.environment import make_environment, receiver_positions, shadow_values


def test_ring_layout_radius_and_height():
    cfg = SimConfig(receiver_layout="ring", n_receivers=6)
    rx = receiver_positions(np.random.default_rng(0), cfg)
    r = np.linalg.norm(rx[:, :2] - cfg.extent_m / 2, axis=1)
    assert np.allclose(r, 0.4 * cfg.extent_m) and np.all(rx[:, 2] == cfg.receiver_height_m)


def test_environment_has_one_field_per_receiver_and_band():
    cfg = SimConfig(extent_m=200.0, grid_res_m=4.0, n_receivers=3)
    env = make_environment(np.random.default_rng(0), cfg)
    assert len(env.shadow_m) == len(env.shadow_w) == len(env.los_u) == 3
    u = env.los_u[0].values
    assert u.min() >= 0.0 and u.max() <= 1.0


def test_band_a_correlation_follows_link_state():
    cfg = SimConfig(extent_m=400.0, grid_res_m=4.0, n_receivers=4, rho_los=0.2, rho_nlos=0.8)
    env = make_environment(np.random.default_rng(0), cfg)
    xy = np.random.default_rng(1).uniform(0, 400, size=(4000, 2))
    for los, rho in ((np.ones(4000, bool), 0.2), (np.zeros(4000, bool), 0.8)):
        r = np.mean([np.corrcoef(shadow_values(env, cfg, j, xy, "M", los), shadow_values(env, cfg, j, xy, "A", los))[0, 1] for j in range(4)])
        assert abs(r - rho) < 0.1, (rho, r)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_environment.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/scenario/environment.py`**

```python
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_environment.py -q`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/scenario/environment.py tests/test_environment.py
git commit -m "Add receiver layouts and per-receiver radio-map fields"
```

---

### Task 7: Flight paths

**Files:**
- Create: `src/ridbind/trajectories/paths.py`
- Test: `tests/test_paths.py`

- [ ] **Step 1: Write the failing test** — `tests/test_paths.py`

```python
import numpy as np

from ridbind.trajectories.paths import lawnmower_waypoints, waypoint_path


def test_constant_speed_along_loop():
    wp = np.array([[0, 0, 50], [100, 0, 50], [100, 100, 50]], float)
    tr = waypoint_path(wp, speed=10.0, dt=0.1, duration=20.0)
    step = np.linalg.norm(np.diff(tr.pos, axis=0), axis=1)
    # Corners cut slightly short; straight segments move exactly speed * dt.
    assert np.isclose(np.median(step), 1.0)
    assert np.all(step <= 1.0 + 1e-9)


def test_heading_east():
    wp = np.array([[0, 0, 50], [500, 0, 50]], float)
    tr = waypoint_path(wp, speed=10.0, dt=0.1, duration=10.0)
    assert np.allclose(tr.heading([1.0, 5.0]), 0.0, atol=1e-6)


def test_lawnmower_alternates():
    w = lawnmower_waypoints(1000.0, 100.0, 60.0)
    assert w.shape[1] == 3 and np.all(w[:, 2] == 60.0)
    assert w[0, 0] < w[1, 0] and w[2, 0] > w[3, 0]
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_paths.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/trajectories/paths.py`**

```python
"""Drone flight paths."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Trajectory:
    t: np.ndarray  # (N,)
    pos: np.ndarray  # (N, 3)

    def at(self, times) -> np.ndarray:
        times = np.asarray(times, dtype=float)
        return np.column_stack([np.interp(times, self.t, self.pos[:, i]) for i in range(3)])

    def heading(self, times) -> np.ndarray:
        """Horizontal heading (rad) from the local velocity."""
        vel = np.gradient(self.pos[:, :2], self.t, axis=0)
        hd = np.unwrap(np.arctan2(vel[:, 1], vel[:, 0]))
        return np.interp(np.asarray(times, dtype=float), self.t, hd)


def waypoint_path(waypoints: np.ndarray, speed: float, dt: float, duration: float) -> Trajectory:
    """Constant-speed flight around the closed loop of waypoints."""
    wp = np.vstack([waypoints, waypoints[:1]])
    seg = np.linalg.norm(np.diff(wp, axis=0), axis=1)
    s_knots = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.arange(0.0, duration + dt / 2, dt)
    s = np.mod(speed * t, s_knots[-1])
    pos = np.column_stack([np.interp(s, s_knots, wp[:, i]) for i in range(3)])
    return Trajectory(t=t, pos=pos)


def random_waypoints(rng, extent: float, n: int, altitude: float, margin: float = 0.15) -> np.ndarray:
    xy = rng.uniform(margin * extent, (1 - margin) * extent, size=(n, 2))
    return np.column_stack([xy, np.full(n, altitude)])


def lawnmower_waypoints(extent: float, spacing: float, altitude: float, margin: float = 0.15) -> np.ndarray:
    lo, hi = margin * extent, (1 - margin) * extent
    pts = []
    for i, y in enumerate(np.arange(lo, hi + 1e-9, spacing)):
        xs = (lo, hi) if i % 2 == 0 else (hi, lo)
        pts += [(xs[0], y, altitude), (xs[1], y, altitude)]
    return np.array(pts)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_paths.py -q`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/trajectories/paths.py tests/test_paths.py
git commit -m "Add constant-speed waypoint trajectories"
```

---

### Task 8: Attack trajectories

**Files:**
- Create: `src/ridbind/trajectories/attacks.py`
- Test: `tests/test_attacks.py`

- [ ] **Step 1: Write the failing test** — `tests/test_attacks.py`

```python
import numpy as np

from ridbind.config import AttackConfig, SimConfig
from ridbind.trajectories.attacks import module_trajectory
from ridbind.trajectories.paths import waypoint_path

CFG = SimConfig()
DRONE = waypoint_path(np.array([[100, 100, 60], [600, 100, 60], [600, 600, 60]], float), 10.0, 0.1, 60.0)


def test_bound_module_is_at_mount_offset():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(), CFG)
    assert np.allclose(np.linalg.norm(m.pos - DRONE.pos, axis=1), CFG.mount_offset_m)


def test_follower_separation():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(kind="follower", sep_m=25.0), CFG)
    assert np.allclose(np.linalg.norm(m.pos - DRONE.pos, axis=1), 25.0)


def test_follower_lag():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(kind="follower", lag_s=2.0), CFG)
    i = np.searchsorted(DRONE.t, 30.0)
    j = np.searchsorted(DRONE.t, 28.0)
    assert np.allclose(m.pos[i], DRONE.pos[j])


def test_ground_static():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(kind="ground_static"), CFG)
    assert np.allclose(m.pos, m.pos[0]) and m.pos[0, 2] == 1.5


def test_jitter_has_requested_scale():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(kind="follower", jitter_m=3.0), CFG)
    dev = (m.pos - DRONE.pos)[:, :2]
    assert 1.5 < dev.std() < 4.5
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_attacks.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/trajectories/attacks.py`**

```python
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_attacks.py -q`
Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/trajectories/attacks.py tests/test_attacks.py
git commit -m "Add module trajectories for H0 and attacks A0-A2"
```

---

### Task 9: Antenna patterns and RSSI observations

**Files:**
- Create: `src/ridbind/channel/antenna.py`
- Create: `src/ridbind/channel/simulate.py`
- Test: `tests/test_simulate.py`

- [ ] **Step 1: Write the failing test** — `tests/test_simulate.py`

```python
import numpy as np

from ridbind.channel.antenna import random_pattern
from ridbind.channel.simulate import emission_times, mean_received_db, observe
from ridbind.config import SimConfig
from ridbind.scenario.environment import make_environment
from ridbind.trajectories.paths import waypoint_path


def test_emission_rate():
    t = emission_times(np.random.default_rng(0), 3.0, 60.0)
    assert 178 <= len(t) <= 181 and np.all(np.diff(t) > 0)


def test_antenna_pattern_std():
    rng = np.random.default_rng(0)
    az = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    stds = [random_pattern(rng, 2.0).gain_db(az).std() for _ in range(500)]
    assert abs(np.sqrt(np.mean(np.square(stds))) - 2.0) < 0.15


def test_noiseless_observation_matches_mean_level():
    # Altitude 150 m forces LOS; a huge K-factor removes fading.
    cfg = SimConfig(altitude_m=150.0, antenna_sigma_db=0.0, rician_k_db=80.0, meas_sigma_db=0.0, sensitivity_dbm=-200.0)
    rng = np.random.default_rng(0)
    env = make_environment(rng, cfg)
    tr = waypoint_path(np.array([[200, 200, 150], [600, 200, 150]], float), 10.0, 0.1, cfg.duration_s)
    obs = observe(rng, env, cfg, tr, "M", random_pattern(rng, 0.0))
    level, los = mean_received_db(env, cfg, tr.at(obs.t), "M")
    assert los.all()
    expect = np.round(cfg.ptx_m_dbm + level[np.arange(len(obs.t)), obs.rx])
    assert np.all(np.abs(obs.rssi - expect) <= 1.0)


def test_sensitivity_drops_packets():
    cfg = SimConfig(sensitivity_dbm=-60.0)
    rng = np.random.default_rng(0)
    env = make_environment(rng, cfg)
    tr = waypoint_path(np.array([[200, 200, 60], [600, 200, 60]], float), 10.0, 0.1, cfg.duration_s)
    obs = observe(rng, env, cfg, tr, "M", random_pattern(rng, 2.0))
    assert np.all(obs.rssi >= -60.0)
    assert np.all(obs.rssi == np.round(obs.rssi))
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_simulate.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/channel/antenna.py`**

```python
"""Smooth random azimuth gain pattern of an airframe-mounted antenna."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class AntennaPattern:
    a: np.ndarray  # cosine coefficients, harmonics 1..H
    b: np.ndarray  # sine coefficients

    def gain_db(self, az) -> np.ndarray:
        az = np.asarray(az, dtype=float)[..., None]
        n = np.arange(1, len(self.a) + 1)
        return (self.a * np.cos(n * az) + self.b * np.sin(n * az)).sum(-1)


def random_pattern(rng, sigma_db: float, n_harm: int = 3) -> AntennaPattern:
    # Each harmonic contributes (a^2 + b^2)/2 to the variance over azimuth.
    s = sigma_db / np.sqrt(n_harm)
    return AntennaPattern(a=rng.normal(0, s, n_harm), b=rng.normal(0, s, n_harm))
```

- [ ] **Step 4: Write `src/ridbind/channel/simulate.py`**

```python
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
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_simulate.py -q`
Expected: `4 passed`

- [ ] **Step 6: Commit**

```bash
git add src/ridbind/channel/antenna.py src/ridbind/channel/simulate.py tests/test_simulate.py
git commit -m "Add antenna patterns and RSSI observation simulator"
```

---

### Task 10: Cross-receiver differences and the proposed statistic

**Files:**
- Create: `src/ridbind/detectors/binning.py`
- Create: `src/ridbind/detectors/statistics.py`
- Test: `tests/test_binning_statistics.py`

- [ ] **Step 1: Write the failing test** — `tests/test_binning_statistics.py`

```python
import numpy as np

from ridbind.channel.antenna import random_pattern
from ridbind.channel.simulate import Observations, observe
from ridbind.config import SimConfig
from ridbind.detectors.binning import pairwise_diffs
from ridbind.detectors.statistics import consistency_series, window_stat
from ridbind.scenario.environment import make_environment
from ridbind.trajectories.paths import waypoint_path


def test_pairwise_diffs_by_hand():
    obs = Observations(
        packet=np.array([0, 0, 0, 1, 1]),
        t=np.array([0.2, 0.2, 0.2, 1.5, 1.5]),
        rx=np.array([0, 1, 2, 0, 2]),
        rssi=np.array([-50.0, -60.0, -70.0, -55.0, -65.0]),
        n_rx=3,
    )
    d = pairwise_diffs(obs, bin_s=1.0, duration_s=2.0)
    # pairs (0,1), (0,2), (1,2)
    assert np.allclose(d[0], [10.0, 20.0, 10.0])
    assert np.isnan(d[1, 0]) and d[1, 1] == 10.0 and np.isnan(d[1, 2])


def _sim_obs(seed, ptx_jitter_db):
    cfg = SimConfig()
    rng = np.random.default_rng(seed)
    env = make_environment(np.random.default_rng(99), cfg)
    tr = waypoint_path(np.array([[200, 200, 60], [600, 300, 60]], float), 10.0, 0.1, cfg.duration_s)
    return cfg, observe(rng, env, cfg, tr, "M", random_pattern(np.random.default_rng(5), 2.0), ptx_jitter_db)


def test_statistic_invariant_to_per_packet_power_offsets():
    cfg, obs = _sim_obs(0, 0.0)
    offsets = np.random.default_rng(1).normal(0, 6.0, size=obs.packet.max() + 1)
    shifted = Observations(obs.packet, obs.t, obs.rx, obs.rssi + offsets[obs.packet], obs.n_rx)
    d0 = pairwise_diffs(obs, cfg.bin_s, cfg.duration_s)
    d1 = pairwise_diffs(shifted, cfg.bin_s, cfg.duration_s)
    ref = d0 + 1.0
    assert np.allclose(consistency_series(d0, ref), consistency_series(d1, ref), equal_nan=True)


def test_consistency_zero_for_identical_inputs():
    _, obs = _sim_obs(0, 0.0)
    d = pairwise_diffs(obs, 1.0, 60.0)
    s = consistency_series(d, d)
    assert np.nanmax(s) == 0.0


def test_window_stat_ignores_missing_bins():
    cfg = SimConfig(bin_s=1.0)
    s = np.array([1.0, np.nan, 3.0, 100.0])
    assert window_stat(s, cfg, 3.0) == 2.0
    assert np.isnan(window_stat(np.array([np.nan, np.nan]), cfg, 2.0))
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_binning_statistics.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

> **Note:** `test_statistic_invariant_to_per_packet_power_offsets` is the spec's property test: an attacker who controls only the module's transmit power cannot move the statistic.

- [ ] **Step 3: Write `src/ridbind/detectors/binning.py`**

```python
"""Per-packet cross-receiver differences, averaged into time bins."""
from __future__ import annotations

import numpy as np

from ridbind.channel.simulate import Observations


def receiver_pairs(n_rx: int) -> tuple[np.ndarray, np.ndarray]:
    i, j = np.triu_indices(n_rx, k=1)
    return i, j


def pairwise_diffs(obs: Observations, bin_s: float, duration_s: float) -> np.ndarray:
    """(n_bins, n_pairs) mean of y_i - y_j per bin; NaN where no packet reached both.

    Differences are formed within a packet, so any offset common to all receptions
    of that packet, such as the transmit power, cancels.
    """
    n_bins = int(np.ceil(duration_s / bin_s))
    i, j = receiver_pairs(obs.n_rx)
    if len(obs.packet) == 0:
        return np.full((n_bins, len(i)), np.nan)
    pk_ids, pk_idx = np.unique(obs.packet, return_inverse=True)
    v = np.full((len(pk_ids), obs.n_rx), np.nan)
    v[pk_idx, obs.rx] = obs.rssi
    t_pk = np.zeros(len(pk_ids))
    t_pk[pk_idx] = obs.t
    d = v[:, i] - v[:, j]
    b = np.minimum((t_pk // bin_s).astype(int), n_bins - 1)
    ok = ~np.isnan(d)
    sums = np.zeros((n_bins, len(i)))
    cnts = np.zeros((n_bins, len(i)))
    np.add.at(sums, b, np.where(ok, d, 0.0))
    np.add.at(cnts, b, ok.astype(float))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(cnts > 0, sums / cnts, np.nan)


def bin_centers(bin_s: float, duration_s: float) -> np.ndarray:
    n_bins = int(np.ceil(duration_s / bin_s))
    return (np.arange(n_bins) + 0.5) * bin_s
```

- [ ] **Step 4: Write `src/ridbind/detectors/statistics.py`**

```python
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
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_binning_statistics.py -q`
Expected: `4 passed`

- [ ] **Step 6: Commit**

```bash
git add src/ridbind/detectors/binning.py src/ridbind/detectors/statistics.py tests/test_binning_statistics.py
git commit -m "Add cross-receiver difference binning and consistency statistic"
```

---

### Task 11: Baseline localizer

**Files:**
- Create: `src/ridbind/detectors/localize.py`
- Test: `tests/test_localize.py`

- [ ] **Step 1: Write the failing test** — `tests/test_localize.py`

```python
import numpy as np

from ridbind.channel import pathloss
from ridbind.config import SimConfig
from ridbind.detectors.binning import receiver_pairs
from ridbind.detectors.localize import Localizer


def test_localizer_recovers_noiseless_position():
    cfg = SimConfig(localizer_res_m=10.0)
    rx = np.array([[100, 100, 25], [700, 120, 25], [400, 700, 25], [650, 650, 25], [150, 600, 25]], float)
    loc = Localizer(rx, cfg, 60.0)
    true = np.array([430.0, 270.0])
    d3d = np.sqrt(np.sum((true - rx[:, :2]) ** 2, axis=1) + (60.0 - rx[:, 2]) ** 2)
    level = -pathloss.pl_los(d3d, 2.44)
    i, j = receiver_pairs(len(rx))
    est = loc.locate((level[i] - level[j])[None, :])
    assert np.allclose(est[0], true)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_localize.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/detectors/localize.py`**

```python
"""Baseline: locate each emitter from cross-receiver differences, then compare tracks."""
from __future__ import annotations

import numpy as np

from ridbind.channel import pathloss
from ridbind.config import SimConfig
from ridbind.detectors.binning import receiver_pairs


class Localizer:
    """Grid search at a known altitude using the LOS path-loss model.

    LOS state and shadowing are unknown to the localizer; carrier frequency
    cancels in the differences, so one localizer serves both bands.
    """

    def __init__(self, rx: np.ndarray, cfg: SimConfig, altitude_m: float):
        g = np.arange(0.0, cfg.extent_m + 1e-9, cfg.localizer_res_m)
        gx, gy = np.meshgrid(g, g, indexing="ij")
        self.cand = np.column_stack([gx.ravel(), gy.ravel()])
        d3d = np.sqrt(
            np.sum((self.cand[:, None, :] - rx[None, :, :2]) ** 2, axis=-1) + (altitude_m - rx[None, :, 2]) ** 2
        )
        level = -pathloss.pl_los(d3d, 1.0)
        i, j = receiver_pairs(len(rx))
        self.pred = level[:, i] - level[:, j]  # (C, P)

    def locate(self, d: np.ndarray, min_pairs: int = 3) -> np.ndarray:
        """(n_bins, 2) least-squares position per bin; NaN if too few pairs."""
        out = np.full((d.shape[0], 2), np.nan)
        for b in range(d.shape[0]):
            ok = ~np.isnan(d[b])
            if ok.sum() < min_pairs:
                continue
            r = np.sum((self.pred[:, ok] - d[b, ok]) ** 2, axis=1)
            out[b] = self.cand[np.argmin(r)]
        return out


def track_distance_series(xy_m: np.ndarray, xy_a: np.ndarray) -> np.ndarray:
    return np.linalg.norm(xy_m - xy_a, axis=1)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_localize.py -q`
Expected: `1 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/detectors/localize.py tests/test_localize.py
git commit -m "Add localize-then-compare baseline"
```

---

### Task 12: Calibration

**Files:**
- Create: `src/ridbind/detectors/calibration.py`
- Test: `tests/test_calibration.py`

- [ ] **Step 1: Write the failing test** — `tests/test_calibration.py`

```python
import numpy as np
import pytest

from ridbind.detectors.calibration import InsufficientNullError, alarm_rate, threshold, wilson_interval


def test_threshold_and_alarm_rate():
    null = np.arange(1000, dtype=float)
    thr = threshold(null, 0.01, n_min=1000)
    assert alarm_rate(null, thr) == pytest.approx(0.009, abs=0.002)
    assert alarm_rate(np.array([np.nan, 1e9]), thr) == 0.5  # NaN never alarms


def test_threshold_requires_enough_null_samples():
    with pytest.raises(InsufficientNullError):
        threshold(np.zeros(10), 0.01, n_min=2000)


def test_wilson_interval():
    lo, hi = wilson_interval(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-3) and hi == pytest.approx(0.7634, abs=1e-3)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_calibration.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/detectors/calibration.py`**

```python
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_calibration.py -q`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/detectors/calibration.py tests/test_calibration.py
git commit -m "Add null calibration, alarm rate, and Wilson interval"
```

---

### Task 13: Trial engine

**Files:**
- Create: `src/ridbind/experiments/engine.py`
- Test: `tests/test_engine.py`

- [ ] **Step 1: Write the failing test** — `tests/test_engine.py`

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
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_engine.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

> **Note:** `test_calibrated_false_alarm_rate_holds_on_fresh_nulls` is marked `slow` (about 2 s here). Run the full file including it.

- [ ] **Step 3: Write `src/ridbind/experiments/engine.py`**

```python
"""Trial generation shared by all experiments."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np

from ridbind.channel.antenna import random_pattern
from ridbind.channel.simulate import observe
from ridbind.config import AttackConfig, SimConfig
from ridbind.detectors.binning import pairwise_diffs
from ridbind.detectors.localize import Localizer, track_distance_series
from ridbind.detectors.statistics import consistency_series, oracle_series, window_stat
from ridbind.scenario.environment import Environment, make_environment
from ridbind.trajectories.attacks import module_trajectory
from ridbind.trajectories.paths import random_waypoints, waypoint_path

DETECTORS = ("proposed", "baseline", "oracle")


@dataclass(frozen=True)
class Run:
    """A batch of trials under one hypothesis. `stream` keeps its random draws distinct."""

    name: str
    attack: AttackConfig
    n_trials: int
    stream: int


def run_trial(rng, env: Environment, cfg: SimConfig, attack: AttackConfig, localizer: Localizer) -> dict:
    """Per-bin series for each detector from one simulated flight."""
    wps = random_waypoints(rng, cfg.extent_m, cfg.n_waypoints, cfg.altitude_m)
    drone = waypoint_path(wps, cfg.speed_mps, cfg.dt_s, cfg.duration_s)
    module = module_trajectory(rng, drone, attack, cfg)
    obs_a = observe(rng, env, cfg, drone, "A", random_pattern(rng, cfg.antenna_sigma_db))
    obs_m = observe(rng, env, cfg, module, "M", random_pattern(rng, cfg.antenna_sigma_db), attack.ptx_jitter_db)
    d_m = pairwise_diffs(obs_m, cfg.bin_s, cfg.duration_s)
    d_a = pairwise_diffs(obs_a, cfg.bin_s, cfg.duration_s)
    return {
        "proposed": consistency_series(d_m, d_a),
        "baseline": track_distance_series(localizer.locate(d_m), localizer.locate(d_a)),
        "oracle": oracle_series(env, cfg, drone, d_m),
    }


def _split(n: int, parts: int) -> np.ndarray:
    out = np.full(parts, n // parts)
    out[: n % parts] += 1
    return out


def _env_job(args):
    cfg, runs, seed, env_idx, n_env = args
    env_rng = np.random.default_rng(np.random.SeedSequence([seed, env_idx]))
    env = make_environment(env_rng, cfg)
    rx_known = env.rx.copy()
    if cfg.rx_pos_error_m > 0:
        # The localizer only knows the surveyed receiver positions.
        rx_known[:, :2] += env_rng.normal(0, cfg.rx_pos_error_m, size=(len(env.rx), 2))
    loc = Localizer(rx_known, cfg, cfg.altitude_m)
    result = {}
    for run in runs:
        n = int(_split(run.n_trials, n_env)[env_idx])
        rng = np.random.default_rng(np.random.SeedSequence([seed, env_idx, run.stream]))
        out = [run_trial(rng, env, cfg, run.attack, loc) for _ in range(n)]
        n_bins = int(np.ceil(cfg.duration_s / cfg.bin_s))
        result[run.name] = {
            d: np.stack([o[d] for o in out]) if out else np.empty((0, n_bins)) for d in DETECTORS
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
        r.name: {d: np.concatenate([p[r.name][d] for p in parts]) for d in DETECTORS} for r in runs
    }


def window_stats(series: np.ndarray, cfg: SimConfig, windows_s) -> np.ndarray:
    """(n_trials, n_windows) mean of each series over the first T seconds."""
    return np.array([[window_stat(s, cfg, w) for w in windows_s] for s in series]).reshape(len(series), len(windows_s))
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_engine.py -q`
Expected: `4 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/experiments/engine.py tests/test_engine.py
git commit -m "Add parallel trial engine with shared environments"
```

---

### Task 14: E2 binding-radius experiment

**Files:**
- Create: `src/ridbind/experiments/io.py`
- Create: `src/ridbind/experiments/common.py`
- Create: `src/ridbind/experiments/binding_radius.py`
- Test: `tests/test_binding_radius.py`

- [ ] **Step 1: Write the failing test** — `tests/test_binding_radius.py`

```python
import math

import pytest

from ridbind.config import SimConfig
from ridbind.experiments.binding_radius import binding_radius, sweep_points


def test_binding_radius_interpolates_in_log_separation():
    r = binding_radius([10, 100], [0.5, 1.0], 0.75)
    assert r == pytest.approx(math.sqrt(10 * 100))
    assert binding_radius([0, 10], [0.0, 1.0], 0.5) == pytest.approx(5.0)
    assert binding_radius([0, 10], [0.0, 0.5], 0.9) == math.inf
    assert binding_radius([5, 10], [0.95, 1.0], 0.9) == 5.0


def test_sweep_points_skip_base_duplicates():
    pts = sweep_points(SimConfig(n_receivers=8), {"n_receivers": [4, 8, 12]})
    assert [(a, v) for a, v, _ in pts] == [("base", None), ("n_receivers", 4), ("n_receivers", 12)]
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_binding_radius.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/experiments/io.py`**

```python
"""Result directories that record the exact config and code version."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

import numpy as np

from ridbind.config import config_hash


def git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True, cwd=Path(__file__).parent
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    raise TypeError(f"not JSON serializable: {type(o)}")


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, default=_jsonable, allow_nan=True))


def make_run_dir(root: str | Path, name: str, spec: dict) -> Path:
    """results/<name>_<hash of spec>/ with config.json holding spec, commit, and time."""
    out = Path(root) / f"{name}_{config_hash(spec)}"
    out.mkdir(parents=True, exist_ok=True)
    write_json(
        out / "config.json",
        {"spec": spec, "git_commit": git_commit(), "created": dt.datetime.now().isoformat(timespec="seconds")},
    )
    return out
```

- [ ] **Step 4: Write `src/ridbind/experiments/common.py`**

```python
"""Shared pieces of experiment specs."""
from __future__ import annotations

import numpy as np

from ridbind.config import AttackConfig, SimConfig, attack_config_from_dict, sim_config_from_dict
from ridbind.detectors.calibration import alarm_rate, threshold, wilson_interval
from ridbind.experiments.engine import DETECTORS, window_stats


def base_and_attack(spec: dict) -> tuple[SimConfig, AttackConfig]:
    return sim_config_from_dict(spec.get("base", {})), attack_config_from_dict(spec.get("attack", {}))


def null_attack(attack: AttackConfig) -> AttackConfig:
    # Under H0 the module is on the airframe but its power can still be modulated.
    return AttackConfig(kind="bound", ptx_jitter_db=attack.ptx_jitter_db)


def thresholds(null_series: dict, cfg: SimConfig, windows, p_fa: float, n_min: int) -> dict:
    """{detector: [threshold per window]}."""
    out = {}
    for d in DETECTORS:
        w = window_stats(null_series[d], cfg, windows)
        out[d] = [threshold(w[:, i], p_fa, n_min) for i in range(len(windows))]
    return out


def rates(series: dict, cfg: SimConfig, windows, thr: dict) -> dict:
    """{detector: [{rate, ci, n} per window]} of alarms at the given thresholds."""
    out = {}
    for d in DETECTORS:
        w = window_stats(series[d], cfg, windows)
        row = []
        for i in range(len(windows)):
            r = alarm_rate(w[:, i], thr[d][i])
            n = w.shape[0]
            row.append({"rate": r, "ci": wilson_interval(int(round(r * n)), n), "n": n})
        out[d] = row
    return out


def finite_or_none(x: float):
    return None if not np.isfinite(x) else float(x)
```

- [ ] **Step 5: Write `src/ridbind/experiments/binding_radius.py`**

```python
"""E2: smallest decoy separation detected at the target P_D, per detector and window."""
from __future__ import annotations

import argparse
import dataclasses

import numpy as np

from ridbind.config import load_yaml
from ridbind.experiments.common import base_and_attack, null_attack, rates, thresholds
from ridbind.experiments.engine import DETECTORS, Run, simulate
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
    per_sep = {s: rates(res[f"sep_{s}"], cfg, windows, thr) for s in seps}
    out = {}
    for d in DETECTORS:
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
        radii = {d: r[d]["windows"][-1]["radius_m"] for d in DETECTORS}
        print(f"{axis}={value}: radius at {spec['windows_s'][-1]} s {radii}", flush=True)
        write_json(out_dir / "summary.json", {"seps_m": spec["seps_m"], "windows_s": spec["windows_s"], "entries": entries})
    print(f"wrote {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_binding_radius.py -q`
Expected: `2 passed`

- [ ] **Step 7: Commit**

```bash
git add src/ridbind/experiments/io.py src/ridbind/experiments/common.py src/ridbind/experiments/binding_radius.py tests/test_binding_radius.py
git commit -m "Add E2 binding-radius experiment CLI"
```

---

### Task 15: E3 sequential detection

**Files:**
- Create: `src/ridbind/experiments/sequential.py`
- Test: `tests/test_sequential.py`

- [ ] **Step 1: Write the failing test** — `tests/test_sequential.py`

```python
import math

import numpy as np

from ridbind.experiments.sequential import cusum_paths, first_alarm_s


def test_cusum_accumulates_and_holds_through_missing_bins():
    s = cusum_paths(np.array([[1.5, np.nan, 1.5, -10.0]]), mu0=0.0, sd0=1.0, drift=0.5)
    assert np.allclose(s[0], [1.0, 1.0, 2.0, 0.0])
    assert first_alarm_s(s, h=1.5, bin_s=1.0)[0] == 3.0
    assert first_alarm_s(s, h=5.0, bin_s=1.0)[0] == math.inf
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_sequential.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/experiments/sequential.py`**

```python
"""E3: time to decision with a CUSUM on standardized per-bin detector series."""
from __future__ import annotations

import argparse

import numpy as np

from ridbind.config import attack_config_from_dict, load_yaml
from ridbind.experiments.common import base_and_attack, null_attack
from ridbind.experiments.engine import DETECTORS, Run, simulate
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
    for d in DETECTORS:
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
    for d in DETECTORS:
        print(d, {k: v["frac_detected"] for k, v in r[d]["attacks"].items()})
    print(f"wrote {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_sequential.py -q`
Expected: `1 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/experiments/sequential.py tests/test_sequential.py
git commit -m "Add E3 CUSUM time-to-decision experiment CLI"
```

---

### Task 16: Kill-criterion verdict

**Files:**
- Create: `src/ridbind/experiments/verdict.py`
- Test: `tests/test_verdict.py`

- [ ] **Step 1: Write the failing test** — `tests/test_verdict.py`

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
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/bin/pytest tests/test_verdict.py -q`
Expected: collection error `ModuleNotFoundError` naming a `ridbind` module from this task

- [ ] **Step 3: Write `src/ridbind/experiments/verdict.py`**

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
    args = ap.parse_args(argv)
    path = Path(args.summary)
    summary = json.loads(path.read_text())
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

Run: `.venv/bin/pytest tests/test_verdict.py -q`
Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add src/ridbind/experiments/verdict.py tests/test_verdict.py
git commit -m "Add kill-criterion verdict CLI"
```

---

### Task 17: E1/E4 mismatch experiment

**Files:**
- Create: `src/ridbind/experiments/mismatch.py`

This module only composes tested pieces (`simulate`, `thresholds`, `rates`). It is exercised end to end by the smoke run in Task 19.

- [ ] **Step 1: Write `src/ridbind/experiments/mismatch.py`**

```python
"""E1/E4: calibrate on the base config, then measure P_FA and P_D when the world differs."""
from __future__ import annotations

import argparse

from ridbind.config import load_yaml
from ridbind.experiments.common import base_and_attack, null_attack, rates, thresholds
from ridbind.experiments.engine import Run, simulate
from ridbind.experiments.io import make_run_dir, write_json


def _runs(attack, spec):
    runs = [Run("null", null_attack(attack), spec["n_null"], 0)]
    runs += [Run(f"sep_{s}", attack.replace(sep_m=float(s)), spec["n_alt"], i + 1) for i, s in enumerate(spec.get("seps_m", []))]
    return runs


def evaluate(spec: dict, workers: int) -> dict:
    base, attack = base_and_attack(spec)
    windows, n_min = spec["windows_s"], spec.get("n_min", 2000)
    calib = simulate(base, [Run("null", null_attack(attack), spec["n_null"], 0)], spec["n_env"], spec["seed"], workers)
    thr = thresholds(calib["null"], base, windows, spec["p_fa"], n_min)
    tests = []
    for k, test in enumerate(spec["tests"]):
        cfg = base.replace(**test.get("overrides", {}))
        # A different seed gives fresh environments and flights for every test.
        res = simulate(cfg, _runs(attack, spec), spec["n_env"], spec["seed"] + 1000 * (k + 1), workers)
        own_thr = thresholds(res["null"], cfg, windows, spec["p_fa"], n_min)
        entry = {"name": test["name"], "overrides": test.get("overrides", {}), "p_fa": rates(res["null"], cfg, windows, thr)}
        entry["pd_calibrated_on_base"] = {s: rates(res[f"sep_{s}"], cfg, windows, thr) for s in spec.get("seps_m", [])}
        entry["pd_calibrated_on_test"] = {s: rates(res[f"sep_{s}"], cfg, windows, own_thr) for s in spec.get("seps_m", [])}
        tests.append(entry)
        print(entry["name"], {d: [round(x["rate"], 4) for x in v] for d, v in entry["p_fa"].items()}, flush=True)
    return {"thresholds": thr, "tests": tests}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config")
    ap.add_argument("--out", default="results/mismatch")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args(argv)
    spec = load_yaml(args.config)
    out_dir = make_run_dir(args.out, spec.get("name", "mismatch"), spec)
    write_json(out_dir / "summary.json", evaluate(spec, args.workers))
    print(f"wrote {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Check it imports and parses arguments**

Run: `.venv/bin/python -m ridbind.experiments.mismatch --help`
Expected: usage text beginning `usage: mismatch.py [-h] [--out OUT] [--workers WORKERS] config`

- [ ] **Step 3: Commit**

```bash
git add src/ridbind/experiments/mismatch.py
git commit -m "Add E1/E4 calibration-mismatch experiment CLI"
```

---

### Task 18: Figures

**Files:**
- Create: `src/ridbind/experiments/plots.py`

The colors are categorical slots 1–3 of the dataviz reference palette. They passed the palette validator for CVD separation. Aqua `#1baf7a` is below 3:1 contrast, so every line also has a direct label and a distinct marker. The figures are checked visually in Task 19.

- [ ] **Step 1: Write `src/ridbind/experiments/plots.py`**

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

# Categorical slots 1-3 of the dataviz reference palette, validated for CVD
# separation. Aqua is below 3:1 contrast, so every line also gets a direct
# label and a distinct marker.
STYLE = {
    "proposed": {"color": "#2a78d6", "marker": "o", "label": "Proposed (cross-receiver consistency)"},
    "baseline": {"color": "#eb6834", "marker": "s", "label": "Localize-then-compare"},
    "oracle": {"color": "#1baf7a", "marker": "^", "label": "Oracle (known radio map)"},
}
INK, MUTED, GRID = "#1f1f1e", "#6b6a64", "#e4e3dd"
# Vertical label offsets (points) so direct labels of coinciding lines stay readable.
LABEL_DY = {"proposed": 9, "baseline": 0, "oracle": -9}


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
            r = res[d]["windows"][wi]
            ax.fill_between(seps, r["pd_ci_lo"], r["pd_ci_hi"], color=st["color"], alpha=0.12, linewidth=0)
            ax.plot(seps, r["pd"], color=st["color"], marker=st["marker"], markersize=6, linewidth=1.5)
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
    handles = [plt.Line2D([], [], color=s["color"], marker=s["marker"], label=s["label"]) for s in STYLE.values()]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(out, dpi=200)
    plt.close(fig)


def plot_radius_sweep(summary: dict, axis: str, window_s: float, out: Path) -> None:
    wi = summary["windows_s"].index(window_s)
    cap = max(summary["seps_m"])
    # The base point sits on every sweep line.
    pts = [e for e in summary["entries"] if e["axis"] in (axis, "base")]
    fig, ax = plt.subplots(figsize=(4.8, 3.6))
    for k, (d, st) in enumerate(STYLE.items()):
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
        ax.annotate(d, (xs[-1], ys[-1]), xytext=(4, LABEL_DY[d]), textcoords="offset points", color=INK, fontsize=8, va="center")
    ax.axhline(cap, color=MUTED, linestyle=":", linewidth=0.8)
    ax.set_yscale("log")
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

- [ ] **Step 2: Check it imports**

Run: `.venv/bin/python -m ridbind.experiments.plots --help`
Expected: usage text beginning `usage: plots.py`

- [ ] **Step 3: Commit**

```bash
git add src/ridbind/experiments/plots.py
git commit -m "Add E2 figures: P_D vs separation and radius vs sweep axis"
```

---

### Task 19: Smoke configs and end-to-end smoke run

**Files:**
- Create: `configs/smoke/e2.yaml`, `configs/smoke/e1.yaml`, `configs/smoke/e3.yaml`

- [ ] **Step 1: Write `configs/smoke/e2.yaml`**

```yaml
base: {extent_m: 400.0, grid_res_m: 4.0, n_receivers: 5, duration_s: 20.0, localizer_res_m: 20.0}
attack: {kind: follower}
sweep: {n_receivers: [4], rho_los: [0.9]}
seps_m: [0, 20, 80]
windows_s: [10, 20]
p_fa: 0.1
target_pd: 0.9
n_null: 60
n_alt: 30
n_env: 3
n_min: 50
seed: 1
```

- [ ] **Step 2: Write `configs/smoke/e1.yaml`**

```yaml
name: e1_smoke
base: {extent_m: 400.0, grid_res_m: 4.0, n_receivers: 5, duration_s: 20.0, localizer_res_m: 20.0}
attack: {kind: follower}
seps_m: [40]
windows_s: [20]
p_fa: 0.1
n_null: 60
n_alt: 30
n_env: 3
n_min: 50
seed: 1
tests:
  - {name: control, overrides: {}}
  - {name: rx_pos_error_20m, overrides: {rx_pos_error_m: 20.0}}
```

- [ ] **Step 3: Write `configs/smoke/e3.yaml`**

```yaml
base: {extent_m: 400.0, grid_res_m: 4.0, n_receivers: 5, duration_s: 20.0, localizer_res_m: 20.0}
attack: {kind: follower}
attacks:
  - {name: A0_ground, attack: {kind: ground_static}}
  - {name: A1_40m, attack: {kind: follower, sep_m: 40.0}}
p_fa: 0.1
drift: 0.5
n_null: 60
n_alt: 30
n_env: 3
seed: 1
```

- [ ] **Step 4: Run every CLI on the smoke configs**

```bash
P=.venv/bin/python
$P -m ridbind.experiments.binding_radius configs/smoke/e2.yaml --out results/smoke --workers 3
R=$(ls -d results/smoke/e2_* | tail -1)
$P -m ridbind.experiments.verdict $R/summary.json --window-s 20
$P -m ridbind.experiments.plots $R/summary.json --window-s 20
$P -m ridbind.experiments.mismatch configs/smoke/e1.yaml --out results/smoke --workers 3
$P -m ridbind.experiments.sequential configs/smoke/e3.yaml --out results/smoke --workers 3
```
Expected:
- Each command ends with a `wrote ...` line, or for verdict, a markdown table.
- `$R` contains `config.json`, `summary.json`, `verdict.md`, and `figures/` with `pd_vs_separation_base.png` and `radius_vs_n_receivers.png`.
- The smoke verdict may say FAIL; smoke sample sizes are too small to mean anything.

- [ ] **Step 5: Look at both figures**

Open `$R/figures/*.png`. Check that:
- the x axis starts at 0 with ticks at the tested separations;
- direct labels do not overlap lines in an unreadable way;
- unreached radii appear as hollow markers above the dotted line.

- [ ] **Step 6: Run the whole test suite**

Run: `.venv/bin/pytest -q`
Expected: `44 passed`

- [ ] **Step 7: Commit**

```bash
git add configs/smoke
git commit -m "Add smoke experiment configs"
```

---

### Task 20: Full experiment configs and E1

**Files:**
- Create: `configs/e1_calibration.yaml`, `configs/e2_binding_radius.yaml`, `configs/e3_time_to_decision.yaml`, `configs/e4_robustness.yaml`

- [ ] **Step 1: Write the four configs**

`configs/e1_calibration.yaml`:
```yaml
# E1: does the false-alarm rate hold when the calibration world differs from the test world?
name: e1_calibration
base: {}
attack: {kind: follower}
seps_m: []
windows_s: [10, 30, 60]
p_fa: 0.01
n_null: 2000
n_alt: 0
n_env: 50
n_min: 2000
seed: 20261101
tests:
  - {name: control, overrides: {}}
  - {name: decorr_10m, overrides: {shadow_decorr_m: 10.0, los_decorr_m: 10.0}}
  - {name: decorr_50m, overrides: {shadow_decorr_m: 50.0, los_decorr_m: 50.0}}
  - {name: logdist_pathloss, overrides: {pl_model: logdist}}
  - {name: rayleigh_like_fading, overrides: {rician_k_db: 0.0}}
```

`configs/e2_binding_radius.yaml`:
```yaml
# E2: binding radius vs. receivers, shadowing decorrelation, cross-band correlation, altitude, speed.
base: {}
attack: {kind: follower, lag_s: 0.0, jitter_m: 0.0}
sweep:
  n_receivers: [4, 6, 12]
  shadow_decorr_m: [10.0, 50.0]
  rho_los: [0.3, 0.5, 0.7, 0.9]
  rho_nlos: [0.5]
  altitude_m: [30.0, 120.0]
  speed_mps: [5.0, 15.0]
seps_m: [0, 5, 10, 20, 40, 80, 160, 320]
windows_s: [10, 30, 60]
p_fa: 0.01
target_pd: 0.9
n_null: 2000
n_alt: 300
n_env: 50
n_min: 2000
seed: 20261102
```

`configs/e3_time_to_decision.yaml`:
```yaml
# E3: CUSUM time to decision per attacker class over a 60 s horizon.
base: {}
attack: {kind: follower}
attacks:
  - {name: A0_ground_relay, attack: {kind: ground_static}}
  - {name: A1_decoy_20m, attack: {kind: follower, sep_m: 20.0}}
  - {name: A1_decoy_40m, attack: {kind: follower, sep_m: 40.0}}
  - {name: A1_decoy_80m, attack: {kind: follower, sep_m: 80.0}}
  - {name: A2_formation_5m, attack: {kind: follower, sep_m: 5.0, lag_s: 1.0, jitter_m: 2.0}}
  - {name: A2_formation_10m, attack: {kind: follower, sep_m: 10.0, lag_s: 2.0, jitter_m: 3.0}}
p_fa: 0.01
drift: 0.5
n_null: 2000
n_alt: 300
n_env: 50
seed: 20261103
```

`configs/e4_robustness.yaml`:
```yaml
# E4: P_FA and P_D when antennas, channel model, or receiver survey differ from calibration.
name: e4_robustness
base: {}
attack: {kind: follower}
seps_m: [20, 80]
windows_s: [30, 60]
p_fa: 0.01
n_null: 2000
n_alt: 300
n_env: 50
n_min: 2000
seed: 20261104
tests:
  - {name: control, overrides: {}}
  - {name: antenna_sigma_4db, overrides: {antenna_sigma_db: 4.0}}
  - {name: channel_model_mismatch, overrides: {pl_model: logdist, rician_k_db: 0.0}}
  - {name: rx_survey_error_5m, overrides: {rx_pos_error_m: 5.0}}
  - {name: rx_survey_error_20m, overrides: {rx_pos_error_m: 20.0}}
```

- [ ] **Step 2: Align the E2 sweep with P0**

The config above already sweeps `rho_los` over 0.3–0.9 around the P0 base of 0.0, plus a `rho_nlos` sensitivity at 0.5, and `shadow_decorr_m` over 10 and 50 m around 20 m. `base: {}` means SimConfig defaults, which are the P0 values. Confirm these match `docs/literature/p0-parameters.md`; no edit is expected.

- [ ] **Step 3: Run E1**

Run: `.venv/bin/python -m ridbind.experiments.mismatch configs/e1_calibration.yaml --out results/e1 --workers 8`
Expected: one line per test, e.g. `control {'proposed': [...], 'baseline': [...], 'oracle': [...]}`, then `wrote results/e1/e1_calibration_<hash>/summary.json`. Runtime is roughly 5–10 minutes.

- [ ] **Step 4: Check calibration validity**

For the `control` test, every detector and window must have a P_FA Wilson interval (`ci` in `summary.json`) that contains 0.01. If `control` fails, stop: the calibration procedure itself is broken. Debug with superpowers:systematic-debugging before running anything else. Mismatch tests may exceed 0.01; record by how much. Do not "fix" them.

- [ ] **Step 5: Commit configs**

```bash
git add configs/e1_calibration.yaml configs/e2_binding_radius.yaml configs/e3_time_to_decision.yaml configs/e4_robustness.yaml
git commit -m "Add full E1-E4 experiment configs"
```

---

### Task 21: E2 binding radius, verdict, and figures

- [ ] **Step 1: Run E2 in the background and log it**

Run: `.venv/bin/python -m ridbind.experiments.binding_radius configs/e2_binding_radius.yaml --out results/e2 --workers 8 2>&1 | tee results/e2_run.log`
Expected: 13 lines of the form `<axis>=<value>: radius at 60 s {...}`, then `wrote results/e2/e2_<hash>/summary.json`. Runtime is roughly 30–45 minutes; `summary.json` is rewritten after each sweep point, so partial results survive interruption.

- [ ] **Step 2: Apply the kill criterion**

Run: `R=$(ls -d results/e2/e2_* | tail -1); .venv/bin/python -m ridbind.experiments.verdict $R/summary.json --window-s 30`
Expected: a markdown table headed `# Kill-criterion verdict: PASS` or `FAIL`, also written to `$R/verdict.md`.

- [ ] **Step 3: Generate figures and look at them**

Run: `.venv/bin/python -m ridbind.experiments.plots $R/summary.json --window-s 30`
Open each PNG in `$R/figures/`. Check the sanity conditions:
- at separation 0, every detector's P_D is within its CI of 0.01;
- the oracle's radius is at most the proposed radius at every sweep point.

A violation is a bug to diagnose, not a result.

- [ ] **Step 4: If FAIL, stop and report**

Do not change detectors, thresholds, or parameters to reach PASS. Record the numbers in Task 23 and tell the user. The spec's pivots (same-band pairs; TDOA) need a new spec section, not a quick edit.

---

### Task 22: E3 and E4

- [ ] **Step 1: Run E3**

Run: `.venv/bin/python -m ridbind.experiments.sequential configs/e3_time_to_decision.yaml --out results/e3 --workers 8`
Expected: three lines (proposed, baseline, oracle), each listing the detected fraction per attack, then `wrote results/e3/e3_<hash>/summary.json`.

- [ ] **Step 2: Run E4**

Run: `.venv/bin/python -m ridbind.experiments.mismatch configs/e4_robustness.yaml --out results/e4 --workers 8`
Expected: one line per test, then `wrote results/e4/e4_robustness_<hash>/summary.json`.

- [ ] **Step 3: Sanity-check E4**

`rx_survey_error_*` must leave the proposed detector's P_FA and P_D unchanged up to sampling noise, because it never uses receiver positions. If they differ by more than their Wilson intervals allow, find out why before recording anything.

---

### Task 23: Record P3 results and update PLAN.md

**Files:**
- Create: `docs/results/p3-results.md`
- Modify: `PLAN.md`

- [ ] **Step 1: Write `docs/results/p3-results.md`**

Sections, each with numbers copied from the `summary.json` files and the run directory name (hash) they came from:

1. **Verdict:** PASS/FAIL, the base-config radii at T = 30 s for all three detectors, the ratio, and the break-even rho_los.
2. **E1:** the P_FA table per test, detector and window.
3. **E2:** radius per sweep point at T = 30 s and 60 s; name the figures.
4. **E3:** detected fraction and median time to decision per attack and detector.
5. **E4:** P_FA and P_D per test, both calibrated on base and calibrated on the test config.
6. **Limitations observed:** anything the runs exposed, e.g. formation decoys inside the radius, or sensitivity to rho_los.

Follow research-writing-voice: report numbers beside their metric, and state claims with their conditions (simulation, parameter values from P0).

- [ ] **Step 2: Update `PLAN.md`**

Tick the completed P0–P3 checkboxes, set the progress percentage, and replace "Next actions" with the post-verdict branch:
- PASS → write plans for E5 (fingerprint), E6 (UTM loop), and the paper draft.
- FAIL → write a spec section for the same-band pivot, with measuring same-band LOS correlation on cheap hardware as its decisive experiment.

- [ ] **Step 3: Commit**

```bash
git add docs/results/p3-results.md PLAN.md
git commit -m "Record P3 results and kill-criterion verdict"
```

---

## Execution deviations log

Where the committed code differs from the code blocks above, the committed code is authoritative.

1. **2026-10-24, Task 18 (plots):** unreached radii are staggered per detector (`cap * (1.1 + 0.1 k)`) so coinciding hollow markers stay visible. Commit 7517176.
2. **2026-10-24, Task 20 (E1):** the first E1 control run flagged P_FA 0.003 for the proposed detector at T = 30 s (Wilson interval [0.0014, 0.0065]). Systematic debugging found:
   - calibration is unbiased: median P_FA 0.0095 over 400 environment splits;
   - the Wilson check ignored threshold-estimation error and environment clustering: 40 trials per environment, ICC 0.04–0.20;
   - no single outlier environment: 19 calibration exceedances came from 14 environments.

   Fix, commit 819c4cf:
   - `bootstrap_rate_interval` in `detectors/calibration.py`: an environment-cluster bootstrap that re-estimates the threshold. It is paired for E2 and unpaired for E1/E4 base calibration.
   - `trial_envs` in `experiments/engine.py`.
   - `rates()` now reports `ci` (cluster) and `ci_iid` (Wilson).
   - Full configs use `n_null: 4000`, `n_env: 400`.
   - **New Task 20 Step 4 criterion:** the control test's cluster `ci` must contain 0.01 for every detector and window.

   The kill criterion and detectors are unchanged.
