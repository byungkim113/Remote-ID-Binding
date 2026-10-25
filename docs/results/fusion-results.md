# Hybrid and fused binding results (simulation)

Date: 2026-10-25. Branch `impl/p0-p3`. Specs:
- hybrid: `docs/superpowers/specs/2026-10-25-hybrid-binding-design.md`;
- fused v1: `...-fused-binding-design.md`;
- fused v2: `...-fused-v2-whitened-design.md`;
- fused v3: `...-fused-v3-soft-anchor-design.md`.

Each version's criterion was committed before its code. Run status: `docs/results/run-ledger.md`. All numbers are from simulation with the P0 channel parameters, 8 receivers, 60 m altitude, 400 environments, P_FA = 0.01.

## Verdict: fused v3 passes its pre-registered criterion at both gating points

Fused v3 is the final simulation iteration (agreed before it was specified). At T = 30 s it met every condition of fused spec §4 at both F1 (independent timing errors) and F2 (AR(1) timing errors, τ = 5 s):
- fused_50 ≤ 100 m and ≤ 1.5× the map oracle;
- fused_r ≤ 1.10 × min(hybrid, tdoa_only_r) for r ∈ {15, 50, 150} m;
- fused_50 < min(hybrid, tdoa_only_50).

Verdict file: `results/fv3/e2_4ca20a5fea/verdict_fused.md`.

## The sequence, with the reason for each change

The table gives binding radius at T = 30 s in metres. "tdoa_only_r" is pure timing with module fixes of 95% error r; "fused_r" uses the same fixes.

| run | point | oracle | hybrid | tdoa_only_15 | fused_15 | tdoa_only_50 | fused_50 | tdoa_only_150 | fused_150 |
|---|---|---|---|---|---|---|---|---|---|
| Hybrid (hard corridor) | F1 independent | 47.8 | 57.7 | 9.7 | — | 35.4 | — | 88.3 | — |
| Fused v1 (pairwise map NLL, hard corridor) | F1 independent | 48.1 | 59.1 | 9.8 | 17.4 | 35.5 | 33.4 | 86.8 | 38.5 |
| Fused v2 (whitened map NLL, hard corridor) | F1 independent | 44.2 | 51.0 | 9.7 | 14.1 | 35.0 | 18.6 | 79.5 | 37.1 |
| Fused v2 (whitened map NLL, hard corridor) | F2 correlated (τ 5 s) | 44.2 | 51.4 | 18.2 | 18.1 | 62.6 | 34.3 | 150.5 | 37.6 |
| Fused v3 (whitened map NLL, soft anchor) | F1 independent | 51.3 | 59.9 | 9.5 | 9.2 | 35.2 | 18.4 | 86.8 | 33.8 |
| Fused v3 (whitened map NLL, soft anchor) | F2 correlated (τ 5 s) | 51.3 | 64.9 | 18.8 | 17.7 | 60.4 | 28.8 | 150.2 | 37.1 |

1. **Hybrid.** Map test anchored on downlink TDOA airframe fixes. It met ≤ 100 m and ≤ 1.5× oracle but lost to pure timing at r = 50 (57.7 m vs 35.4 m). The spec's independent-error model was later found to flatter timing, so a correlated-error point was added as an amendment before any full run.
2. **Fused v1.** Adds the module's own timing fixes to the hybrid cost. It failed never-worse at r = 15 (17.4 m vs 9.8 m). Diagnosis: the 28 receiver-pair terms carry only 7 independent residuals, so the map NLL was weighted K/2 = 4× too heavily.
3. **Fused v2.** Map NLL scaled by 2/K_b (exact for equal variances).
   - At F1 it failed never-worse at r = 15 (14.1 m vs 9.7 m). The whole gap sat at the 10 m separation (P_D 0.80 vs 0.94).
   - At F2 it passed every check.
   - Diagnosis: the hard corridor (radius 15 m) let a decoy inside it be explained at zero cost under H0.
4. **Fused v3.** Hard corridor replaced by the Gaussian airframe-fix likelihood. It passed every check at F1 and F2. At 10 m separation (r = 15, T = 30 s) P_D rose to 1.00, against 0.96 for pure timing.

## What fusion buys

At T = 30 s, fused v3 against pure timing:

| | independent errors | correlated errors |
|---|---|---|
| r = 15 | 9.2 m vs 9.5 m | 17.7 m vs 18.8 m |
| r = 50 | 18.4 m vs 35.2 m | 28.8 m vs 60.4 m |
| r = 150 | 33.8 m vs 86.8 m | 37.1 m vs 150.2 m |

- When Bluetooth timing is precise, fusion matches pure timing.
- When timing is coarser, fusion is 2–4× better. The learned map does not share the timing errors.
- When timing errors persist over seconds, pure timing roughly doubles its radius while fusion changes little at r = 150.

## Detection rate at the v3 base point (T = 30 s, cluster-bootstrap 95% intervals)

| detector | 0 m | 5 m | 10 m | 20 m | 40 m | 80 m | 160 m | 320 m |
|---|---|---|---|---|---|---|---|---|
| tdoa_only_15 | 0.00 [0.00, 0.02] | 0.10 [0.06, 0.16] | 0.96 [0.94, 0.98] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |
| fused_15 | 0.01 [0.00, 0.02] | 0.22 [0.16, 0.29] | 1.00 [0.98, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |
| tdoa_only_50 | 0.00 [0.00, 0.01] | 0.02 [0.01, 0.05] | 0.03 [0.01, 0.06] | 0.46 [0.38, 0.54] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |
| fused_50 | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.04] | 0.28 [0.21, 0.36] | 0.98 [0.97, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |
| hybrid | 0.00 [0.00, 0.01] | 0.01 [0.00, 0.03] | 0.03 [0.01, 0.06] | 0.23 [0.11, 0.36] | 0.82 [0.70, 0.90] | 0.96 [0.93, 0.98] | 0.97 [0.95, 0.99] | 0.99 [0.98, 1.00] |
| oracle | 0.01 [0.00, 0.03] | 0.05 [0.02, 0.08] | 0.20 [0.15, 0.25] | 0.56 [0.50, 0.64] | 0.85 [0.80, 0.90] | 0.98 [0.97, 1.00] | 1.00 [1.00, 1.00] | 0.99 [0.98, 1.00] |

## Calibration

| calibration run | fused/hybrid cells inside 95% interval | P_FA range of those cells |
|---|---|---|
| Hybrid H5 | 3/3 (hybrid) | 0.0110–0.0132 |
| Fused v1 F6 | 9/9 (fused_15, fused_50, fused_150) | 0.0055–0.0125 |
| Fused v2 | 9/9 (fused_15, fused_50, fused_150) | 0.0060–0.0140 |
| Fused v3 | 9/9 (fused_15, fused_50, fused_150) | 0.0053–0.0135 |

## Caveats stated with the results

- **The map oracle is not an absolute bound.** It knows the true radio map and the true airframe track but uses no timing, so it bounds map-only detectors. Fused detectors add timing and can beat it: v3 at r = 150, T = 60 s reaches 19.4 m against the oracle's 29.5 m.
- **Zero-count intervals.** At the v3 base point fused_50 raised no alarms in 300 zero-separation trials, so the percentile bootstrap collapses to [0, 0] (5 of 78 zero-separation cells). Both gating points share environments and flights, so these cells are not independent. The fresh-environment calibration of fused_50 passed (all cells inside their intervals). A zero-count floor (e.g. Clopper–Pearson) is still needed before quoting intervals in a paper.
- **Iteration.** Three fused versions were run. Each change addressed a diagnosed cause, was pre-registered with the identical bar, and v3 was fixed as final before it ran. A reader should still treat v3 as the outcome of a three-step design process, not a single pre-registered test.
- **Timing is a parameter, not a receiver model.** The airframe fix error is fixed at 10 m (95%) in both gating points. Real TDOA accuracy on DJI-class downlinks and on ~1 MHz Bluetooth Remote ID is unmeasured here.
- **Scope.** Simulation only; single altitude band (50–70 m); downlink attribution assumed; decoys fly a constant offset. Ground-relay and formation decoys, detection-time (E3) and robustness (E4) for v3 are not yet run.
