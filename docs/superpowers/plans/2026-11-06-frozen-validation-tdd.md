# Frozen Carrier-Binding Validation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Implement and execute a reproducible held-out evaluation of fused v3 against correlation-aware timing, with archived scores and uncertainty estimates.

**Architecture:** Extend the simulator with an opt-in GLS score without changing current detector observations. A separate frozen runner generates disjoint calibration and evaluation environments and writes immutable score archives. A pure analysis module regenerates all summaries from those archives.

**Tech Stack:** Existing Python 3.12 SSD environment; NumPy, SciPy, PyYAML, Matplotlib, pytest; git worktree on exFAT.

**Design:** `docs/superpowers/specs/2026-11-06-frozen-validation-design.md`.
**Workspace:** `/Volumes/PortableSSD/rid-binding-validation-20261106`.
**Python:** `/Volumes/PortableSSD/rid-binding/.venv/bin/python`.
**Execution:** Inline orchestration, isolated component implementation and independent review where useful. User already authorized plan execution; no further design approval is needed.

Every test command below uses `env PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` and pytest `-p no:cacheprovider --basetemp=results/test-tmp`. Save red and green logs under `results/tdd/`. Use real numerical inputs and real simulator smoke tests, not mocks of the behavior being tested.

## Task 0: Preserve inputs and establish baseline

- [x] Create isolated SSD worktree on branch `validation/frozen-20261106` from `53c11fb`.
- [x] Copy original paper, revised PDF and LaTeX package into `submission/`.
- [x] Run the existing 81 tests; record baseline. Initial setup lacked the parent of pytest's temporary directory; create `results/` and rerun before implementation.

## Task 1: Known-covariance timing comparator

**Modify:** `src/ridbind/config.py`, `src/ridbind/detectors/tdoa.py`, `src/ridbind/experiments/engine.py`.
**Create:** `tests/test_timing_gls.py`.

- [x] Write failing tests for an exposed `tdoa_gls_series(airframe_fix_xy, fixes, airframe_r95_m, tau_s, step_s)` API. Verify against a dense GLS calculation for tau 0 and 5, including a one-bin prefix:

```python
D = module - airframe
R = np.exp(-np.abs(np.arange(n)[:, None] - np.arange(n)[None, :]) / 5.0)
q = np.linalg.solve(R, np.ones(n))
expected = np.sum((q @ D[:n])**2) / (((50**2 + 10**2)/2.448**2) * q.sum())
assert np.cumsum(series)[n-1] == pytest.approx(expected)
```

Also test rotation/translation invariance, independent-sample scaling, persistent-error information saturation, invalid arrays/parameters, and zero separation. Test opt-in registration and equality of every legacy score with the flag on/off under the same seed.
- [x] Run `python -m pytest tests/test_timing_gls.py -q` and record the expected missing-feature failure.
- [x] Add `timing_gls_enabled: bool = False`. Compute every prefix in O(n) using the AR(1) weights; return prefix increments under keys `tdoa_gls_15`, `tdoa_gls_50`, `tdoa_gls_150`. Reject invalid input explicitly. Add names and computation only with hybrid mode and the flag enabled. Use the already generated airframe/module fixes.
- [x] Run new and existing TDOA/engine tests; save green evidence. Review statistical scope and unchanged legacy scores.

## Task 2: Frozen manifest and trial archive

**Create:** `src/ridbind/experiments/frozen_io.py`, `tests/test_frozen_io.py`.

- [x] Test protocol/source fingerprint stability, rejection of changed input on resume, exact compressed-array round trip, detection of corrupted archives, and prohibition on replacing existing archives with different data.

```python
manifest = freeze_manifest(out, spec)
assert freeze_manifest(out, spec) == manifest
with pytest.raises(ValueError, match='frozen'):
    freeze_manifest(out, {**spec, 'seed': spec['seed'] + 1})
write_archive(out/'calibration.npz', arrays, metadata)
loaded, meta = read_archive(out/'calibration.npz')
np.testing.assert_array_equal(loaded['scores'], arrays['scores'])
assert meta == metadata
```

- [x] Run tests red before creating implementation.
- [x] Implement JSON-normalized SHA-256 fingerprints, complete resolved configuration and version metadata, exclusive creation of the freeze file, atomic compressed NPZ writes and SHA-256 sidecars. Reuse only archives with matching metadata and verified bytes. Reject object arrays and invalid schema.
- [x] Run tests green and verify that no writes go outside the SSD.

## Task 3: Paired uncertainty analysis from saved scores

**Create:** `src/ridbind/experiments/frozen_analysis.py`, `tests/test_frozen_analysis.py`.

Array contract: calibration `(Ncal,D,W)`; honest `(Nhonest,D,W)`; each attack separation `(Nalt,D,W)`; environment arrays matching trial rows. `summarize_condition(cal, cal_env, test_by_sep, test_env_by_sep, detector_names, windows, p_fa, target_pd, n_boot, seed)` returns per-detector point estimates, rate/radius intervals and paired fusion-minus-GLS comparisons.

- [x] Write tests using small, hand-checkable score populations. Identical detector scores must give exactly zero paired differences. Independent pool IDs must be accepted; resample the same environments across detectors. A high-scoring attack yields detection 1 but a nonzero uncertainty width; a never-detected attack gives an explicitly unbounded radius, without NaN JSON. Direct bootstrap radius intervals must not be mislabeled inversion of pointwise bands.

```python
summary = summarize_condition(cal, ce, tests, te, names, [30], .1, .9, 100, 9)
assert summary['comparisons'][0]['radius_difference_m'] == 0
assert summary['comparisons'][0]['radius_difference_ci_m'] == [0, 0]
assert summary['detectors'][names[0]]['windows'][0]['pd_ci_hi'][0] > 0
```

- [x] Run red. Implement independent calibration/test cluster draws; common draws across detectors/separations; replicate threshold recalibration; first-crossing radius; nearest-order-statistic percentiles for extended-real values; conservative binomial floor for rate endpoints; JSON-safe unbounded markers. Preserve pointwise/approximate interval labels and the predeclared 2% upper false-alarm check.
- [x] Run green, including deterministic replay and asymmetric clustered examples. Check expected signs and censoring explicitly.

## Task 4: Disjoint-pool runner and reproducible CLI

**Create:** `src/ridbind/experiments/frozen.py`, `tests/test_frozen.py`, `configs/frozen_validation.yaml`, `configs/smoke/frozen_validation.yaml`.

- [x] Test resolved protocol validation (strict increasing separations/windows, unique condition names, distinct seeds, sufficient counts), a real small-simulator end-to-end run, exact resume, analysis-only replay, and threshold/score agreement with independently calculated quantiles. Check the manifest predates calibration, and calibration scores/threshold files exist before the evaluation pool is simulated. Reject inconsistent state rather than overwrite.

```python
run_protocol(spec, tmp_path, workers=1)
assert (tmp_path/'manifest.json').exists()
assert (tmp_path/'base'/'calibration.npz').exists()
assert (tmp_path/'base'/'thresholds.json').exists()
assert (tmp_path/'base'/'honest.npz').exists()
before = (tmp_path/'summary.json').read_bytes()
run_protocol(spec, tmp_path, workers=1, analysis_only=True)
assert (tmp_path/'summary.json').read_bytes() == before
```

- [x] Run red. Build each condition from the base config and explicit overrides; force the GLS opt-in. Allocate `seed + 10*i` to calibration and `seed + 10*i + 1` to evaluation. Calibration run stream 100, honest stream 200, attack streams 300+j. Persist per-window scores and trial/environment IDs. Use a separate call to `simulate` for each environment pool. Do not refit thresholds on honest tests.
- [x] Resume completed pools, save summaries per condition, compare stress-condition tests under base and own calibration thresholds, and expose `--analysis-only` without invoking simulation. Freeze all numeric defaults including bootstrap seed/count. Explicitly record protocol purpose `smoke` or `production`.
- [x] Run smoke end to end, then analysis-only; compare all summary bytes. Verify serial/parallel detector determinism via existing engine tests. Run entire test suite.

## Task 5: Reports, figures and production execution

**Create:** `src/ridbind/experiments/frozen_report.py`, `tests/test_frozen_report.py`, `docs/results/frozen-validation-2026-11-06.md`.
**Update:** this plan and `PLAN.md` with factual completion status.

- [x] Test table generation on finite, infinite and failed-calibration examples. Reports must say smoke when applicable and preserve failure/inconclusive outcomes. Plot intervals as pointwise; show fused, legacy timing and GLS curves separately.
- [x] Run red; implement JSON-to-Markdown/CSV and standalone PDF/PNG figures using archived summaries. Include run manifest hash and exact reproduce commands. Run green.
- [x] Benchmark full-resolution two-environment/two-flight setup without looking at scientific comparisons; record time and estimated production cost. Freeze the production config and code before launch. Production counts/conditions are in the design and must not be reduced based on observed effects.
- [x] Execute `python -m ridbind.experiments.validation_job configs/frozen_validation.yaml --out results/frozen-production --workers 4`, with thread counts 1, caches and logs on SSD. Monitor progress, preserve checkpoints, and resume the same frozen protocol after operational interruptions only.
- [x] Reanalyze exclusively from archived scores; render report and plots. Record complete counts and archive integrity. Distinguish completed production conditions from any outstanding jobs.
- [x] Review implementation against the design, then review code quality. Run final tests after justified fixes. Record TDD evidence, code version, original/paper inputs and remaining scientific limits. Do not silently replace the manuscript's historical figure with results from a different protocol.

## Completion criteria

All code tests pass; the new score agrees with dense GLS; existing scores are unchanged; no calibration/evaluation environment overlap; thresholds and per-trial scores are archived; rerunning analysis reproduces summaries; all planned production conditions have terminal statuses and all completed results are reported, including failures. A smoke-only run is not completion of the scientific evaluation.

## Execution record (2026-11-09)

Implementation and review are complete: 171 tests pass. The real smoke experiment and archived reanalysis produce identical summary bytes; plots were rendered and inspected. A full-resolution benchmark (14 scored flights across 4 environment builds, 2 workers) took 11.8 s inside the runner. Production is 90,900 scored flights plus site-specific map training across 9 conditions, expected to take several hours with 4 workers. The automated job performs exact reanalysis, report generation and completion/failure recording. Its current state is `results/frozen-production/status.json`; production and scientific conclusions remain pending until that state is `complete`.

Additional TDD/review fixes: atomic locked archive publication and exact dtype/byte preservation; reject missing calibration prerequisites after evaluation; validate the reference base condition; preserve censored radius replicates and mark unidentified paired intervals explicitly; nondegenerate cluster/recalibration tests; automatic job completion/failure tests. All red/green logs are under `results/tdd/`. No scientific outcomes were used to select the production protocol.

## Completion record (2026-11-12)

The job completed all nine conditions at 04:50:28 UTC. Its saved-data reanalysis reproduced the summary exactly (SHA-256 `e21e35233ff14fe7d591b4215c925398b0ccde357e68a533eccfa1c9dc29fd04`). A separate completion audit verified all 81 score archives, 90,900 scored flights, disjoint calibration/evaluation environment IDs, the frozen source hashes, and the report, CSV, nine PDF figures and nine PNG figures. The manifest remains `7da8c7134b19d2c2580ddb688ce75261ade222081368cc243bcbf3ed6b80d671`, from source commit `cc0247fbbccbbd991e8de971fecea89fd020514f`. No scientific source or configuration changed during closeout.

The production persistent-error and altitude figures were inspected. The automatic plots are review artifacts; manuscript formatting still needs attention, including the unused negative extent and crowded near-zero ticks on the separation axes. The manuscript's historical figure has not been replaced.

Results, reversals and statistical limits are recorded in `docs/results/frozen-validation-2026-11-06.md` and `results/frozen-production/report.md`. This completes the TDD evaluation plan. Updating the manuscript to use the new protocol and results remains separate work.
