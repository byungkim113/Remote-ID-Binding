# Design: fused binding v2 — correctly weighted map likelihood

Date: 2026-10-25
Status: Approved by request (user, 2026-10-25: "one last simulation iteration"). Pre-registered before any v2 code or result.
Follows: `2026-10-25-fused-binding-design.md`.

## 1. What v1 showed

The fused v1 base point (T = 30 s) passed four of six checks: ≤ 100 m, ≤ 1.5× oracle, strictly better at r = 50, and never-worse at r = 50 and r = 150. It failed never-worse at r = 15:

| | fused_15 | tdoa_only_15 | bound (1.10 × 9.8) |
|---|---|---|---|
| radius | 17.4 m | 9.8 m | 10.8 m |

At r = 150 it reached 38.5 m against 86.8 m for pure timing and 59.1 m for the hybrid.

## 2. Hypothesis

The map NLL sums the per-pair Gaussian terms over all P = K(K−1)/2 receiver pairs as if they were independent. They are linear functions of K per-receiver residuals.

For residuals e_k with equal variance u, Σ_{i<j}(e_i − e_j)² = K Σ_k(e_k − ē)², and each pair has variance 2u. The pairwise NLL is therefore K/2 times the proper rank-(K−1) NLL, for both the quadratic term and the log-variance term (P · 2/K = K − 1). With K = 8, the map term is weighted 4× too heavily relative to the timing term. When module timing is precise, this overweighted map term should dominate the fused cost and degrade it, which is what v1 showed at r = 15.

## 3. Change

New flag `map_nll_whiten` (default False, so earlier runs reproduce). When True, `MapDetector.nll` multiplies each bin's NLL by 2/K_b, where K_b is the number of receivers with at least one valid pair in that bin.

- With complete data and equal per-receiver variances this is exact.
- With heteroscedastic map variances or missing receivers it is an approximation (stated limitation).

The scaling applies to every map-based detector. Argmin-based `map_localize` is unaffected; joint, hybrid, claim check and fused change.

Nothing else changes: maps, labels, fixes, corridor, attacks, and the operating point.

## 4. Runs and pre-registered criterion

- **Calibration:** control only, as F6. Every `fused_*` cell's cluster `ci` must contain 0.01.
- **Gating points:** F1 base and F2 (`hyb_tdoa_tau_s` = 5) only, all other settings as the fused spec, with a new seed.
- **Criterion:** identical to fused spec §4, at T = 30 s, at both F1 and F2:
  1. fused_50 ≤ 100 m and ≤ 1.5× oracle;
  2. fused_r ≤ 1.10 × min(hybrid, tdoa_only_r) for r ∈ {15, 50, 150};
  3. fused_50 < min(hybrid, tdoa_only_50).

**Outcomes:**
- **PASS:** fused v2 is the method going forward. Simulation work stops; next is the write-up and hardware measurement of real Remote ID timing accuracy.
- **FAIL:** simulation work also stops. The write-up recommends the better single tool for the measured timing accuracy.

Either way this is the last simulation iteration, as agreed.
