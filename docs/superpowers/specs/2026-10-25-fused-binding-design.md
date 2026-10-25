# Design: fused binding — module timing + learned map, anchored on the airframe's timing track

Date: 2026-10-25
Status: Approved by request (user asked to try the fused detector, 2026-10-25). Pre-registered criteria in §4 were committed before any fused code or result existed.
Follows: `2026-10-25-hybrid-binding-design.md` (base verdict FAIL on its condition 3).

## 1. Why

At the hybrid base point (T = 30 s; N_train 300; TDOA labels; airframe fix r95 10 m; independent fix errors) the hybrid reached a 58 m radius. That met ≤ 100 m, met ≤ 1.5× the oracle (48 m), and beat the claim-label joint test (86 m). It lost to pure timing at the 50 m module-fix assumption (35 m) and the 15 m assumption (10 m), and beat it only at 150 m (88 m).

Each detector discards information the other uses:
- the hybrid ignores the module's own timing fixes;
- pure timing ignores the learned band-M map.

A detector that uses both should do at least as well as the better of the two across the whole bracket of module-timing accuracy, which no single assumption pins down.

We ask:

> Does combining the module's timing fixes with its map likelihood, inside the airframe-anchored path test, beat both the hybrid and pure timing at every assumed module-timing accuracy, under independent and correlated timing errors?

## 2. Method

- **Module fixes.** For each assumed 95% module-fix error r ∈ {15, 50, 150} m, the fix is the true module position plus error from `fix_errors`. Errors are independent per bin, or AR(1) with `hyb_tdoa_tau_s`. These are the same draws the `tdoa_only_r` baseline uses in that trial.
- **Fused statistic** (`fused_r`): a speed-limited path GLRT on the summed per-cell cost
  - cost = band-M map NLL + 0.5 · |cell − module fix|² / σ_r², with σ_r = r / 2.448;
  - H0: the path stays within the airframe corridor (radius `hyb_track_r95_m + map_res_m` around airframe TDOA fixes);
  - H1: the path is free;
  - statistic = per-bin increment of min-cost(H0) − min-cost(H1).

  The detector assumes independent fix errors in its likelihood even when they are correlated, the same mismatch the pure-timing baseline carries.
- **Unchanged:** maps, labels, airframe fixes, corridor, and all hybrid-spec detectors.

## 3. Experiments

Same harness and operating point as the hybrid spec (P_FA 0.01, P_D ≥ 0.9, cluster bootstrap, 400 environments).

- **F1 Base:** N_train 300, TDOA labels, airframe fix r95 10 m, `hyb_tdoa_tau_s` = 0.
- **F2 Correlated timing errors:** `hyb_tdoa_tau_s` = 5 s.
- **F3 Airframe-fix accuracy:** r95 ∈ {3, 30} m.
- **F4 Claim labels:** `hyb_label_source` = claim.
- **F5 Training volume:** N_train 100.
- **F6 Calibration:** control only. Every `fused_*` cell's cluster `ci` must contain 0.01.

## 4. Pre-registered kill criterion (gating: F1 **and** F2, T = 30 s)

At each of F1 and F2:
1. fused_50 radius ≤ 100 m and ≤ 1.5× oracle radius;
2. for every r ∈ {15, 50, 150}: fused_r radius ≤ 1.10 × min(hybrid radius, tdoa_only_r radius). The 10% allowance covers radius estimation noise when the two are nearly equal;
3. fused_50 radius < min(hybrid radius, tdoa_only_50 radius), a strict improvement at the middle assumption.

"Not reached" counts as infinite, and infinite never passes 1 or 3. In condition 2, if both components are infinite, the bound is infinite and condition 2 holds automatically for that r.

- **PASS:** the fused detector is the method going forward (E3/E4, physically grounded timing model, hardware).
- **FAIL:** the conclusion is that binding should use the better single tool for the measured timing accuracy, and we write up as is.

## 5. Limitations

As in the hybrid spec §6:
- timing accuracy is a parameter, not a modelled waveform;
- downlink attribution is assumed;
- single altitude band; simulation only.

Additionally:
- the fused likelihood weights map and timing terms by their assumed variances;
- a mis-stated σ_r (true error differs from the assumed one) is not tested here.
