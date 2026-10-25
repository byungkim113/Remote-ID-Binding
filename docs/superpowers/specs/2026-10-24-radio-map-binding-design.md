# Design: Remote ID airframe binding with learned per-site radio maps

Date: 2026-10-24
Status: Approved 2026-10-24. Related-work check done (§8); decisions resolved (§7).
Follows: `2026-10-24-rid-airframe-binding-design.md` (P3 verdict FAIL, `docs/results/p3-results.md`)

## 1. Why this pivot

P3 showed the following (simulation, P0 parameters, P_FA = 0.01, T = 30 s):

- **Model-only detectors fail.** The model-only consistency test and localize-then-compare never reached P_D = 0.9 within 320 m.
- **The oracle succeeds.** It knows the band-M radio map and the airframe track, and binds at 52 m (29 m at 60 s).

The gap comes from site-specific shadowing. Model-only detectors treat shadowing as noise; the oracle treats it as signal. Broadcast Remote ID itself supplies a stream of (claimed position, RSSI) pairs from ordinary compliant traffic, which can be used to learn that shadowing per receiver and per band.

We ask:

> With radio maps learned from routine Remote ID traffic at one site, how close does a binding test get to the oracle's binding radius, how much traffic does it need, and how much map poisoning can it tolerate?

Non-claims:
- This draft does not cover field performance.
- It does not cover maps that transfer across sites.
- It does not cover altitude bands outside the trained one (see §6).

## 2. What changes from the P0–P3 design

| Piece | P0–P3 | Pivot |
|---|---|---|
| Shadowing | nuisance, cancelled where possible | learned per receiver × band as a map |
| Test | M vs. A cross-receiver consistency | joint-vs-separate trajectory fit against learned maps (§3) |
| Inputs at test time | RSSI of M and A | RSSI of M and A + learned maps; claimed position c(t) used only during map learning |
| Reused | simulator, attacks, calibration with cluster bootstrap, E1/E2 harness | same |

## 3. Detector

For each receiver k and band b, a learned map gives the mean level `m_kb(x)` up to a per-flight transmit offset, plus a per-point uncertainty `s_kb(x)`. Cross-receiver differences remove the offset, as before.

**Binding test, a generalized likelihood ratio over trajectories on a grid:**
- **H0 (bound):** one trajectory x(t) explains both M's band-M differences and A's band-A differences.
- **H1 (unbound):** two trajectories x_M(t) and x_A(t) explain them separately.
- **Statistic:** the per-bin log-likelihood gain of H1 over H0, summed over the window. Trajectories are fit per bin on the localizer grid with a speed-limited smoothness penalty between bins, using Viterbi over grid cells.

This uses shadowing as position information for each band separately. It needs no cross-band correlation, which is what killed the P3 detector.

**Baselines kept:**
- the P3 proposed test;
- localize-then-compare with model-only maps;
- the oracle (true maps).

**New baselines:**
- Localize-then-compare with the *learned* maps, i.e. fingerprint localization of each emitter, then track distance. This tests whether the joint test adds anything beyond better localization.
- Claim verification with learned maps, in the style of GPS-Probe (§8): test M's RSSI against the learned map at M's own claimed position. Under A1/A2 the module reports its true position, so this check should pass the attack. Including it shows the binding gap directly, not by argument.

## 4. Map learning

- **Training data:** N_train honest flights at the site. Each contributes M-band and A-band RSSI at its Remote ID claimed positions.
  - **Default assumption:** honest-majority traffic, with claims accurate to ±30 m. FAA Remote ID requires 100 ft (30 m) horizontal accuracy at 95%.
  - Claimed-position error enters the map as blur.
- **Estimator** (revised in planning; an exact GP does not scale to ~10^5 packets per receiver):
  - per receiver and band, subtract the LOS 3GPP level at the claimed position and each flight's median offset (transmit power differs per drone);
  - bin the residuals on a 5 m grid and smooth them with a 5 m Gaussian kernel;
  - shrink toward the model with λ = noise variance / field variance, both estimated from the residuals, giving mean `f/(N+λ)` and variance `σ_e²/(N+λ)`;
  - estimate the per-bin difference variance σ_D² from 20 held-out honest flights.
- **Claim error:** a slowly varying (OU, τ = 30 s) horizontal error whose 95% radius is the stated value (30 m = FAA 100 ft).
- **Poisoning:** a fraction π of training flights report their track shifted by 200 m in a random direction.
  - Defense: drop flights whose median absolute residual exceeds the median + 3 MAD across flights, then refit.
  - Manipulated power is already absorbed by the per-flight offset.
  - Strategic poisoning (repeatedly mislabelling one region to plant a decoy-shaped map) is not modelled. It is a stated limitation of M4; prototype runs show naive shifts barely change map error.

## 5. Experiments and pre-registered criteria

Operating point as before: P_FA = 0.01, P_D ≥ 0.9, cluster-bootstrap intervals.

- **M1 Learning curve:** binding radius vs. N_train ∈ {10, 30, 100, 300, 1000} flights, at P0 parameters (rho_los = 0, rho_nlos = 0.85), K = 8, altitude 60 m.
- **M2 Detector comparison** at the largest N_train: joint test vs. learned-map localize-then-compare vs. P3 proposed vs. oracle.
- **M3 Claim error:** Remote ID position error σ_c ∈ {0, 10, 30} m during training.
- **M4 Poisoning:** π ∈ {0, 0.05, 0.1, 0.2}.
- **M5 Calibration validity:** the E1 control/mismatch suite with learned maps.

**Kill criterion** (fixed before any pivot result): at N_train = 300, σ_c = 30 m, π = 0 and T = 30 s, the joint test must reach a binding radius:
- ≤ 100 m, and
- ≤ 2× the oracle's radius, and
- smaller than learned-map localize-then-compare.

If it fails, the RSSI approach is retired and timing-based binding (synchronized receivers) becomes the next spec.

## 6. Simulator changes needed

1. **Altitude.** The P0–P3 shadowing field does not depend on altitude. Training and test flights in M1–M5 share one altitude band (60 m ± 10 m). Altitude-dependent maps are future work, and P3 already showed high flights (120 m) are hard even for the oracle (139 m radius at 60 s).
2. **Training-traffic generator:** honest flights with claimed positions = true + Gaussian error σ_c; adversarial training flights for M4.
3. **Map estimator module and joint-trajectory detector module,** each unit-tested on noiseless fields: the map recovers the field, and the joint test recovers a known separation.
4. **Separate grids:** maps and trajectory fits use a 5 m grid (`map_res_m`). The P3 model-only localizer keeps its 10 m grid for comparability.

## 7. Decisions (resolved 2026-10-24)

1. **Map source:** honest-majority Remote ID claims, σ_c = 30 m in the kill criterion. Operator flight logs are not assumed.
2. **Training budget in the kill criterion:** N_train = 300 flights. M1 still reports 10–1000.
3. **Radius bar:** 100 m at T = 30 s, together with ≤ 2× the oracle radius and smaller than learned-map localize-then-compare.

## 8. Relation to existing work (checked 2026-10-24)

- **Learning from broadcast traffic to verify aircraft positions is established for ADS-B.**
  - GPS-Probe trains on RSSI and server timestamps of ADS-B messages from many crowdsourced ground sensors to estimate true aircraft position and flag GPS spoofing (IEEE MDM 2019; extended as "GPS spoofed or not? Exploiting RSSI and TSS in crowdsourced air traffic control data," *Distributed and Parallel Databases*, 2020, https://link.springer.com/article/10.1007/s10619-020-07302-1).
  - Crowd-GPS-Sec (Jansen et al., IEEE S&P 2018) detects and localizes GPS spoofing from ADS-B time of arrival on crowdsourced sensors.
  - "Trust the Crowd" applies wireless witnessing to ADS-B surveillance.

  All three verify one emitter's position claim.
- **Radio maps for UAVs are studied for communications,** not security: UAV-aided radio-map construction (arXiv 2107.10574), channel knowledge maps for cellular-connected UAVs (arXiv 2409.00016), and route-level low-altitude radio maps transferred from ground crowdsourced data (arXiv 2602.10736).
- **Crowdsourced indoor radio maps** handle noisy location labels (e.g. RCILS, Sensors 2017), and adversarial attacks on fingerprint localization are studied indoors.
- **Remote ID physical-layer checks** (P0 notes): GhostBuster, arXiv 2607.19650, and arXiv 2602.23760 verify Remote ID position or motion claims for one emitter.

**Novelty claimed after this check:**
- binding *two* emitters on one airframe against an adversary whose position claims are true, a case claim-verification methods pass by construction;
- doing so in low-altitude urban drone traffic, with the two emitters on different bands;
- quantifying how much poisoned training traffic the learned maps tolerate in this setting.

Learning maps from broadcast traffic is **not** claimed as new.
