# Hybrid Binding Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Implement the hybrid detector and pure-timing baselines from `docs/superpowers/specs/2026-10-25-hybrid-binding-design.md`, run H1–H5, and apply its pre-registered criterion (spec §5).

**Architecture:** Extends `ridbind` on `impl/p0-p3`.
- `tdoa_track` (independent per-bin airframe-fix error) supplies map labels (`hyb_label_source = "tdoa"`) and test-time airframe fixes.
- `MapDetector.series` gains a corridor-constrained path GLRT (`hybrid`).
- `detectors/tdoa.py` gives pure-timing baselines.
- Everything is off by default (`hyb_enabled = False`, `hyb_label_source = "claim"`), so P3 and pivot runs reproduce unchanged.

**Format note:** unlike the two earlier plans, code is written test-first directly in the repo rather than prototyped and pasted here. The change is small, and the user asked for direct execution. Each task names its tests and commit; the commits are the code record.

## Tasks

- [ ] **Task 1: Settings + TDOA fixes + TDOA labels.**
  - Config: `hyb_enabled`, `hyb_label_source`, `hyb_track_r95_m`.
  - `tdoa_track` in `maps/training.py`. `training_flights` uses TDOA labels when asked, and claim poisoning then has no effect.
  - Tests (`tests/test_training.py`): fix error has the requested 95% radius and is independent across bins; TDOA-label flights are never poisoned and their labels stay near truth.
- [ ] **Task 2: Hybrid detector.**
  - `MapDetector.series(..., airframe_fix_xy=None)` adds `hybrid` when fixes are given.
  - Tests (`tests/test_joint.py`): noiseless module on the fixed track gives ≈ 0; a module outside the corridor gives a large statistic; no fixes means no `hybrid` key.
- [ ] **Task 3: Pure-timing baselines.**
  - `detectors/tdoa.py` with `TDOA_ONLY_R95 = (15, 50, 150)`.
  - Tests (`tests/test_tdoa.py`): keys and shapes; the mean statistic grows with separation and shrinks as error falls.
- [ ] **Task 4: Engine wiring.**
  - `detector_names` adds `hybrid` and `tdoa_only_*` when `hyb_enabled` (requires maps); `run_trial` draws airframe fixes.
  - Tests (`tests/test_engine.py`): names; shapes in a small hybrid run; enabling the hybrid without maps raises.
- [ ] **Task 5: Verdict and figures.**
  - `hybrid_verdict` with `--mode hybrid` (spec §5 conditions).
  - Plot styles: hybrid violet `#4a3aa7`, tdoa_only red `#e34948`, both validated. Hybrid figures show oracle, hybrid, joint, tdoa_only_50, P3 proposed and claim check.
  - Tests (`tests/test_verdict.py`): each condition flips independently.
- [ ] **Task 6: Smoke config and run** (`configs/smoke/h_radius.yaml`). Full suite passes; figures checked by eye.
- [ ] **Task 7: H5 calibration** (`configs/h5_calibration.yaml`, control only). Every hybrid and tdoa_only cell's cluster `ci` contains 0.01; on failure, stop and debug.
- [ ] **Task 8: H1–H4 run** (`configs/h_radius.yaml`), verdict `--mode hybrid --window-s 30`, sanity checks (oracle ≤ hybrid radius; zero-separation cells, minding the zero-count interval artifact), figures.
- [ ] **Task 9: Results** `docs/results/h-results.md` (generated tables, claims re-checked), `PLAN.md`, push.
