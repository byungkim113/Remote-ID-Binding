# AICAP carrier-binding validation

This SSD workspace tests whether the existing fused radio-map/timing detector retains a benefit against a timing comparator that uses the simulator's temporal covariance.

Workspace: `/Volumes/PortableSSD/rid-binding-validation-20261106`.
Branch: `validation/frozen-20261106`. Original repository: `/Volumes/PortableSSD/rid-binding`.
The plan was started on November 6; implementation and verification resumed on November 9 after remounting the SSD.

## Status

171 tests pass, including a real simulation-to-report job. Smoke summaries reproduce exactly from saved scores. These checks establish software behavior, not the paper's scientific result.

The production protocol contains nine conditions, 400 independent calibration sites and 400 independent evaluation sites per condition, 4,000 calibration flights, 4,000 honest test flights and 300 attack flights at each of seven separations: 90,900 scored flights in total. It keeps the paper's main simulator resolution and map-training counts. Four workers are used, with one numerical-library thread per process. A small full-resolution benchmark suggests several hours of runtime; this is an estimate, not a completion promise.

Read `results/frozen-production/status.json` for the recorded job state and `results/production-run.log` for current phases. `state: complete` is written only after all conditions, exact archived reanalysis and report generation succeed. If the process is killed or the drive disconnects, a running status may be stale; check the process or use the resume command below. Keep the SSD mounted while the job runs.

## Run or resume

Run from this workspace. The existing Python environment is already on the SSD.

```sh
cd /Volumes/PortableSSD/rid-binding-validation-20261106
export PYTHONPATH="$PWD/src"
export PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1
export MPLCONFIGDIR="$PWD/results/matplotlib-cache"
/Volumes/PortableSSD/rid-binding/.venv/bin/python -m ridbind.experiments.validation_job configs/frozen_validation.yaml --out results/frozen-production --workers 4
```

Completed pools are reused only after checksum and metadata verification. The same output directory rejects source, protocol or dependency drift. A new protocol requires a new directory and an explicit new evaluation; do not change the frozen configuration after inspecting results. An interrupted pool without a completed archive is regenerated deterministically. Missing calibration/threshold prerequisites for existing evaluation data are rejected.

To reanalyze without simulation:

```sh
/Volumes/PortableSSD/rid-binding/.venv/bin/python -m ridbind.experiments.frozen configs/frozen_validation.yaml --out results/frozen-production --analysis-only
/Volumes/PortableSSD/rid-binding/.venv/bin/python -m ridbind.experiments.frozen_report results/frozen-production
```

To run tests with all temporary files on the SSD:

```sh
/Volumes/PortableSSD/rid-binding/.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=results/test-tmp
```

## Outputs

Each condition stores calibration and honest/attack NPZ archives, SHA-256 receipts, thresholds, and summaries. The root manifest records resolved configurations, seeds, dependency versions, source hashes and commit. The automatic job generates `report.md`, `rates.csv`, all-condition `summary.json`, and standalone PDF/PNG detection curves after complete execution. `status.json` records successful reanalysis or a failure.

The design and checked TDD plan are under `docs/superpowers/`. Test evidence is under `results/tdd/`. The small smoke run at `results/frozen-smoke-20261109-01/` is visibly labeled as software validation only; the full-resolution timing benchmark also uses too few flights for scientific inference.

## Interpretation limits

The new timing comparator knows the simulator's AR(1) covariance and is designed for constant-offset attacks. Its assumptions are stronger than an unknown real-world covariance estimate. Rate and radius intervals are approximate and pointwise; the binomial endpoint floor does not confer exact cluster coverage. The false-alarm check uses a prespecified 2% upper interval bound at a nominal 1% target. Censored paired radius differences remain unidentified. All outcomes, including reversals and failed calibration checks, are retained.

The new evaluation does not retroactively validate older developmental intervals or sequential decision times, and it supplies no hardware evidence. Historical paper results remain unchanged.

## Manuscript inputs

`submission/drones_draft/` contains the revised LaTeX and compiled PDF with Byung Kim and Yucheng Wang only. Oscar was removed at the user's request. Contribution roles, the conflict-of-interest declaration and repository availability still require author confirmation as stated in that draft. `submission/AICAP_original.pdf` preserves the supplied original; `paper/` preserves the repository's historical source. Nothing was uploaded or published.
