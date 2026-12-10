# Remote ID binding experiments

This repository contains the simulator and evaluation data for testing whether a broadcast Remote ID module and an independently observed aircraft downlink travel on the same aircraft. The experiments generate their own flight trajectories, receiver observations, and radio maps. The frozen evaluation covers nine conditions and 90,900 simulated flights.

## Install

Use Python 3.12.14 on Linux or macOS for exact reanalysis of the archived scores. The production manifest records the scientific dependency versions, which are pinned in [requirements-frozen.txt](requirements-frozen.txt).

```sh
git clone https://github.com/byungkim113/Remote-ID-Binding.git
cd Remote-ID-Binding
git checkout experiments-v1
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-frozen.txt -e '.[dev]'
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p reproduced
export MPLCONFIGDIR="$PWD/reproduced/matplotlib"
```

Run the commands below from the repository root. New outputs go under `reproduced/`.

## Reanalyze the 81 saved score archives

Copy the archived run into a working directory. The analysis checks the score-file checksums, simulation source hashes, protocol, and dependency versions. It recalculates the thresholds from the saved calibration scores and recomputes the detection rates, binding radii, and uncertainty estimates.

```sh
mkdir -p reproduced/score-reanalysis
cp -R results/frozen-production/. reproduced/score-reanalysis/
python -m ridbind.experiments.frozen configs/frozen_validation.yaml --out reproduced/score-reanalysis --analysis-only
cmp results/frozen-production/summary.json reproduced/score-reanalysis/summary.json
python -m ridbind.experiments.frozen_report reproduced/score-reanalysis
```

A successful `cmp` prints nothing. The [saved summary](results/frozen-production/summary.json) has SHA-256 `e21e35233ff14fe7d591b4215c925398b0ccde357e68a533eccfa1c9dc29fd04`. The [run manifest](results/frozen-production/manifest.json) records the software and source files used for the original run. The recorded commit ID predates preparation of this public repository. The archived source-file hashes allow direct verification.

## Regenerate the tables and figure

```sh
python scripts/export_manuscript_results.py
diff -r results/frozen-exports/generated reproduced/exports/generated
```

The exporter reads the saved summary and writes three numerical tables, a CSV of the 144 plotted estimates, an export manifest, and a six-panel figure in PDF and PNG formats. The [reference exports](results/frozen-exports) allow direct comparison. To use a newly simulated run, pass `--summary reproduced/full/summary.json --out reproduced/full-exports` to the exporter.

The archived PDF and PNG were produced separately with Matplotlib 3.9.4. To reproduce their original rendering, use CPython 3.9.6 and the [figure environment](requirements-figure.txt). The commands below also compare the regenerated image files with the archived versions.

```sh
python3.9 -m venv reproduced/figure-env
reproduced/figure-env/bin/python -m pip install -r requirements-figure.txt
reproduced/figure-env/bin/python scripts/export_manuscript_results.py --out reproduced/reference-render
cmp results/frozen-exports/figures/frozen_primary.pdf reproduced/reference-render/figures/frozen_primary.pdf
cmp results/frozen-exports/figures/frozen_primary.png reproduced/reference-render/figures/frozen_primary.png
```

## Run the simulation from scratch

The small configuration exercises simulation, calibration, reanalysis, and report generation. The full configuration uses the production sample counts, separate calibration and evaluation environments, and four workers. The original full run took about 24 hours. Use a fresh output directory for a fresh run.

```sh
python -m ridbind.experiments.validation_job configs/smoke/frozen_validation.yaml --out reproduced/smoke --workers 2
python -m ridbind.experiments.validation_job configs/frozen_validation.yaml --out reproduced/full --workers 4
```

The [frozen protocol](configs/frozen_validation.yaml) specifies the seeds, environments, flight counts, separation grid, noise conditions, and resampling settings. The [production report](results/frozen-production/report.md) and [rates CSV](results/frozen-production/rates.csv) give the archived results.

## Rerun the development experiments

Each module takes a configuration file, an output directory, and a worker count. For example, the command below runs the development calibration for the final detector.

```sh
python -m ridbind.experiments.mismatch configs/fv3_calibration.yaml --out reproduced/development --workers 4
```

| Experiment | Module after `python -m` | Files under `configs/` |
| --- | --- | --- |
| Detector calibration | `ridbind.experiments.mismatch` | `e1_calibration.yaml`, `m5_calibration.yaml`, `h5_calibration.yaml`, `f6_calibration.yaml`, `fv2_calibration.yaml`, `fv3_calibration.yaml` |
| Development binding radii | `ridbind.experiments.binding_radius` | `e2_binding_radius.yaml`, `m1_m4_radius.yaml`, `h_radius.yaml`, `f_radius.yaml`, `fv2_radius.yaml`, `fv3_radius.yaml` |
| Sequential detection | `ridbind.experiments.sequential` | `v3_attacks.yaml` |
| Sensitivity to the measurement setup | `ridbind.experiments.binding_radius` | `v3_radius.yaml` |
| Changing radio conditions | `ridbind.experiments.mismatch` | `v3_robustness.yaml` |

The [run ledger](docs/results/run-ledger.md) records which development runs completed and where a sweep stopped early. Their configurations and available summaries were retained. Recomputing uncertainty for those runs requires simulating the trials again because the original per-trial scores and calibration outputs were not archived.

## Test the installation

```sh
python -m pytest -q
```
