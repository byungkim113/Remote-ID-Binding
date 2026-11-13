# Frozen validation implementation and execution

Implementation verified 2026-11-09 in the SSD worktree `validation/frozen-20261106`.

Production completed all nine conditions on 2026-11-12 at 04:50:28 UTC. The automatic reanalysis reproduced the summary exactly, and a separate completion audit verified archive integrity and the frozen source hashes. The selected manuscript draft incorporated these results on 2026-11-13; see [the revision record](paper-revision-2026-11-13.md).

## TDD evidence

| Component | Expected failing stage | Passing evidence |
|---|---:|---|
| Existing baseline | Temporary-directory setup corrected | 81 tests |
| GLS comparator/integration | 44 missing-feature failures | 59 targeted tests; independently reviewed |
| Frozen archives | 5 missing-feature failures | 5 initial tests |
| Archive interruption/concurrency fixes | 7 failures, 7 passing | 14 tests; independent re-review approved |
| Paired analysis | 6 missing-feature failures | 6 initial tests |
| Frozen runner | 11 missing-feature failures | 11 initial tests |
| Statistical/resume review fixes | 5 failures, 20 passing | 25 tests; independent re-review approved |
| Report | 2 failures, 1 passing configuration check | 3 tests |
| Automatic job | 2 missing-feature failures | Included in final suite |
| Final suite | All changes integrated | **171 passed in 10.60 s** |

Logs are stored in `results/tdd/`. The smoke experiment completed both conditions, exact reanalysis matched summary bytes, and the generated figure was visually checked. The full-resolution runtime benchmark used 14 scored flights across four environment builds with two workers and took 11.8 s inside the runner (12.14 s wall time for the process). This sample is too small for scientific inference.

## Completed production evidence

The immutable production configuration is `configs/frozen_validation.yaml`: two primary timing conditions and seven stress conditions; all three module timing error radii; 10/30/60 s windows; seven positive separation values plus independent honest flights as separation zero. The complete design is `docs/superpowers/specs/2026-11-06-frozen-validation-design.md`.

The run contains 90,900 scored flights in 81 checksummed numerical archives. Each condition has 400 calibration environments and 400 different evaluation environments, with 4,000 calibration flights, 4,000 honest test flights, and 300 attack flights at each of seven positive separations. All nine conditions have summaries and thresholds. The report, CSV, nine PDF figures and nine PNG figures are saved in `results/frozen-production/`.

The completion audit verified every archive receipt, finite score arrays, declared trial counts, condition/manifest identities, disjoint calibration/evaluation environment IDs, and unchanged source hashes. The summary SHA-256 is `e21e35233ff14fe7d591b4215c925398b0ccde357e68a533eccfa1c9dc29fd04`; the manifest is `7da8c7134b19d2c2580ddb688ce75261ade222081368cc243bcbf3ed6b80d671`, from source commit `cc0247fbbccbbd991e8de971fecea89fd020514f`. Interruptions and restarts retained the frozen protocol; machine-specific launch notes are retained locally and excluded from the repository upload.

## Scientific interpretation

The [production report](../../results/frozen-production/report.md) gives all 27 comparisons at 30 seconds and the held-out false-alarm checks. The [CSV](../../results/frozen-production/rates.csv) and summary JSON retain all three observation windows. Smaller binding radii indicate better detection of displaced transmitters.

Fusion retains a substantial advantage when timing is inaccurate, particularly under persistent errors. At module r95 = 150 m and 30 seconds, the persistent-error binding radius is 33.6 m for fusion versus 145.1 m for GLS, about 77% smaller. With independent timing errors it is 33.4 m versus 60.2 m, about 45% smaller. At module r95 = 50 m with independent errors, however, 18.1 m versus 18.0 m establishes no advantage. The stronger comparator removes part of the advantage suggested by the historical timing baseline.

At module r95 = 150 m and 30 seconds, fusion improves the radius in six of nine conditions. Three stress conditions reverse the result: log-distance path loss (68.6 m versus 57.5 m), antenna variation of 4 dB (139.6 m versus 60.6 m), and altitude of 120 m (89.8 m versus 60.2 m). Across all 27 comparisons at 30 seconds, eight meet the prespecified paired-interval and false-alarm criteria for a fusion advantage. This count is descriptive and does not establish familywise significance.

Calibration matters. Transferring independent-error thresholds into the persistent-error condition produces a fusion false-alarm rate of 11.5% at module r95 = 15 m; recalibration on a separate pool brings the held-out rate to 0.975%. One own-calibration comparison misses the practical false-alarm criterion: receiver survey error of 20 m at module r95 = 15 m, where the GLS upper interval bound is 2.025%, slightly above the 2% limit.

These results support a conditional simulation contribution, not a general claim that fusion outperforms timing. The GLS comparator uses the simulator's known covariance and targets constant displacement. Intervals are approximate and pointwise, with environment resampling and calibration uncertainty; the binomial floor does not establish exact coverage under clustering. The false-alarm criterion is an upper interval bound of 2% at a nominal 1% target.

## Manuscript revision

The two-author draft in `submission/drones_draft/` now distinguishes the frozen evaluation from the retained developmental, sequential and sensitivity studies. Its primary figure and three tables are generated directly from the saved summary by `scripts/export_manuscript_results.py`, with nonnegative separation axes and readable ticks. Older intervals have not been retroactively validated, and this experiment supplies no hardware evidence. The confirmed no-conflicts declaration and the private repository's access status are included in the revised draft.
