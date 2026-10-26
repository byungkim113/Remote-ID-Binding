# Fused v3 full-suite results (simulation)

Date: 2026-10-26. Plan: `docs/superpowers/plans/2026-10-25-v3-full-suite.md` (descriptive; no pass/fail).

Runs:
- S1 `results/v3s1/e3_8451d64e4f`;
- S2 `e2_caeaa747fe`;
- S3 `v3_robustness_40389886bc`.

Intervals are cluster bootstrap with a Clopper–Pearson floor.

## S1: attack classes and time to decision

Fraction detected within 60 s (median seconds to decision among detected). CUSUM with P(false alarm within 60 s) = 0.01.

| detector | A0_ground_relay | A1_decoy_20m | A1_decoy_40m | A2_formation_5m | A2_formation_10m | A2_formation_20m |
|---|---|---|---|---|---|---|
| fused_15 | 1.00 (1 s) | 1.00 (3 s) | 1.00 (1 s) | 0.98 (10 s) | 1.00 (4 s) | 1.00 (3 s) |
| fused_50 | 1.00 (1 s) | 1.00 (15 s) | 1.00 (5 s) | 0.48 (34 s) | 0.96 (13 s) | 0.98 (11 s) |
| fused_150 | 1.00 (3 s) | 0.81 (33 s) | 1.00 (16 s) | 0.05 (30 s) | 0.75 (31 s) | 0.84 (27 s) |
| tdoa_only_15 | 1.00 (1 s) | 1.00 (4 s) | 1.00 (2 s) | 0.95 (12 s) | 1.00 (5 s) | 1.00 (4 s) |
| tdoa_only_50 | 1.00 (1 s) | 0.43 (34 s) | 1.00 (8 s) | 0.08 (36 s) | 0.69 (28 s) | 0.91 (18 s) |
| tdoa_only_150 | 1.00 (3 s) | 0.01 (23 s) | 0.09 (38 s) | 0.01 (26 s) | 0.02 (29 s) | 0.05 (38 s) |
| hybrid | 0.60 (9 s) | 0.41 (44 s) | 0.96 (26 s) | 0.01 (36 s) | 0.41 (40 s) | 0.59 (38 s) |
| oracle | 0.72 (5 s) | 0.67 (35 s) | 0.93 (28 s) | 0.15 (44 s) | 0.48 (37 s) | 0.57 (34 s) |
| claim_check | 0.78 (2 s) | 0.00 (57 s) | 0.01 (36 s) | 0.00 | 0.00 | 0.00 |

- Ground relays: every timing-based detector catches them in 1–3 s.
- Fused v3 at r_z = 50 m catches 20 m offset decoys at 1.00 (pure timing 0.43) and 10 m formation decoys at 0.96 (pure timing 0.69).
- The 5 m formation decoy needs precise module timing: 0.98 at r_z = 15 m, 0.48 at 50 m, 0.05 at 150 m. This is the floor of the method.
- The claim check catches 0–1% of decoys and 78% of ground relays, because a ground-level module does not fit maps learned at flight altitude.

## S2: binding radius at T = 30 s, one setting changed from the base point

| point | fused_15 | tdoa_only_15 | fused_50 | tdoa_only_50 | fused_150 | tdoa_only_150 | hybrid | oracle |
|---|---|---|---|---|---|---|---|---|
| base | 9.2 | 9.5 | 18.4 | 35.2 | 33.8 | 86.8 | 59.9 | 51.3 |
| hyb_track_r95_m=3.0 | 9.0 | 9.1 | 18.0 | 35.0 | 28.5 | 85.2 | 41.3 | 51.3 |
| hyb_track_r95_m=30.0 | 18.7 | 19.0 | 33.5 | 36.4 | 63.7 | 99.7 | 124.8 | 51.3 |
| n_receivers=4 | 9.3 | 9.6 | 19.4 | 35.1 | 60.2 | 88.3 | 299.6 | 170.4 |
| n_receivers=12 | 9.2 | 9.6 | 17.6 | 35.2 | 19.3 | 79.1 | 29.4 | 31.3 |
| map_n_train=100 | 9.3 | 9.5 | 19.2 | 35.2 | 51.1 | 86.8 | 91.9 | 51.3 |
| altitude_m=120.0 | 9.4 | 9.5 | 32.9 | 35.2 | 106.4 | 86.8 | n.r. | 308.5 |
| hyb_label_source=claim | 9.4 | 9.5 | 25.9 | 35.2 | 56.2 | 86.8 | 107.7 | 51.3 |

- The base point reproduces the v3 gating run exactly (same seed and configuration).
- At r_z = 15 m, fused stays within 0.4 m of pure timing at every point.
- At r_z = 50 m, fused stays at 17.6–33.5 m against pure timing's 35.0–36.4 m.
- Four receivers or 100 training flights move fused by at most 1 m at r_z = 50 m. At r_z = 150 m, four receivers nearly double it (33.8 to 60.2 m).
- Exception: at 120 m altitude with r_z = 150 m, fused is worse than pure timing (106.4 vs 86.8 m). All links are LOS, so the map carries little position information.

## S3: calibration and detection under channel mismatch (r_z = 50 m)

| test | fused_50 P_FA 10/30/60 s | tdoa_only_50 P_FA 10/30/60 s | fused_50 P_D@20 m (base / own cal) | tdoa_only_50 P_D@20 m (base / own cal) |
|---|---|---|---|---|
| control | 0.0080 / 0.0095 / 0.0140 | 0.0135 / 0.0080 / 0.0075 | 0.98 / 0.98 | 0.50 / 0.52 |
| decorr_10m | 0.0080 / 0.0070 / 0.0075 | 0.0090 / 0.0110 / 0.0080 | 0.97 / 0.98 | 0.45 / 0.43 |
| decorr_50m | 0.0170 / 0.0260 / 0.0405 | 0.0085 / 0.0085 / 0.0050 | 0.97 / 0.88 | 0.47 / 0.47 |
| logdist_pathloss | 0.0045 / 0.0055 / 0.0065 | 0.0110 / 0.0125 / 0.0050 | 0.66 / 0.75 | 0.48 / 0.43 |
| rayleigh_like_fading | 0.0005 / 0.0000 / 0.0000 | 0.0110 / 0.0095 / 0.0095 | 0.76 / 0.97 | 0.51 / 0.52 |
| antenna_sigma_4db | 0.0240 / 0.0350 / 0.0530 | 0.0110 / 0.0095 / 0.0060 | 0.78 / 0.42 | 0.43 / 0.44 |
| rx_survey_error_20m | 0.0060 / 0.0085 / 0.0100 | 0.0105 / 0.0140 / 0.0055 | 0.98 / 0.99 | 0.50 / 0.46 |

- Pure timing holds its false-alarm rate everywhere, since it uses no channel model.
- With base-channel thresholds, fused P_FA rises under slower-decorrelating shadowing (2.6% at 30 s) and 4 dB antenna patterns (3.5%). Receiver survey error and faster decorrelation have no effect.
- Recalibrating on the test channel's honest flights restores P_FA. Fused then detects 20 m decoys at 0.75–0.99 against 0.43–0.52 for pure timing, except with 4 dB antenna patterns (0.42 vs 0.44).
- Consequence: fused thresholds need per-site calibration, and fusion offers no advantage where antenna effects dominate the map.
