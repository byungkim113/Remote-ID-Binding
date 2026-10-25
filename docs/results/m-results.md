# Radio-map pivot results (M1–M5), simulation

Date: 2026-10-25. Branch `impl/p0-p3`. Runs: `results/m/e2_9b5a08a91d/` (M1–M4), `results/m5/m5_calibration_505674ba26/` (M5). Parameters as in `docs/literature/p0-parameters.md` (rho_los = 0, rho_nlos = 0.85, 8 receivers, 60 m altitude, 400 environments). All numbers are from simulation.

## Verdict: the pre-registered criterion fails at the base point; it passes when training positions are accurate to 10 m

Spec §5 criterion at N_train = 300, claim r95 = 30 m, π = 0, T = 30 s, P_FA = 0.01:

| condition | value | pass |
|---|---|---|
| joint radius ≤ 100 m | 296 m | no |
| joint ≤ 2× oracle (48 m) | 296 m | no |
| joint < learned-map localize-then-compare | 296 m vs. not reached | yes |

**Pre-registered outcome: FAIL.**

The spec now calls for retiring RSSI binding and writing a timing-based spec. The sweep below changes what that next spec should contain.

- **Training-position error dominates.** With claimed positions accurate to 10 m (95% radius), the joint test reaches the target at 88 m in 30 s, which meets all three conditions (≤ 100 m; ≤ 2× the oracle's 48 m; learned-map localize-then-compare not reached). With exact positions it reaches 72 m (oracle 45 m). The base point used 30 m, the FAA maximum allowed error, and the radius grows to 296 m. This is a post-hoc observation from a pre-registered sweep axis, not a change to the verdict.
- **Listening time matters.** At T = 60 s the base point reaches 84 m (oracle 30 m).
- **Training volume matters less than position accuracy.** At 30 s, 1000 flights give 156 m; 10–100 flights do not reach the target. At 60 s the radius falls from 222 m (10 flights) to 78 m (1000 flights).
- **Naive poisoning costs margin.** With 5–20% of training flights reporting tracks shifted by 200 m, the 60 s radius grows from 84 m to 101–113 m, and the 30 s target is lost (one point reaches 279 m). Strategic poisoning was not tested.
- **The joint formulation is the contribution.** Learned-map localize-then-compare never reaches the target at 30 s and needs about 300 m at 60 s. The joint test reaches 84 m at 60 s on the same maps.
- **The gap the work targets is confirmed.** The claim check (GPS-Probe-style verification of the module's own position against the learned map) stays at P_D ≤ 0.02 at every separation and window. A module that reports its true position from the wrong airframe passes it.

## Detection rate at the base point (cluster-bootstrap 95% intervals)

| window | detector | 0 m | 5 m | 10 m | 20 m | 40 m | 80 m | 160 m | 320 m |
|---|---|---|---|---|---|---|---|---|---|
| 10 s | joint | 0.01 [0.00, 0.02] | 0.03 [0.01, 0.05] | 0.02 [0.00, 0.03] | 0.02 [0.00, 0.04] | 0.06 [0.03, 0.10] | 0.25 [0.19, 0.31] | 0.64 [0.59, 0.71] | 0.67 [0.62, 0.72] |
| 10 s | map_localize | 0.01 [0.00, 0.02] | 0.02 [0.01, 0.04] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.03] | 0.06 [0.03, 0.10] | 0.45 [0.39, 0.52] |
| 10 s | oracle | 0.02 [0.00, 0.03] | 0.04 [0.02, 0.07] | 0.10 [0.06, 0.14] | 0.24 [0.17, 0.31] | 0.50 [0.42, 0.57] | 0.65 [0.57, 0.73] | 0.86 [0.80, 0.90] | 0.88 [0.83, 0.91] |
| 10 s | proposed | 0.01 [0.00, 0.02] | 0.02 [0.00, 0.03] | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.02] | 0.03 [0.01, 0.06] | 0.04 [0.02, 0.08] | 0.29 [0.24, 0.35] | 0.46 [0.40, 0.52] |
| 10 s | baseline | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.03] | 0.02 [0.01, 0.04] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.02 [0.00, 0.04] | 0.04 [0.01, 0.06] | 0.18 [0.10, 0.23] |
| 10 s | claim_check | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.02] | 0.00 [0.00, 0.01] | 0.02 [0.01, 0.04] | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.03] |
| 30 s | joint | 0.01 [0.00, 0.02] | 0.02 [0.00, 0.03] | 0.02 [0.01, 0.04] | 0.03 [0.01, 0.05] | 0.17 [0.11, 0.24] | 0.62 [0.54, 0.70] | 0.87 [0.82, 0.91] | 0.90 [0.87, 0.94] |
| 30 s | map_localize | 0.01 [0.00, 0.02] | 0.02 [0.01, 0.04] | 0.02 [0.00, 0.04] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.02 [0.00, 0.04] | 0.21 [0.13, 0.28] | 0.73 [0.67, 0.80] |
| 30 s | oracle | 0.01 [0.00, 0.02] | 0.04 [0.01, 0.06] | 0.20 [0.15, 0.25] | 0.54 [0.46, 0.60] | 0.87 [0.82, 0.92] | 0.98 [0.96, 0.99] | 0.99 [0.98, 1.00] | 1.00 [0.99, 1.00] |
| 30 s | proposed | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.00 [0.00, 0.03] | 0.04 [0.01, 0.06] | 0.07 [0.04, 0.11] | 0.44 [0.36, 0.52] | 0.67 [0.60, 0.73] |
| 30 s | baseline | 0.01 [0.00, 0.03] | 0.02 [0.00, 0.03] | 0.01 [0.00, 0.03] | 0.02 [0.00, 0.03] | 0.01 [0.00, 0.03] | 0.02 [0.00, 0.03] | 0.06 [0.03, 0.11] | 0.45 [0.36, 0.55] |
| 30 s | claim_check | 0.02 [0.00, 0.03] | 0.02 [0.01, 0.04] | 0.02 [0.01, 0.04] | 0.02 [0.01, 0.03] | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.03] | 0.00 [0.00, 0.01] | 0.02 [0.01, 0.04] |
| 60 s | joint | 0.01 [0.00, 0.02] | 0.02 [0.01, 0.04] | 0.02 [0.01, 0.04] | 0.05 [0.02, 0.07] | 0.37 [0.25, 0.44] | 0.89 [0.82, 0.93] | 0.98 [0.96, 1.00] | 0.98 [0.96, 0.99] |
| 60 s | map_localize | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.03] | 0.02 [0.00, 0.04] | 0.01 [0.00, 0.02] | 0.00 [0.00, 0.01] | 0.03 [0.01, 0.05] | 0.36 [0.25, 0.49] | 0.92 [0.88, 0.95] |
| 60 s | oracle | 0.02 [0.01, 0.03] | 0.05 [0.03, 0.09] | 0.30 [0.24, 0.37] | 0.77 [0.70, 0.83] | 0.99 [0.98, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |
| 60 s | proposed | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.03 [0.01, 0.05] | 0.09 [0.05, 0.12] | 0.60 [0.52, 0.67] | 0.83 [0.78, 0.88] |
| 60 s | baseline | 0.01 [0.00, 0.02] | 0.02 [0.00, 0.03] | 0.02 [0.00, 0.03] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.01] | 0.01 [0.00, 0.02] | 0.08 [0.04, 0.12] | 0.62 [0.51, 0.75] |
| 60 s | claim_check | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.03] | 0.02 [0.00, 0.03] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.01 [0.00, 0.02] | 0.02 [0.01, 0.04] |

## Binding radius across the sweep (m)

| sweep point | joint 30 s | map_localize 30 s | oracle 30 s | joint 60 s | map_localize 60 s | oracle 60 s |
|---|---|---|---|---|---|---|
| base (N_train 300, r95 30 m, π 0) | 296 | not reached | 48 | 84 | 313 | 30 |
| map_n_train = 10 | not reached | not reached | 48 | 222 | 317 | 30 |
| map_n_train = 30 | not reached | not reached | 48 | 159 | 304 | 30 |
| map_n_train = 100 | not reached | not reached | 48 | 140 | 311 | 30 |
| map_n_train = 1000 | 156 | not reached | 48 | 78 | 316 | 30 |
| map_claim_r95_m = 0.0 | 72 | not reached | 45 | 36 | 300 | 29 |
| map_claim_r95_m = 10.0 | 88 | not reached | 48 | 45 | 310 | 30 |
| map_poison_frac = 0.05 | not reached | not reached | 48 | 101 | 311 | 30 |
| map_poison_frac = 0.1 | 279 | not reached | 48 | 108 | 318 | 30 |
| map_poison_frac = 0.2 | not reached | not reached | 48 | 113 | not reached | 30 |

Figures: `results/m/e2_9b5a08a91d/figures/` (`pd_vs_separation_base.png`, `radius_vs_map_n_train.png`, `radius_vs_map_claim_r95_m.png`, `radius_vs_map_poison_frac.png`).

## M5: calibration with learned maps

The control test passes for all joint, map_localize and claim_check cells. Two of 18 control cells fall outside their 95% interval:
- P3 proposed at 30 s: 0.0057 [0.0040, 0.0092];
- oracle at 60 s: 0.0145 [0.0105, 0.0192].

With 18 cells at 95% coverage, about one miss is expected by chance, and the P3 E1 control passed every cell for these detectors. Under mismatch, the joint test stays at or below 0.016:
- 10 m decorrelation raises it to 0.010–0.016;
- 50 m decorrelation, log-distance path loss and heavier fading lower it to 0.0003–0.008.

Maps are learned in each test world, so they partly absorb the mismatch.

| test | detector | 10 s | 30 s | 60 s |
|---|---|---|---|---|
| control | joint | 0.0095 [0.0047, 0.0133] | 0.0090 [0.0040, 0.0163] | 0.0103 [0.0062, 0.0140] |
| control | map_localize | 0.0085 [0.0053, 0.0168] | 0.0095 [0.0050, 0.0138] | 0.0125 [0.0070, 0.0180] |
| control | oracle | 0.0120 [0.0065, 0.0168] | 0.0105 [0.0052, 0.0147] | 0.0145 [0.0105, 0.0192] |
| control | proposed | 0.0080 [0.0053, 0.0148] | 0.0057 [0.0040, 0.0092] | 0.0077 [0.0045, 0.0123] |
| control | baseline | 0.0130 [0.0073, 0.0187] | 0.0123 [0.0065, 0.0180] | 0.0110 [0.0053, 0.0238] |
| control | claim_check | 0.0115 [0.0065, 0.0158] | 0.0125 [0.0073, 0.0178] | 0.0118 [0.0077, 0.0175] |
| decorr_10m | joint | 0.0100 [0.0060, 0.0135] | 0.0127 [0.0073, 0.0180] | 0.0160 [0.0097, 0.0215] |
| decorr_10m | map_localize | 0.0132 [0.0085, 0.0205] | 0.0165 [0.0110, 0.0215] | 0.0210 [0.0158, 0.0297] |
| decorr_10m | oracle | 0.0123 [0.0075, 0.0187] | 0.0185 [0.0120, 0.0243] | 0.0257 [0.0187, 0.0335] |
| decorr_10m | proposed | 0.0053 [0.0022, 0.0080] | 0.0037 [0.0020, 0.0065] | 0.0050 [0.0027, 0.0080] |
| decorr_10m | baseline | 0.0075 [0.0047, 0.0125] | 0.0127 [0.0057, 0.0203] | 0.0105 [0.0065, 0.0198] |
| decorr_10m | claim_check | 0.0100 [0.0067, 0.0135] | 0.0103 [0.0060, 0.0147] | 0.0097 [0.0055, 0.0173] |
| decorr_50m | joint | 0.0083 [0.0050, 0.0115] | 0.0060 [0.0022, 0.0118] | 0.0080 [0.0043, 0.0127] |
| decorr_50m | map_localize | 0.0085 [0.0047, 0.0127] | 0.0070 [0.0042, 0.0100] | 0.0077 [0.0045, 0.0118] |
| decorr_50m | oracle | 0.0037 [0.0020, 0.0063] | 0.0032 [0.0015, 0.0055] | 0.0043 [0.0020, 0.0067] |
| decorr_50m | proposed | 0.0203 [0.0145, 0.0290] | 0.0187 [0.0135, 0.0265] | 0.0222 [0.0155, 0.0295] |
| decorr_50m | baseline | 0.0180 [0.0127, 0.0267] | 0.0215 [0.0120, 0.0318] | 0.0187 [0.0132, 0.0310] |
| decorr_50m | claim_check | 0.0100 [0.0060, 0.0147] | 0.0135 [0.0085, 0.0178] | 0.0097 [0.0060, 0.0158] |
| logdist_pathloss | joint | 0.0003 [0.0000, 0.0010] | 0.0005 [0.0000, 0.0018] | 0.0005 [0.0000, 0.0013] |
| logdist_pathloss | map_localize | 0.0140 [0.0087, 0.0232] | 0.0100 [0.0057, 0.0143] | 0.0132 [0.0080, 0.0208] |
| logdist_pathloss | oracle | 0.0013 [0.0003, 0.0030] | 0.0013 [0.0003, 0.0027] | 0.0013 [0.0003, 0.0025] |
| logdist_pathloss | proposed | 0.0092 [0.0062, 0.0133] | 0.0022 [0.0010, 0.0040] | 0.0015 [0.0003, 0.0030] |
| logdist_pathloss | baseline | 0.0462 [0.0337, 0.0638] | 0.0610 [0.0357, 0.0833] | 0.0625 [0.0452, 0.0988] |
| logdist_pathloss | claim_check | 0.0198 [0.0143, 0.0250] | 0.0090 [0.0057, 0.0120] | 0.0045 [0.0025, 0.0073] |
| rayleigh_like_fading | joint | 0.0043 [0.0015, 0.0067] | 0.0045 [0.0018, 0.0077] | 0.0037 [0.0015, 0.0060] |
| rayleigh_like_fading | map_localize | 0.0143 [0.0082, 0.0235] | 0.0125 [0.0085, 0.0198] | 0.0243 [0.0162, 0.0333] |
| rayleigh_like_fading | oracle | 0.0338 [0.0242, 0.0453] | 0.0600 [0.0422, 0.0730] | 0.1265 [0.0955, 0.1525] |
| rayleigh_like_fading | proposed | 0.0135 [0.0080, 0.0208] | 0.0138 [0.0095, 0.0210] | 0.0213 [0.0150, 0.0290] |
| rayleigh_like_fading | baseline | 0.0125 [0.0075, 0.0183] | 0.0163 [0.0097, 0.0240] | 0.0175 [0.0120, 0.0375] |
| rayleigh_like_fading | claim_check | 0.0075 [0.0045, 0.0123] | 0.0132 [0.0070, 0.0225] | 0.0248 [0.0120, 0.0452] |

## Checks and their limits

- **Zero-count intervals.** Of 210 zero-separation cells, 7 have P_D = 0 (no alarms in 300 attack trials), where the percentile bootstrap collapses to [0, 0] and nominally excludes 0.01. At a 1% rate, zero alarms in 300 trials occurs with probability ≈ 0.05, so ≈ 10 such cells are expected. The interval method needs a zero-count floor (e.g. Clopper–Pearson) before these intervals are quoted in a paper.
- **Oracle bound.** The oracle radius never exceeded the joint radius (0 of 30 sweep-point × window checks).
- **Simulation only.** The channel is statistical (3GPP path loss, exponential-correlation shadowing), the altitude band is 50–70 m, and poisoning is naive.
- **Downlink separation.** Receivers are assumed to attribute each downlink to its airframe.

## What this implies for the next spec

Two errors limit the joint test relative to the oracle:
- **map labels:** the claimed training positions;
- **airframe track:** inferred from RSSI at test time.

Wideband timing on the airframe downlink addresses both. It labels training packets with measured positions instead of Remote ID claims, and supplies the airframe track at test time. A hybrid spec (timing on the downlink, learned RSSI maps for the narrowband Remote ID module) follows from these results more directly than pure timing binding. Bluetooth Remote ID is about 1 MHz wide and times poorly.
