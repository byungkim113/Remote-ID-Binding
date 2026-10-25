# Design: fused binding v3 — soft anchor instead of a hard corridor (FINAL simulation iteration)

Date: 2026-10-25
Status: Approved by request (user, 2026-10-25: "do v3 with the same safeguards"). Pre-registered before any v3 code or result.
Follows: `2026-10-25-fused-v2-whitened-design.md`.

## Safeguards (agreed with the user before this spec was written)

1. The pass bar is identical, word for word, to fused spec §4 and v2 §4.
2. The write-up reports v1, v2 and v3 as a sequence, each with its numbers and the reason for the next change.
3. v3 is the final simulation iteration. If it fails, no v4 is run in simulation; the next step is the write-up or hardware.

## 1. What v2 showed and the diagnosed cause

v2 base point (T = 30 s) passed every check except never-worse at r = 15:

| | fused_15 | tdoa_only_15 | bound |
|---|---|---|---|
| radius | 14.1 m | 9.7 m | 10.7 m |

The whole difference sits at one separation:

| separation | 5 m | 10 m | 20 m |
|---|---|---|---|
| P_D tdoa_only_15 | 0.13 | 0.94 | 1.00 |
| P_D fused_15 | 0.11 | 0.80 | 1.00 |

**Cause:** under H0 the hybrid and fused tests let the module's path lie anywhere inside a hard corridor of radius `hyb_track_r95_m + map_res_m` (15 m) around the airframe fixes, at zero cost. A decoy closer than the corridor radius can be explained at zero cost under H0 as well as H1, so the statistic is near zero except when airframe-fix noise moves the corridor. Pure timing has no corridor and compares fix distances directly. The hard corridor was an approximation chosen for simplicity, not the likelihood of the fix-error model.

## 2. Change

New flag `hyb_soft_anchor` (default False, so earlier runs reproduce). When True, the hybrid and fused H0 costs replace the hard corridor with the Gaussian airframe-fix likelihood:

- per cell and bin: 0.5 · |cell − airframe fix|² / σ_A², with σ_A = `hyb_track_r95_m` / 2.448;
- H1 has no airframe term (the module is not assumed to be on the airframe);
- statistic: per-bin increment of min-cost(H0) − min-cost(H1).

Like the timing term, this assumes independent fix errors, a mismatch under F2's correlated errors.

**Unchanged from v2:** whitened map NLL (`map_nll_whiten = true`), maps, labels, fixes, attacks, operating point, seeds scheme (new seeds).

## 3. Runs and pre-registered criterion

- **Calibration:** control only. Every `fused_*` cell's cluster `ci` must contain 0.01.
- **Gating points:** F1 base and F2 (`hyb_tdoa_tau_s` = 5) only, as in v2.
- **Criterion:** identical to fused spec §4, at T = 30 s, at both F1 and F2:
  1. fused_50 ≤ 100 m and ≤ 1.5× oracle;
  2. fused_r ≤ 1.10 × min(hybrid, tdoa_only_r) for r ∈ {15, 50, 150};
  3. fused_50 < min(hybrid, tdoa_only_50).

  Here "hybrid" is the hybrid test as computed in the same run, so it uses the soft anchor too. Condition 2 therefore compares fused v3 with hybrid v3.

**Outcomes:**
- **PASS:** fused v3 becomes the final method. Next it gets the complete suite: all sweeps, all attacks (including ground relay and formation decoys), mismatch calibration, E3/E4. Then the write-up and hardware.
- **FAIL:** simulation iteration stops. The write-up reports fusion as best except where module timing is excellent, and hardware measurement of real Remote ID timing accuracy decides deployment.
