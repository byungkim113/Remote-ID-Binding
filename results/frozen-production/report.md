# Frozen carrier-binding evaluation

Completed conditions: 9/9.

Manifest SHA-256: `7da8c7134b19d2c2580ddb688ce75261ade222081368cc243bcbf3ed6b80d671`. Source commit: `cc0247fbbccbbd991e8de971fecea89fd020514f`.

The comparator uses the simulator's known AR(1) timing covariance and tests constant displacement. Calibration and evaluation use different environments. All methods see the same observations within each trial.

Intervals are approximate, pointwise 95% environment-cluster bootstrap intervals with threshold recalibration. Rate intervals include a binomial floor; this does not establish exact coverage under clustering. Radius intervals use bootstrap first crossings. The false-alarm check requires the upper interval bound to be at most 0.02 for both methods. It does not prove an exact 0.01 false-alarm rate or simultaneous control across conditions.

Negative radius differences favor fusion; positive differences favor GLS timing. An unidentified difference or unbounded radius is retained as such.

| Condition | Window (s) | Module r95 (m) | Fused radius (m) | GLS radius (m) | Fused minus GLS (m), 95% CI | False-alarm check | Result |
|---|---:|---:|---:|---:|---|---|---|
| independent | 30 | 15 | 9.2 | 7.0 | 2.1; [1.5, 2.9] | passes | fusion advantage not established |
| independent | 30 | 50 | 18.1 | 18.0 | 0.1; [-0.3, 0.6] | passes | fusion advantage not established |
| independent | 30 | 150 | 33.4 | 60.2 | -26.8; [-30.9, -20.9] | passes | fusion advantage supported |
| persistent | 30 | 15 | 17.6 | 18.0 | -0.4; [-0.8, -0.1] | passes | fusion advantage supported |
| persistent | 30 | 50 | 27.8 | 51.4 | -23.6; [-31.6, -15.3] | passes | fusion advantage supported |
| persistent | 30 | 150 | 33.6 | 145.1 | -111.4; [-115.1, -106.9] | passes | fusion advantage supported |
| decorr_10m | 30 | 15 | 9.1 | 7.3 | 1.8; [1.3, 3.1] | passes | fusion advantage not established |
| decorr_10m | 30 | 50 | 18.0 | 17.9 | 0.0; [-0.4, 0.5] | passes | fusion advantage not established |
| decorr_10m | 30 | 150 | 37.0 | 61.7 | -24.7; [-28.8, -17.0] | passes | fusion advantage supported |
| decorr_50m | 30 | 15 | 9.3 | 6.8 | 2.5; [1.8, 3.2] | passes | fusion advantage not established |
| decorr_50m | 30 | 50 | 19.6 | 17.7 | 1.9; [1.3, 5.4] | passes | fusion advantage not established |
| decorr_50m | 30 | 150 | 37.2 | 63.0 | -25.7; [-29.3, -20.3] | passes | fusion advantage supported |
| logdist_pathloss | 30 | 15 | 9.4 | 7.9 | 1.6; [1.2, 2.2] | passes | fusion advantage not established |
| logdist_pathloss | 30 | 50 | 26.2 | 17.9 | 8.3; [3.5, 11.8] | passes | fusion advantage not established |
| logdist_pathloss | 30 | 150 | 68.6 | 57.5 | 11.1; [5.1, 18.4] | passes | fusion advantage not established |
| rayleigh_like_fading | 30 | 15 | 9.3 | 7.4 | 1.9; [1.4, 2.7] | passes | fusion advantage not established |
| rayleigh_like_fading | 30 | 50 | 18.6 | 17.9 | 0.7; [0.3, 1.1] | passes | fusion advantage not established |
| rayleigh_like_fading | 30 | 150 | 39.6 | 59.9 | -20.3; [-25.0, -8.7] | passes | fusion advantage supported |
| antenna_sigma_4db | 30 | 15 | 9.4 | 7.1 | 2.3; [1.5, 3.3] | passes | fusion advantage not established |
| antenna_sigma_4db | 30 | 50 | 35.9 | 18.0 | 17.9; [17.2, 18.6] | passes | fusion advantage not established |
| antenna_sigma_4db | 30 | 150 | 139.6 | 60.6 | 79.0; [70.6, 89.2] | passes | fusion advantage not established |
| rx_survey_error_20m | 30 | 15 | 9.2 | 7.3 | 1.9; [1.5, 2.7] | fails | fusion advantage not established |
| rx_survey_error_20m | 30 | 50 | 18.2 | 18.2 | -0.0; [-0.5, 0.3] | passes | fusion advantage not established |
| rx_survey_error_20m | 30 | 150 | 35.7 | 61.1 | -25.4; [-29.5, -20.0] | passes | fusion advantage supported |
| altitude_120m | 30 | 15 | 9.4 | 7.3 | 2.1; [1.4, 2.8] | passes | fusion advantage not established |
| altitude_120m | 30 | 50 | 30.9 | 18.0 | 12.9; [9.7, 14.3] | passes | fusion advantage not established |
| altitude_120m | 30 | 150 | 89.8 | 60.2 | 29.6; [14.8, 45.7] | passes | fusion advantage not established |

## Held-out false-alarm rates

Brackets give approximate 95% intervals. Base thresholds are transferred from the first condition; own thresholds are recalibrated on a separate pool for the current condition.

| Condition | Detector | Window (s) | Base calibration | Own calibration |
|---|---|---:|---|---|
| independent | fused_15 | 30 | 0.0083 [0.0037, 0.0120] | 0.0083 [0.0037, 0.0120] |
| independent | fused_150 | 30 | 0.0080 [0.0047, 0.0113] | 0.0080 [0.0047, 0.0113] |
| independent | fused_50 | 30 | 0.0103 [0.0053, 0.0163] | 0.0103 [0.0053, 0.0163] |
| independent | tdoa_gls_15 | 30 | 0.0060 [0.0037, 0.0103] | 0.0060 [0.0037, 0.0103] |
| independent | tdoa_gls_150 | 30 | 0.0063 [0.0040, 0.0115] | 0.0063 [0.0040, 0.0115] |
| independent | tdoa_gls_50 | 30 | 0.0090 [0.0053, 0.0152] | 0.0090 [0.0053, 0.0152] |
| persistent | fused_15 | 30 | 0.1153 [0.0960, 0.1290] | 0.0097 [0.0053, 0.0143] |
| persistent | fused_150 | 30 | 0.0160 [0.0110, 0.0204] | 0.0132 [0.0088, 0.0190] |
| persistent | fused_50 | 30 | 0.0527 [0.0387, 0.0690] | 0.0050 [0.0022, 0.0110] |
| persistent | tdoa_gls_15 | 30 | 0.0075 [0.0040, 0.0120] | 0.0105 [0.0065, 0.0147] |
| persistent | tdoa_gls_150 | 30 | 0.0090 [0.0057, 0.0138] | 0.0088 [0.0050, 0.0127] |
| persistent | tdoa_gls_50 | 30 | 0.0090 [0.0055, 0.0145] | 0.0095 [0.0060, 0.0145] |
| decorr_10m | fused_15 | 30 | 0.0053 [0.0022, 0.0080] | 0.0120 [0.0057, 0.0185] |
| decorr_10m | fused_150 | 30 | 0.0110 [0.0077, 0.0152] | 0.0150 [0.0085, 0.0193] |
| decorr_10m | fused_50 | 30 | 0.0083 [0.0053, 0.0125] | 0.0132 [0.0090, 0.0187] |
| decorr_10m | tdoa_gls_15 | 30 | 0.0075 [0.0045, 0.0112] | 0.0085 [0.0055, 0.0163] |
| decorr_10m | tdoa_gls_150 | 30 | 0.0100 [0.0060, 0.0173] | 0.0083 [0.0040, 0.0132] |
| decorr_10m | tdoa_gls_50 | 30 | 0.0095 [0.0063, 0.0135] | 0.0088 [0.0053, 0.0132] |
| decorr_50m | fused_15 | 30 | 0.0187 [0.0120, 0.0240] | 0.0112 [0.0063, 0.0170] |
| decorr_50m | fused_150 | 30 | 0.0187 [0.0125, 0.0234] | 0.0080 [0.0043, 0.0123] |
| decorr_50m | fused_50 | 30 | 0.0307 [0.0198, 0.0440] | 0.0100 [0.0050, 0.0152] |
| decorr_50m | tdoa_gls_15 | 30 | 0.0088 [0.0055, 0.0127] | 0.0090 [0.0063, 0.0132] |
| decorr_50m | tdoa_gls_150 | 30 | 0.0110 [0.0070, 0.0160] | 0.0077 [0.0043, 0.0158] |
| decorr_50m | tdoa_gls_50 | 30 | 0.0092 [0.0060, 0.0143] | 0.0115 [0.0073, 0.0170] |
| logdist_pathloss | fused_15 | 30 | 0.0067 [0.0032, 0.0107] | 0.0073 [0.0040, 0.0127] |
| logdist_pathloss | fused_150 | 30 | 0.0035 [0.0013, 0.0059] | 0.0095 [0.0060, 0.0163] |
| logdist_pathloss | fused_50 | 30 | 0.0045 [0.0020, 0.0088] | 0.0085 [0.0055, 0.0125] |
| logdist_pathloss | tdoa_gls_15 | 30 | 0.0075 [0.0040, 0.0123] | 0.0067 [0.0035, 0.0118] |
| logdist_pathloss | tdoa_gls_150 | 30 | 0.0097 [0.0060, 0.0147] | 0.0103 [0.0067, 0.0145] |
| logdist_pathloss | tdoa_gls_50 | 30 | 0.0092 [0.0055, 0.0150] | 0.0095 [0.0057, 0.0130] |
| rayleigh_like_fading | fused_15 | 30 | 0.0070 [0.0035, 0.0101] | 0.0090 [0.0057, 0.0135] |
| rayleigh_like_fading | fused_150 | 30 | 0.0003 [0.0000, 0.0014] | 0.0057 [0.0035, 0.0110] |
| rayleigh_like_fading | fused_50 | 30 | 0.0000 [0.0000, 0.0009] | 0.0073 [0.0043, 0.0112] |
| rayleigh_like_fading | tdoa_gls_15 | 30 | 0.0075 [0.0043, 0.0107] | 0.0065 [0.0035, 0.0100] |
| rayleigh_like_fading | tdoa_gls_150 | 30 | 0.0080 [0.0050, 0.0140] | 0.0073 [0.0037, 0.0127] |
| rayleigh_like_fading | tdoa_gls_50 | 30 | 0.0092 [0.0057, 0.0152] | 0.0107 [0.0067, 0.0150] |
| antenna_sigma_4db | fused_15 | 30 | 0.0182 [0.0115, 0.0248] | 0.0085 [0.0055, 0.0135] |
| antenna_sigma_4db | fused_150 | 30 | 0.0715 [0.0583, 0.0823] | 0.0097 [0.0057, 0.0155] |
| antenna_sigma_4db | fused_50 | 30 | 0.0387 [0.0305, 0.0553] | 0.0083 [0.0050, 0.0138] |
| antenna_sigma_4db | tdoa_gls_15 | 30 | 0.0090 [0.0057, 0.0138] | 0.0100 [0.0055, 0.0145] |
| antenna_sigma_4db | tdoa_gls_150 | 30 | 0.0095 [0.0063, 0.0143] | 0.0090 [0.0055, 0.0145] |
| antenna_sigma_4db | tdoa_gls_50 | 30 | 0.0097 [0.0060, 0.0163] | 0.0097 [0.0055, 0.0150] |
| rx_survey_error_20m | fused_15 | 30 | 0.0097 [0.0055, 0.0140] | 0.0085 [0.0047, 0.0135] |
| rx_survey_error_20m | fused_150 | 30 | 0.0100 [0.0067, 0.0145] | 0.0070 [0.0045, 0.0125] |
| rx_survey_error_20m | fused_50 | 30 | 0.0130 [0.0083, 0.0195] | 0.0088 [0.0050, 0.0130] |
| rx_survey_error_20m | tdoa_gls_15 | 30 | 0.0125 [0.0070, 0.0164] | 0.0135 [0.0092, 0.0203] |
| rx_survey_error_20m | tdoa_gls_150 | 30 | 0.0077 [0.0050, 0.0123] | 0.0075 [0.0043, 0.0118] |
| rx_survey_error_20m | tdoa_gls_50 | 30 | 0.0103 [0.0065, 0.0160] | 0.0103 [0.0053, 0.0150] |
| altitude_120m | fused_15 | 30 | 0.0125 [0.0067, 0.0173] | 0.0073 [0.0043, 0.0112] |
| altitude_120m | fused_150 | 30 | 0.0490 [0.0377, 0.0578] | 0.0112 [0.0082, 0.0165] |
| altitude_120m | fused_50 | 30 | 0.0320 [0.0232, 0.0447] | 0.0112 [0.0077, 0.0165] |
| altitude_120m | tdoa_gls_15 | 30 | 0.0110 [0.0065, 0.0147] | 0.0118 [0.0080, 0.0173] |
| altitude_120m | tdoa_gls_150 | 30 | 0.0103 [0.0070, 0.0152] | 0.0092 [0.0057, 0.0127] |
| altitude_120m | tdoa_gls_50 | 30 | 0.0110 [0.0077, 0.0163] | 0.0095 [0.0060, 0.0145] |

All windows, methods, rates and radius intervals are available in `rates.csv` and `summary.json`. Compressed NPZ archives retain each trial's scores, environment ID and trial ID, with seed/config metadata and SHA-256 receipts.

These runs do not retroactively finalize the paper's earlier developmental intervals, sequential decision-time summaries, or hardware claims.
