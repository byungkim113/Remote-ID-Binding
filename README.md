# Remote ID Binding

Code and simulations for **Binding Broadcast Remote ID to Aircraft Downlinks Using Timing and Learned Radio Maps**, by Byung Kim and Yucheng Wang. The detector compares a Remote ID module with an independently identified aircraft downlink using timing-derived positions and learned signal-strength maps.

The frozen evaluation tests whether this combination retains a benefit against a timing comparator that uses the simulator's temporal covariance. The repository includes source, configurations, tests, archived trial scores, reports, and the revised manuscript. It is private; repository access is controlled by the owner.

## Status

Production completed on 2026-11-12 at 04:50 UTC: **9/9 conditions, 90,900 scored flights**. Reanalysis from saved scores reproduced the summary exactly. The completion audit verified all 81 numerical archives, disjoint calibration/evaluation environments, and unchanged frozen source hashes. The final implementation test run recorded 171 passing tests in `results/tdd/final-suite.txt`.

The frozen protocol used 400 independent calibration sites and 400 independent evaluation sites per condition, 4,000 calibration flights, 4,000 honest test flights and 300 attack flights at each of seven separations. It retained the paper's main simulator resolution and map-training counts, with four workers and one numerical-library thread per process.

Read the [production report](results/frozen-production/report.md), [CSV results](results/frozen-production/rates.csv), and [execution record](docs/results/frozen-validation-2026-11-06.md). Nine PDF and nine PNG figures are saved beside the report. `results/frozen-production/status.json` records completion; no simulation remains running or needs to be resumed.

The results support a conditional fusion benefit, particularly with large or persistent timing errors. At 30 seconds and module r95 = 150 m, fusion improves the binding radius in six of nine conditions, but loses under log-distance path loss, increased antenna variation, and 120 m altitude. Under persistent errors, the radii are 33.6 m for fusion and 145.1 m for GLS timing. With independent errors at r95 = 50 m, 18.1 m versus 18.0 m establishes no advantage.

The [revised paper PDF](submission/AICAP_Drones_Draft.pdf) and [LaTeX package](submission/AICAP_Drones_LaTeX.zip) incorporate the frozen evaluation. The revision retains the previous structure and distinguishes older development studies from the new comparison. The current editable source is [submission/drones_draft/main.tex](submission/drones_draft/main.tex); `paper/` is historical source.

## Install and reproduce

Clone with an account that has repository access. Exact archived-score reanalysis uses Python 3.12.14 and the dependency versions in the production manifest. The figure/table export reads the saved JSON without running the simulator.

```sh
git clone https://github.com/byungkim113/Remote-ID-Binding.git
cd Remote-ID-Binding
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-frozen.txt
python -m pip install -e '.[dev]'
export PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1
export MPLCONFIGDIR="$PWD/results/matplotlib-cache"
python scripts/export_manuscript_results.py
```

This regenerates the manuscript's figure and three tables in `submission/drones_draft/`, plus a CSV of plotted points and a source-hash manifest. Compile the manuscript with:

```sh
cd submission/drones_draft
latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build main.tex
cd ../..
```

To reanalyze without simulation:

```sh
python -m ridbind.experiments.frozen configs/frozen_validation.yaml --out results/frozen-production --analysis-only
python -m ridbind.experiments.frozen_report results/frozen-production
```

The saved directory rejects source, protocol or dependency drift. A new configuration requires a new output directory and a separately identified evaluation. Completed pools are reused only after checksum and metadata verification. For a full simulation rerun, use a new directory:

```sh
python -m ridbind.experiments.validation_job configs/frozen_validation.yaml --out results/frozen-reproduction --workers 4
```

The full simulation is substantially more expensive than regenerating figures or reanalyzing scores. To run tests with temporary files in the project:

```sh
python -m pytest -q -p no:cacheprovider --basetemp=results/test-tmp
```

## Outputs

Each production condition stores calibration and honest/attack NPZ archives, SHA-256 receipts, thresholds, and summaries. The root manifest records resolved configurations, seeds, dependency versions, source hashes and commit. The release includes `report.md`, `rates.csv`, all-condition `summary.json`, nine standalone PDF/PNG detection curves, and `status.json` recording successful archived reanalysis. The manuscript uses separate figures exported from the same summary.

The design and checked TDD plan are under `docs/superpowers/`. Test evidence is under `results/tdd/`. The small smoke run at `results/frozen-smoke-20261109-01/` is visibly labeled as software validation only; the full-resolution timing benchmark also uses too few flights for scientific inference.

## Interpretation limits

The new timing comparator knows the simulator's AR(1) covariance and is designed for constant-offset attacks. Its assumptions are stronger than an unknown real-world covariance estimate. Rate and radius intervals are approximate and pointwise; the binomial endpoint floor does not confer exact cluster coverage. The false-alarm check uses a prespecified 2% upper interval bound at a nominal 1% target. Censored paired radius differences remain unidentified. All outcomes, including reversals and failed calibration checks, are retained.

The frozen evaluation does not retroactively validate older developmental intervals or sequential decision times, and it supplies no hardware evidence. Those historical point estimates are explicitly identified in the revised manuscript. One of the 27 own-calibration comparisons at 30 seconds misses the practical false-alarm check: receiver survey error of 20 m at module r95 = 15 m, where the GLS upper bound is 2.025%.

## Manuscript inputs

`submission/drones_draft/` contains the revised LaTeX and compiled PDF with Byung Kim and Yucheng Wang as equal contributors and co-corresponding authors. It includes the supplied contact details, matching CRediT roles, no-external-funding statement, confirmed no-conflicts statement, and a data-availability statement that accurately describes this private repository. The authors should verify the drafted contribution roles before submission.

`submission/AICAP_original.pdf` preserves the supplied original. `submission/history/2026-11-06/` preserves the prior draft and package. The [revision record](docs/results/paper-revision-2026-11-13.md) explains the scientific changes. Build scratch, temporary test data, process locks and machine-specific launch files are excluded; the scientific archives are included. This upload is not a journal submission or publication acceptance.
