# Frozen validation implementation and execution

Implementation verified 2026-11-09 in the SSD worktree `validation/frozen-20261106`.

The production scientific comparison is pending until `results/frozen-production/status.json` records completion. No production performance claims are made here.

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

## Planned production evidence

The immutable production configuration is `configs/frozen_validation.yaml`: two primary timing conditions and seven stress conditions; all three module timing error radii; 10/30/60 s windows; seven positive separation values plus independent honest flights as separation zero. The complete design is `docs/superpowers/specs/2026-11-06-frozen-validation-design.md`.

The automatic job saves all scores and thresholds before reporting, reanalyzes them without simulation, compares exact summary hashes, exports CSV and PDF/PNG figures, then marks completion. Failures remain visible in `status.json`. A software test pass does not imply that fusion beats GLS or that the manuscript is ready for submission.
