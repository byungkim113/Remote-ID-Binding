# Frozen carrier-binding evaluation

Completed conditions: 2/2.

Manifest SHA-256: `67d6af654a95848e9249c5892e4af3ee4f168a14932b908a73d0826ef60bb924`. Source commit: `cc0247fbbccbbd991e8de971fecea89fd020514f`.

**Smoke run: software validation only; not scientific evidence.**

The comparator uses the simulator's known AR(1) timing covariance and tests constant displacement. Calibration and evaluation use different environments. All methods see the same observations within each trial.

Intervals are approximate, pointwise 95% environment-cluster bootstrap intervals with threshold recalibration. Rate intervals include a binomial floor; this does not establish exact coverage under clustering. Radius intervals use bootstrap first crossings. The false-alarm check requires the upper interval bound to be at most 0.02 for both methods. It does not prove an exact 0.01 false-alarm rate or simultaneous control across conditions.

Negative radius differences favor fusion; positive differences favor GLS timing. An unidentified difference or unbounded radius is retained as such.

| Condition | Window (s) | Module r95 (m) | Fused radius (m) | GLS radius (m) | Fused minus GLS (m), 95% CI | False-alarm check | Result |
|---|---:|---:|---:|---:|---|---|---|
| independent | 6 | 15 | 25.2 | 8.5 | 16.7; [0.0, 18.5] | fails | fusion advantage not established |
| independent | 6 | 50 | >30 | 24.1 | unidentified; unidentified | fails | fusion advantage not established |
| independent | 6 | 150 | >30 | >30 | unidentified; unidentified | fails | fusion advantage not established |
| persistent | 6 | 15 | 25.9 | 26.5 | -0.5; [-1.8, 0.0] | fails | fusion advantage not established |
| persistent | 6 | 50 | >30 | >30 | unidentified; unidentified | fails | fusion advantage not established |
| persistent | 6 | 150 | >30 | >30 | unidentified; unidentified | fails | fusion advantage not established |

## Held-out false-alarm rates

Brackets give approximate 95% intervals. Base thresholds are transferred from the first condition; own thresholds are recalibrated on a separate pool for the current condition.

| Condition | Detector | Window (s) | Base calibration | Own calibration |
|---|---|---:|---|---|
| independent | fused_15 | 6 | 0.0000 [0.0000, 0.1684] | 0.0000 [0.0000, 0.1684] |
| independent | fused_150 | 6 | 0.4000 [0.1912, 0.6395] | 0.4000 [0.1912, 0.6395] |
| independent | fused_50 | 6 | 0.1500 [0.0321, 0.3789] | 0.1500 [0.0321, 0.3789] |
| independent | tdoa_gls_15 | 6 | 0.3500 [0.0000, 0.5922] | 0.3500 [0.0000, 0.5922] |
| independent | tdoa_gls_150 | 6 | 0.2500 [0.0000, 0.4910] | 0.2500 [0.0000, 0.4910] |
| independent | tdoa_gls_50 | 6 | 0.1000 [0.0123, 0.3170] | 0.1000 [0.0123, 0.3170] |
| persistent | fused_15 | 6 | 0.1000 [0.0000, 0.3170] | 0.1500 [0.0000, 0.3789] |
| persistent | fused_150 | 6 | 0.3500 [0.0000, 0.6000] | 0.1000 [0.0000, 0.3170] |
| persistent | fused_50 | 6 | 0.1000 [0.0123, 0.3170] | 0.0500 [0.0000, 0.2487] |
| persistent | tdoa_gls_15 | 6 | 0.2500 [0.0000, 0.4910] | 0.3000 [0.1000, 0.5428] |
| persistent | tdoa_gls_150 | 6 | 0.1500 [0.0000, 0.5000] | 0.1500 [0.0000, 0.3789] |
| persistent | tdoa_gls_50 | 6 | 0.1000 [0.0000, 0.3170] | 0.1000 [0.0123, 0.3170] |

All windows, methods, rates and radius intervals are available in `rates.csv` and `summary.json`. Compressed NPZ archives retain each trial's scores, environment ID and trial ID, with seed/config metadata and SHA-256 receipts.

These runs do not retroactively finalize the paper's earlier developmental intervals, sequential decision-time summaries, or hardware claims.
