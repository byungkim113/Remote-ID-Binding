# Design: hybrid binding — wideband timing on the downlink, learned RSSI maps for the Remote ID module

Date: 2026-10-25
Status: Approved by request (user asked to write and execute, 2026-10-25). Pre-registered criteria in §5 were committed before any hybrid code or result existed.
Follows: `2026-10-24-radio-map-binding-design.md` and `docs/results/m-results.md`.

## 1. Why

The radio-map pivot failed its pre-registered criterion at the base point: 296 m at T = 30 s, against an oracle of 48 m. The sweep located the cause:
- with training positions accurate to 10 m (95% radius) the joint test reached 88 m;
- with exact positions it reached 72 m.

Two quantities separate the joint test from the oracle:
1. **Map labels:** maps are trained on Remote ID claimed positions.
2. **Airframe track:** at test time it is inferred from RSSI.

The oracle has both exactly. Real Remote ID claim accuracy is not pinned down by any independent measurement found (§7). It is plausibly 5–15 m (95%) from GNSS error plus up to 1 s of data age, with 30 m as the FAA bound.

The airframe downlink is wideband (about 10–40 MHz), so time-difference-of-arrival (TDOA) at synchronized receivers can fix the airframe's position independently of any claim. Bluetooth Remote ID is narrowband (about 1 MHz) and times poorly, so pure TDOA binding stays limited by the module side. We ask:

> If receivers fix the airframe by TDOA on its downlink, and use those fixes both to label training traffic and as the airframe track at test time, how close does a map-based binding test for the Remote ID module get to the oracle?

## 2. Method

- **Airframe fixes.** Per 1 s bin, the airframe position from downlink TDOA is the true position plus horizontal Gaussian error. That error is independent across bins, with 95% radius `hyb_track_r95_m` (default 10 m).
  - This is an abstraction. It does not model TDOA as a function of bandwidth, SNR, multipath or geometry; §6 states this as the main limitation, and the value is swept.
- **Map labels** (`hyb_label_source = "tdoa"`). Training flights' module and downlink packets are labelled with the airframe's TDOA fixes, not with Remote ID claims.
  - Claim poisoning therefore has no effect on the labels. A false claim never reaches the map.
  - `hyb_label_source = "claim"` reproduces the pivot.
- **Hybrid test** (detector `hybrid`). A speed-limited path GLRT on the module's band-M likelihood:
  - **H0:** the module's path stays within a corridor of radius `hyb_track_r95_m + map_res_m` around the airframe's TDOA fixes;
  - **H1:** the module's path is free.
  - **Statistic:** the per-bin increment of min-cost(H0) − min-cost(H1) ≥ 0.
- **Pure-timing baseline** (detectors `tdoa_only_15`, `tdoa_only_50`, `tdoa_only_150`). The module is fixed by TDOA with 95% error 15 / 50 / 150 m, the airframe as above. The statistic is the mean fix distance.
  - These module errors are assumptions spanning optimistic to pessimistic for a ~1 MHz signal; no source was found. All three are reported rather than one chosen.
- **Kept:** oracle, joint (now trained on the same labels as the hybrid), map_localize, claim_check, P3 proposed, model baseline.

## 3. Reuse

Simulator, attacks, calibration with cluster bootstrap, E2 radius CLI, mismatch CLI, plots. New code:
- `tdoa_track` in `maps/training.py`;
- a hybrid series in `MapDetector`;
- `detectors/tdoa.py`;
- engine wiring, a verdict mode, and figure styles. Hybrid figures show six detectors: oracle, hybrid, joint, tdoa_only_50, P3 proposed and claim check. The rest go to tables only.

## 4. Experiments

Operating point P_FA = 0.01 and P_D ≥ 0.9, cluster-bootstrap intervals, 400 environments. Base: N_train = 300, labels from TDOA, `hyb_track_r95_m` = 10, π = 0, P0 channel parameters.

- **H1 Main comparison** at the base point: hybrid vs. oracle, joint, tdoa_only_*, claim_check and P3.
- **H2 Airframe-fix accuracy:** `hyb_track_r95_m` ∈ {3, 30} around 10.
- **H3 Label source:** `hyb_label_source` = claim (claim r95 30 m), with the hybrid test still anchored on TDOA fixes. This separates the label effect from the test-time track effect.
- **H4 Training volume:** `map_n_train` = 100.
- **H5 Calibration:** control only, with the hybrid detectors added. Every hybrid cell's cluster `ci` must contain 0.01.

## 5. Pre-registered kill criterion

At the base point and T = 30 s:
1. hybrid radius ≤ 100 m;
2. hybrid radius ≤ 1.5× oracle radius;
3. hybrid radius < joint radius (same maps), **and** hybrid radius < tdoa_only_50 radius.

Condition 3 requires that both the test-time track and the RSSI map add value over pure timing at the middle assumption.

- **If all hold:** the hybrid becomes the method for E3/E4 and hardware validation.
- **If any fails:** RSSI-map binding is retired, and results are written up as they stand.

The tdoa_only_15 and tdoa_only_150 comparisons are reported but are not part of the criterion.

## 6. Limitations stated up front

- TDOA performance is an error parameter, not a modelled waveform or receiver. Real TDOA on DJI-class downlinks needs GPS-disciplined receivers and suffers multipath; the H2 sweep brackets this.
- The receivers are assumed to separate and attribute downlink bursts of different airframes.
- Single altitude band (50–70 m); statistical channel; simulation only.
- An adaptive attacker that also controls a decoy downlink (so the "airframe" TDOA fix tracks the decoy) is the A1 case. It is caught only by the one-to-one binding rule of the original spec §2, not by this per-pair test.

## 7. Sources for claim accuracy (2026-10-25)

- **ASTM F3411-19:**
  - location messages carry a horizontal accuracy category (broadcast categories: <30 m, <10 m, <3 m, <1 m; 95% bounds);
  - `BcMaxDataAge` = 1 s (position may be up to 1 s old).
- **Aouladhadj et al.,** "Drone Detection and Tracking Using RF Identification Signals," *Sensors* 23(17):7650, 2023 (PMC10490811): positions decoded from DJI identification broadcasts differed from the pilot app's flight log by up to 15 m (Mavic 3), 17 m (Mavic Air) and 35 m (Mavic 2 Pro), growing with distance. Both positions derive from the same GNSS, so this bounds decoding and timing mismatch, not GNSS error.
- **Consumer GNSS accuracy** (secondary sources only; the primary ESA report was unreachable):
  - DJI Mini 4 Pro horizontal RMSE 2.5 m, CE90 3.8 m (aerocartwright.com benchmark);
  - an FAA BAA004 detect-and-avoid study assumed ~2.5 m lateral accuracy for a low-cost GPS chip.
- **Related work:** hybrid TDOA/RSS and TDOA/fingerprint localization exist for single emitters (e.g., LTE, UWB in mines). Using timing on one emitter to anchor a map test of another emitter's carrier was not found.

## 8. Amendment (2026-10-25, after the smoke run, before any full run)

**What the smoke run showed.** The 3-environment smoke run (meaningless sample size) showed a structural effect of the §2 error model. Fix errors that are independent per 1 s bin average down by √(window bins). A 50 m module fix then averages to a few metres over 20–30 s, and pure timing approaches the oracle. Real TDOA errors from multipath and blocked paths depend on geometry and persist over seconds, so the independent model is optimistic for every timing-based detector.

**What changes and what does not:**
- The §5 criterion and the base point are unchanged, and the base verdict remains the official one.
- One sensitivity point is added, `hyb_tdoa_tau_s = 5` s. Fix errors become AR(1) with a 5 s correlation time, applied to the airframe fixes (labels and test-time track) and to the pure-timing module fixes alike.
- Results report both. The 5 s value is an assumption (decorrelation over ~50 m of flight at 10 m/s), not a measured figure.

The verdict CLI default for `--factor` was 2.0 in every mode. Hybrid mode now defaults to 1.5, as §5 states.
