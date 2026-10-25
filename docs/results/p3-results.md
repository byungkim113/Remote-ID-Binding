# P3 results: RSSI binding of Remote ID to the airframe (simulation)

Date: 2026-10-24. Branch `impl/p0-p3`. All numbers come from simulation with the P0 parameters in `docs/literature/p0-parameters.md`; no field data are involved.

## Verdict: the pre-registered kill criterion fails

Criterion (spec §5): at rho_los = 0.0, rho_nlos = 0.85 and T = 30 s, the proposed cross-receiver consistency test must reach P_D ≥ 0.9 at P_FA = 0.01 at a carrier separation at least 2× smaller than localize-then-compare.

- **Base result.** Neither practical detector reached P_D = 0.9 at any tested separation up to 320 m. At 160 m the proposed test reached P_D 0.48 [0.41, 0.54] and the baseline 0.05 [0.03, 0.10] (T = 30 s). The oracle, which knows the band-M radio map, reached the target at 52 m.
- **Break-even.** The criterion holds from rho_los = 0.9 upward at T = 30 s, with a proposed radius of 207 m, and from rho_los = 0.5 upward at T = 60 s (radius 218 m; 97 m at rho_los = 0.9). In every passing case except rho_los = 0.9 at 60 s (baseline 312 m, ratio 3.2), the criterion passes only because the baseline never reaches the target. The proposed radii remain 4.0× the oracle's at 30 s (207 vs. 52 m) and 3.3–7.5× at 60 s (97–218 vs. 29 m). A decoy flying within ~100–200 m of the real airframe would go undetected even in the most favorable swept case.
- **Interpretation.** The proposed statistic depends on the two bands sharing shadowing. P0 found cross-band shadowing correlation near 0 on LOS links, which dominate drone-to-rooftop geometry, so the statistic cannot separate "different carrier" from "different band." The oracle result shows the per-site radio map holds enough information to bind at 20–50 m; the practical detectors do not have access to it.
- **Consequence for the pivots.** The spec's same-band pivot is not pursued: even at rho_los = 0.9 the proposed radius stays at 97–207 m. The learned per-site radio map is the next candidate, because it targets the gap between the proposed test and the oracle.

Run: `results/e2/e2_bd2dc8e2a8/` (`verdict.md`, `figures/`). Sanity checks: at 0 m separation all 135 sweep-point × window × detector cells had a P_D interval containing 0.01, and the oracle radius never exceeded the proposed radius in any of 45 sweep-point × window cases (180 checks, 0 violations).

## E1: calibration is valid; robustness differs by detector

The control test (calibration and test drawn from the same model, different environments) had a P_FA interval containing 0.01 for every detector and window. Mismatched test conditions moved P_FA in opposite directions for the two practical detectors:

- **Proposed test.** P_FA rose to 0.025–0.031 when shadowing decorrelated over 50 m instead of the calibrated 20 m, and to 0.020–0.025 under Rayleigh-like fading (K = 0 dB instead of 10 dB). A deployment would therefore need site-specific calibration.
- **Baseline.** P_FA rose to 0.046–0.054 under a log-distance path-loss model, because its localizer assumes the 3GPP LOS model. The proposed test stayed at 0.0015–0.0135 under the same mismatch.

The first E1 run flagged a control P_FA of 0.003 for the proposed test. Debugging traced this to the acceptance check, not the calibration (plan deviations log, item 2), and intervals in this document are environment-cluster bootstrap intervals that re-estimate the threshold.

### E1 false-alarm rates, target 0.01 (run `e1_calibration_8199104249`)

| test | detector | 10 s | 30 s | 60 s |
|---|---|---|---|---|
| control | proposed | 0.0125 [0.0080, 0.0163] | 0.0120 [0.0070, 0.0180] | 0.0107 [0.0067, 0.0160] |
| control | baseline | 0.0127 [0.0083, 0.0170] | 0.0070 [0.0043, 0.0105] | 0.0090 [0.0037, 0.0182] |
| control | oracle | 0.0095 [0.0065, 0.0143] | 0.0083 [0.0057, 0.0118] | 0.0088 [0.0060, 0.0128] |
| decorr_10m | proposed | 0.0047 [0.0022, 0.0080] | 0.0040 [0.0015, 0.0067] | 0.0037 [0.0022, 0.0065] |
| decorr_10m | baseline | 0.0060 [0.0037, 0.0083] | 0.0037 [0.0018, 0.0065] | 0.0055 [0.0022, 0.0097] |
| decorr_10m | oracle | 0.0105 [0.0075, 0.0155] | 0.0127 [0.0085, 0.0193] | 0.0140 [0.0088, 0.0213] |
| decorr_50m | proposed | 0.0250 [0.0180, 0.0340] | 0.0310 [0.0198, 0.0413] | 0.0245 [0.0180, 0.0325] |
| decorr_50m | baseline | 0.0165 [0.0112, 0.0225] | 0.0138 [0.0092, 0.0198] | 0.0135 [0.0077, 0.0233] |
| decorr_50m | oracle | 0.0045 [0.0025, 0.0065] | 0.0045 [0.0022, 0.0075] | 0.0045 [0.0025, 0.0067] |
| logdist_pathloss | proposed | 0.0135 [0.0095, 0.0177] | 0.0035 [0.0015, 0.0053] | 0.0015 [0.0005, 0.0033] |
| logdist_pathloss | baseline | 0.0460 [0.0342, 0.0548] | 0.0462 [0.0322, 0.0575] | 0.0537 [0.0325, 0.0820] |
| logdist_pathloss | oracle | 0.0015 [0.0005, 0.0030] | 0.0015 [0.0003, 0.0027] | 0.0010 [0.0000, 0.0025] |
| rayleigh_like_fading | proposed | 0.0195 [0.0127, 0.0288] | 0.0215 [0.0140, 0.0343] | 0.0245 [0.0130, 0.0350] |
| rayleigh_like_fading | baseline | 0.0130 [0.0080, 0.0180] | 0.0107 [0.0067, 0.0163] | 0.0175 [0.0100, 0.0295] |
| rayleigh_like_fading | oracle | 0.0345 [0.0250, 0.0443] | 0.0565 [0.0437, 0.0838] | 0.0880 [0.0675, 0.1145] |

## E2: binding radius across the sweep

"not reached" means P_D < 0.9 at every separation up to 320 m.

- **Receivers.** Going from 4 to 12 receivers raised the proposed P_D at 160 m (T = 30 s) from 0.32 to 0.55 without reaching the target. With 12 receivers and T = 60 s the baseline reached the target at 297 m and the proposed test did not: at long windows and many receivers, localize-then-compare overtakes the proposed statistic.
- **Altitude.** At 120 m even the oracle needed 139 m (60 s). Above 100 m all links are LOS under TR 36.777 and σ_SF falls to 2.1 dB, which leaves less spatial structure to bind on. Any radio-map method will be weakest for high flights.
- **rho_nlos, decorrelation distance, speed.** None of these brought either practical detector to the target.

### E2 radii (run `e2_bd2dc8e2a8`)

| sweep point | proposed 30 s | baseline 30 s | oracle 30 s | proposed 60 s | baseline 60 s | oracle 60 s |
|---|---|---|---|---|---|---|
| base | not reached | not reached | 52 | not reached | not reached | 29 |
| n_receivers = 4 | not reached | not reached | 151 | not reached | not reached | 45 |
| n_receivers = 6 | not reached | not reached | 63 | not reached | not reached | 35 |
| n_receivers = 12 | not reached | not reached | 35 | not reached | 297 | 20 |
| shadow_decorr_m = 10.0 | not reached | not reached | 43 | not reached | not reached | 19 |
| shadow_decorr_m = 50.0 | not reached | not reached | 71 | not reached | not reached | 47 |
| rho_los = 0.3 | not reached | not reached | 52 | not reached | not reached | 29 |
| rho_los = 0.5 | not reached | not reached | 52 | 218 | not reached | 29 |
| rho_los = 0.7 | not reached | not reached | 52 | 139 | not reached | 29 |
| rho_los = 0.9 | 207 | not reached | 52 | 97 | 312 | 29 |
| rho_nlos = 0.5 | not reached | not reached | 52 | not reached | not reached | 29 |
| altitude_m = 30.0 | not reached | not reached | 43 | not reached | not reached | 21 |
| altitude_m = 120.0 | not reached | not reached | 320 | not reached | not reached | 139 |
| speed_mps = 5.0 | not reached | not reached | 39 | not reached | not reached | 24 |
| speed_mps = 15.0 | not reached | not reached | 68 | not reached | not reached | 37 |


### E2 base: P_D by separation (cluster-bootstrap 95% interval)

| window | detector | 0 m | 5 m | 10 m | 20 m | 40 m | 80 m | 160 m | 320 m |
|---|---|---|---|---|---|---|---|---|---|
| 10 s | proposed | 0.02 [0.01, 0.04] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.03 [0.01, 0.05] | 0.02 [0.00, 0.03] | 0.06 [0.02, 0.08] | 0.30 [0.25, 0.36] | 0.53 [0.47, 0.58] |
| 10 s | baseline | 0.02 [0.00, 0.03] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.03 [0.01, 0.05] | 0.20 [0.11, 0.27] |
| 10 s | oracle | 0.02 [0.00, 0.04] | 0.02 [0.00, 0.03] | 0.14 [0.09, 0.18] | 0.27 [0.20, 0.33] | 0.45 [0.38, 0.52] | 0.66 [0.60, 0.72] | 0.89 [0.84, 0.92] | 0.90 [0.87, 0.94] |
| 30 s | proposed | 0.02 [0.00, 0.04] | 0.01 [0.00, 0.03] | 0.00 [0.00, 0.01] | 0.02 [0.01, 0.04] | 0.01 [0.00, 0.02] | 0.10 [0.06, 0.13] | 0.48 [0.41, 0.54] | 0.67 [0.61, 0.73] |
| 30 s | baseline | 0.01 [0.00, 0.03] | 0.02 [0.01, 0.04] | 0.01 [0.00, 0.02] | 0.02 [0.01, 0.04] | 0.00 [0.00, 0.02] | 0.02 [0.01, 0.04] | 0.05 [0.03, 0.10] | 0.46 [0.38, 0.56] |
| 30 s | oracle | 0.01 [0.00, 0.03] | 0.03 [0.01, 0.05] | 0.21 [0.16, 0.28] | 0.59 [0.52, 0.67] | 0.86 [0.81, 0.92] | 0.97 [0.95, 0.99] | 0.99 [0.98, 1.00] | 0.99 [0.98, 1.00] |
| 60 s | proposed | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.03] | 0.00 [0.00, 0.02] | 0.02 [0.01, 0.04] | 0.02 [0.01, 0.04] | 0.10 [0.06, 0.14] | 0.60 [0.54, 0.69] | 0.82 [0.77, 0.87] |
| 60 s | baseline | 0.02 [0.00, 0.04] | 0.01 [0.00, 0.02] | 0.02 [0.00, 0.03] | 0.03 [0.01, 0.05] | 0.02 [0.00, 0.03] | 0.03 [0.01, 0.05] | 0.12 [0.08, 0.19] | 0.75 [0.68, 0.84] |
| 60 s | oracle | 0.01 [0.00, 0.02] | 0.04 [0.02, 0.08] | 0.32 [0.25, 0.38] | 0.80 [0.74, 0.86] | 0.98 [0.96, 0.99] | 1.00 [0.99, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |


## Not run

E3 (time to decision) and E4 (robustness with attacks) were skipped by decision on 2026-10-24 after the verdict. They characterize a detector that the verdict rules out. Their configs remain in `configs/` for reuse with the next detector.

## Limits of these results

- The rho_los evidence comes from indoor FR3 and tunnel measurements, not from air-to-ground dual-band data. A measured A2G value could move the verdict. The sweep stopped at rho_los = 0.9, where the proposed radius was still 97 m (60 s); values above 0.9 were not tested.
- The channel is statistical (3GPP path loss, exponential-correlation shadowing), not ray-traced. Building geometry in a real city creates structured shadowing that this model does not represent.
- The attacker model here is a constant-offset follower; adaptive attackers were not tested because the passive attacker already defeats the detector.
