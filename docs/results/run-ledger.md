# Run ledger

Every experiment run, whether it ran to completion, and why any run stopped early. Run directories hold the resolved spec, seed, and git commit (`config.json`).

| run | directory | status | note | points saved |
|---|---|---|---|---|
| P3 E1 calibration (cross-band consistency) | `results/e1/e1_calibration_8199104249` | complete (5 tests) | Second E1 run after the interval-method fix; the first run (799afd4331) used Wilson intervals. |  |
| P3 E2 binding radius | `results/e2/e2_bd2dc8e2a8` | complete (15 points) | Kill criterion FAIL. | base, n_receivers=4, n_receivers=6, n_receivers=12, shadow_decorr_m=10.0, shadow_decorr_m=50.0, rho_los=0.3, rho_los=0.5, rho_los=0.7, rho_los=0.9, rho_nlos=0.5, altitude_m=30.0, altitude_m=120.0, speed_mps=5.0, speed_mps=15.0 |
| P3 E3/E4 | `—` | not run | Skipped by decision after the E2 verdict (detector ruled out). |  |
| Pivot M5 calibration (learned maps) | `results/m5/m5_calibration_505674ba26` | complete (5 tests) |  |  |
| Pivot M1–M4 radius sweep | `results/m/e2_9b5a08a91d` | complete (10 points) | Pre-registered verdict FAIL at claim r95 30 m. | base, map_n_train=10, map_n_train=30, map_n_train=100, map_n_train=1000, map_claim_r95_m=0.0, map_claim_r95_m=10.0, map_poison_frac=0.05, map_poison_frac=0.1, map_poison_frac=0.2 |
| Hybrid H5 calibration | `results/h5/h5_calibration_82bd167402` | complete (control) |  |  |
| Hybrid H1–H4 sweep | `results/h/e2_8b6ee3f111` | stopped after base point | Base verdict FAIL (condition 3); remaining points folded into the fused runs. | base |
| Fused v1 F6 calibration | `results/f6/f6_calibration_4e715f9902` | complete (control) |  |  |
| Fused v1 F1–F5 sweep | `results/f/e2_411bfb2e84` | stopped after base point | Base point failed never-worse at r = 15; verdict fixed (both gating points required). | base |
| Fused v2 calibration | `results/fv2c/fv2_calibration_53471509ab` | complete (control) |  |  |
| Fused v2 gating points | `results/fv2/e2_27d3c84ca5` | complete (2 planned points) | FAIL at base (r = 15); PASS at tau 5 s. | base, hyb_tdoa_tau_s=5.0 |
| Fused v3 calibration | `results/fv3c/fv3_calibration_772959c981` | complete (control) | All 9 fused cells inside their 95% intervals. |  |
| Fused v3 gating points | `results/fv3/e2_4ca20a5fea` | complete (2 planned points) | PASS at both points; final simulation iteration (pre-registered bb7be0c). | base, hyb_tdoa_tau_s=5.0 |
| Fused v3 suite S1 (attacks, E3) | `results/v3s1/e3_8451d64e4f` | complete | Summary saved; CLI crashed after writing it while printing (fixed in ccd065e). |  |
| Fused v3 suite S2 (radius sweep) | `results/v3s2/e2_caeaa747fe` | complete (8 points) | Base point reproduces the v3 gating run exactly. |  |
| Fused v3 suite S3 (mismatch) | `results/v3s3/v3_robustness_40389886bc` | complete (7 tests) |  |  |

Rules applied: a sweep was stopped early only when its pre-registered verdict was already determined (every gating point must pass, and one had failed). Points that were not run are stated, not imputed.
