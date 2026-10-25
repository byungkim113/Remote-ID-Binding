# Fused v3 full suite (descriptive)

Date: 2026-10-25. Fused v3 passed its pre-registered criterion (`docs/results/fusion-results.md`). This suite characterizes it for the paper; it has **no pass/fail** and changes no detector.

- **Intervals:** from this suite on, rate intervals are the cluster bootstrap widened to at least Clopper–Pearson (fixes the zero-count collapse). Earlier results keep their recorded intervals.
- **S1 `configs/v3_attacks.yaml`.** Attack classes and time to decision (E3, CUSUM): ground relay, offset decoys at 20 and 40 m, and formation decoys of 5, 10 and 20 m with lag and jitter.
- **S2 `configs/v3_radius.yaml`.** Binding radius vs. airframe-fix accuracy (3, 30 m), receivers (4, 12), training volume (100), altitude (120 m), and label source (claim). The base point uses the same seed as the v3 gating run, as a reproducibility check.
- **S3 `configs/v3_robustness.yaml`.** P_FA and P_D under mismatch: decorrelation 10/50 m, log-distance path loss, heavier fading, 4 dB antenna patterns, 20 m receiver survey error.

Run order: S1, S2, S3. Results go in `docs/results/v3-suite-results.md` and the paper draft.
