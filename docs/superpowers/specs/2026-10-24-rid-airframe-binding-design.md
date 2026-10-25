# Design: Passive-RF Binding of Broadcast Remote ID to the Airframe

Date: 2026-10-24
Status: approved; implementation plan for P0-P3 in docs/superpowers/plans/2026-10-24-rid-binding-p0-p3.md
Target: full paper at a later venue (venue chosen after P3 results). AICAP 2027 paper deadline is not targeted.

## 1. Question

Broadcast Remote ID (B-RID) asserts the identity of a module and an operator, not of an airframe. Singapore's CAAS requires B-RID on every UA above 250 g from 1 Dec 2025, and the broadcast must carry the CAAS-assigned operator ID. The FAA explicitly allows a registered add-on module to move between aircraft.

Existing defenses test other quantities:

- Position-consistency checks (GhostBuster, CCNC 2024; arXiv 2607.19650) test whether the claimed position c(t) matches physical-layer evidence about the module's position.
- Optional ASTM F3411 authentication messages test message integrity.
- RF-fingerprint authentication tests the identity of a single emitter.

A genuine, signed module that reports its true position while mounted on the wrong carrier passes all three. We ask:

> From passive received-signal-strength measurements at K ground receivers, can we decide whether the Remote ID emitter M and the airframe downlink emitter A ride the same airframe, and how small a carrier separation can be detected within T seconds at a fixed false-alarm rate?

Non-claims: this work does not establish field performance (no hardware in phase 1), does not identify individual airframes from RF alone (the fingerprint check in E5 is model-level), and does not address directional-antenna attackers.

## 2. Problem formulation

Emitters:

- M: Remote ID module. BLE legacy advertising and/or Wi-Fi beacon at 2.4 GHz, roughly 1 Hz per message type.
- A: airframe downlink (video/telemetry), 2.4 or 5.8 GHz, modeled as sampled at about 10 Hz.

Receivers R_1..R_K at known positions log RSSI y^E_k(t) for emitter E in {M, A}.

Measurement model (dB):

    y^E_k(t) = P^E(t) + G^E_k(t) - PL(d_k(p_E(t)), h) - S^{f_E}(p_E(t), k) + F^E_k(t) + n

- P^E(t): transmit power, unknown and possibly attacker-controlled over time.
- G^E_k(t): antenna pattern and orientation gain toward receiver k.
- PL: 3GPP TR 36.777 aerial path loss with LOS probability.
- S^f: spatially correlated shadowing field for band f (exponential correlation, decorrelation distance d_c). The two bands' fields are correlated with coefficient rho_los on LOS links and rho_nlos on NLOS links. P0 (docs/literature/p0-parameters.md) found cross-band shadowing correlation near 0 under LOS and about 0.85 under NLOS, and drone-to-rooftop links are mostly LOS.
- F: fast fading, Rician under LOS and Rayleigh under NLOS.
- n: receiver noise; RSSI is quantized to 1 dB and dropped below sensitivity.

Hypotheses:

- H0 (bound): p_M(t) = p_A(t) + delta, |delta| <= 0.3 m.
- H1 (unbound): p_M(t) follows a separate trajectory from an attacker class (Section 3).

Pair test and system use. The hypothesis test above is applied to one (M, A) pair. A deployed verifier applies it to every Remote ID track and every nearby downlink and requires a one-to-one binding: an M that binds to no downlink is a fabricated or relayed broadcast, and an A that binds to no M is an airframe flying without Remote ID. Under attack A1, a decoy carrying the module and its own downlink therefore leaves the real airframe's downlink unbound. We assume receivers can separate and attribute downlink emissions of different airframes (by channel, timing, or fingerprint); this assumption is stated as a limitation.

Detectors operate on cross-receiver differences y^E_k - y^E_l. A common transmit-power offset, constant or time-varying, cancels in these differences, so an attacker who controls only M's transmit power cannot shape the statistic. Expected mechanism: co-located emitters share shadowing up to rho_los/rho_nlos and antenna-pattern differences, so the binding radius should scale with d_c and receiver geometry.

## 3. Threat model

| Attack | Co-location test | Airframe model check | Claimed-position check (prior work) |
|---|---|---|---|
| A0 Ground relay or stationary spoofer | detects | n/a | partial |
| A1 Decoy carrier at separation d | detects if d > binding radius | n/a | misses (true position reported) |
| A2 Formation decoy, small d, path-matched with lag and jitter | limit measured in E2/E3 | n/a | misses |
| A3 Genuine module on the wrong airframe | misses (truly co-located) | detects model mismatch | misses |
| A4 Signed, false claimed position | n/a | n/a | detects |

Out of scope, stated as limitations: directional or beam-steering attacker antennas (break the cross-receiver cancellation), jamming, compromised receivers, attacks on cryptography.

## 4. Architecture

Python package `ridbind`. Each run is defined by a YAML config plus seeds and writes results to `results/<config-hash>_<seed>/` with the resolved config.

    config -> scenario -> trajectories -> channel -> observations -> detectors -> stats/results

| Unit | Responsibility | Depends on |
|---|---|---|
| `scenario` | Area extent, receiver layouts (K = 3..12, rooftop or ground), per-receiver shadowing fields with d_c, mixed per link state by rho_los / rho_nlos | numpy |
| `trajectories` | Drone paths (waypoint legs, survey, delivery corridor) with speed and turn-rate limits; attacker paths A0-A2 derived from the drone path | scenario (extent) |
| `channel` | RSSI per emitter, band, receiver: path loss, LOS probability, shadowing lookup, fading, antenna pattern, quantization, sensitivity dropouts, emitter packet timing | scenario, trajectories |
| `detectors` | Proposed cross-receiver difference consistency test (batch and sequential CUSUM/SPRT); localize-then-compare baseline; oracle with known shadowing map; null calibration to target P_FA | channel output format only |
| `experiments` | Parameter sweeps and curve generation for E1-E4 and E6 | all of the above |
| `fingerprint` | Airframe model-mismatch verification on Glüge V2 using the existing SE-Residual CNN | Glüge V2 path from config |
| `utm` | Small self-written separation simulation driven by a per-track trust score | detectors output |

Observation format between `channel` and `detectors`: per emitter, a list of (t, receiver_id, rssi_dB) records with missing packets omitted. Detectors align M and A onto a common time grid and must accept gaps and receivers with no reception.

Error handling:

- A null calibration with fewer than N_min samples (default 2000) is flagged and not reported.
- Every result records seed, resolved config, and git commit.

## 5. Experiments

Operating point unless stated: P_FA = 0.01, P_D >= 0.9.

- E1 Calibration validity: measured P_FA under calibration/test mismatch in d_c (calibrate 20 m, test 10 and 50 m), path-loss exponent, and fading model.
- E2 Binding radius (headline): minimum detectable separation d for T in {10, 30, 60} s, swept over K, d_c, rho_los, rho_nlos, altitude, speed. Proposed vs. localize-then-compare vs. oracle.
- E3 Time to decision for A0, A1, A2 with the sequential detector.
- E4 Robustness: antenna-pattern mismatch between M and A, channel-model mismatch (calibrate on 3GPP, test on a log-distance path-loss model with heavier fading), receiver position error. Clock offset between receivers is not tested: packets are matched across receivers by content, so in this model a clock offset only shifts bin edges.
- E5 Airframe model-mismatch verification on Glüge V2: equal error rate vs. SNR. Reported as model-level evidence only.
- E6 UTM loop: trust-driven separation buffers; attacks missed vs. throughput lost.

Kill criterion: at the P0 values rho_los = 0.0 and rho_nlos = 0.85 and the primary window T = 30 s, the proposed test must give a binding radius at least 2x smaller than localize-then-compare. If it does not, the core claim fails and we pivot to (a) same-band emitter pairs or (b) TDOA with synchronized receivers, rather than tuning the detector until it passes. The verdict also reports the break-even rho_los: the lowest swept value from which the criterion holds. For the same-band pivot, that value becomes the quantity hardware must measure.

## 6. Testing

pytest, with:

- Shadowing field: empirical spatial correlation matches the exponential model within tolerance; band-A correlation with band M matches rho_los on LOS links and rho_nlos on NLOS links.
- Path loss: matches TR 36.777 formulas at reference distances and heights.
- Detector invariance: adding a constant or time-varying common offset to all of M's RSSI values leaves the statistic unchanged (property test).
- Calibration: on H0 simulations, empirical P_FA at the calibrated threshold matches the target within binomial tolerance.
- Reproducibility: identical seed and config give identical outputs.

## 7. Storage and layout

All project files live on the PortableSSD (exFAT, ~254 GB free on 2026-10-24).

    /Volumes/PortableSSD/rid-binding/
      PLAN.md                    progress, checklist, next actions; updated every session
      docs/superpowers/specs/    this design
      src/ridbind/{scenario,trajectories,channel,detectors,experiments,fingerprint,utm}/
      tests/
      configs/
      results/                   gitignored
      .venv/                     created with `python3 -m venv --copies` (exFAT has no symlinks); gitignored

- Git: `core.symlinks=false`, `core.fileMode=false`; `._*` and `.DS_Store` ignored.
- Glüge V2 is read in place from `/Volumes/PortableSSD/noisy-drone-rf-v2/drone_RF_data` via config; no copies or links.
- Commits carry no Claude co-author trailer.

## 8. Phases

- P0 Setup and literature check: values for cross-band shadowing correlation between 2.4 and 5.8 GHz, shadowing decorrelation distance for air-to-ground links, TR 36.777 parameters; electronic-warfare emitter-to-platform association literature for related work.
- P1 `scenario`, `trajectories`, `channel` with tests.
- P2 `detectors` and calibration with tests.
- P3 E1-E4; apply the kill criterion.
- P4 E5.
- P5 E6.
- P6 Paper draft.

Hardware validation (ESP32 OpenDroneID beacons plus SDRs, or lab USRPs) and venue selection are outside this spec.

## 9. Relation to existing work by the author

LINKTRACE asks which RF signature belongs to an independently tracked aircraft. This project asks whether two emitters share one airframe under an adversary trying to defeat the test. Association machinery may be shared; the question, threat model, and evaluation differ.

## 10. References to start from

- CAAS, Remote identification: https://www.caas.gov.sg/unmanned-aircraft/remote-identification/
- CAAS, B-RID requirement from 1 Dec 2025: https://www.caas.gov.sg/resources/media-and-publication/newsroom/broadcast-remote-identification-requirement-for-unmanned-aircraft-to-come-into-e/
- GhostBuster: https://ssciancalepore.win.tue.nl/publications_pdf/2024_Keizer_CCNC.pdf
- Remote ID Spoofing-Aware Trajectory Planning, arXiv 2607.19650
- Securing UAV Communications by Fusing Cross-Layer Fingerprints, arXiv 2511.05796
- Controller-Only False Confirmation in Passive RF UAV Link Detection, arXiv 2609.25294
- 3GPP TR 36.777, Enhanced LTE support for aerial vehicles
