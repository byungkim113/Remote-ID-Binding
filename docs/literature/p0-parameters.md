# P0 parameter sources

Recorded 2026-10-24, before any P3 result. Each row gives the value the simulator uses, its source, and the conditions it was measured under.

## Simulator parameters

| Parameter | SimConfig field | Value used | Range to sweep | Source | Conditions | Confidence |
|---|---|---|---|---|---|---|
| Cross-band shadowing correlation, LOS links | `rho_los` | 0.0 | 0.0, 0.3, 0.5, 0.7, 0.9 | Kanhere, Nieman, Ghassemzadeh, "Indoor-Office Large-Scale Wireless Channel Characterization in cmWave/FR3 Spectrum," GLOBECOM 2025, arXiv 2510.00269, Table IIIb: SF inter-frequency correlation −0.08, 0.05, 0.00 (LOS). Tunnel measurement at 980/2400/5705 MHz: 0.04 between 2.4 and 5.7 GHz ([ResearchGate 287380639](https://www.researchgate.net/publication/287380639_Shadow_fading_cross-correlation_of_multi-frequencies_in_curved_subway_tunnels)) | Indoor office 6.9/8.3/14.5 GHz; curved subway tunnel. **No air-to-ground dual-band LOS measurement found.** | low (not A2G) |
| Cross-band shadowing correlation, NLOS links | `rho_nlos` | 0.85 | 0.5 (sensitivity) | Kanhere et al. Table IIIb: 0.91, 0.86, 0.90 (NLOS); urban macrocell 900/1800 MHz 0.79, 900/2100 MHz 0.84 (as reported in search summary of inter-band GSM/UMTS studies) | Indoor office FR3; urban cellular | medium |
| Shadowing decorrelation distance | `shadow_decorr_m` | 20 m | 10, 50 | TR 38.901 v16.1.0 Table 7.5-6: SF correlation distance UMa 37 m (LOS) / 50 m (NLOS), UMi 10 m / 13 m. TR 36.777 A.2.4: aerial SF re-drawn every 25 m of travel. A2G measurements: 4.6 m and 9.5–12.9 m (search summaries of [Drones 8(8):416](https://doi.org/10.3390/drones8080416) and related A2G campaigns) | Terrestrial UE (38.901); aerial mobility model (36.777); A2G at low altitude | medium |
| LOS-state decorrelation distance | `los_decorr_m` | 20 m | tied to `shadow_decorr_m` in E1 | No direct source; set equal to shadowing default | — | low |
| Remote ID module EIRP | `ptx_m_dbm` | 10 dBm | — | ASTM F3411-19 Table A3.2 BcMinEIRP: Bluetooth 2.4 GHz ≥ +5 dBm; Wi-Fi 2.4 GHz ≥ +15 dBm (wave-law type 1, e.g. USA). Appendix X1: field tests at 14 dBm, typical 20–26 dBm | Standard minimum vs. typical | medium |
| Remote ID packet rate | `rate_m_hz` | 3 Hz | — | ASTM F3411-19 §5.4.4 / Table A3.1: location ≥ 1 per s (BcMinUasLocRefreshRate = 1 s), static ≥ every 3 s (BcMinStaticRefreshRate = 3 s). BT4 legacy sends each message type separately, so ≥ ~2.3 packets/s at the minimum | Standard minimum | medium |
| Downlink EIRP | `ptx_a_dbm` | 20 dBm | — | DJI Mini 4 Pro spec: 2.4 GHz < 33 dBm (FCC), < 20 dBm (CE/SRRC/MIC); 5.8 GHz < 33 dBm (FCC), < 30 dBm (SRRC), < 14 dBm (CE) ([DJI](https://www.dji.com/support/product/mini-4-pro)) | Regulatory maxima by region; 20 dBm sits between CE and FCC limits | medium |
| Downlink band | `freq_a_ghz` | 5.8 GHz | 2.44 (same-band pivot) | DJI Mini 4 Pro: 2.400–2.4835, 5.170–5.250, 5.725–5.850 GHz | Band chosen adaptively by the link | high |

### Consequence for the design

Drone-to-rooftop links at 60 m are LOS with probability ≥ 0.9 within 400 m (TR 36.777 Table B-1), and the closest LOS evidence puts cross-band shadowing correlation near 0. The spec therefore splits ρ into `rho_los` and `rho_nlos`. The kill criterion is evaluated at `rho_los = 0.0`, `rho_nlos = 0.85`, and the verdict also reports the break-even `rho_los`. A prototype run at ρ = 0 (all links) gave proposed P_D 0.68 and baseline 0.32 at 160 m (P_FA 0.05, T = 30 s), so a FAIL for 2.4/5.8 GHz pairs is likely. The pre-registered pivot is same-band pairs. Their LOS correlation has no literature value and needs measurement.

## 3GPP constants check

Sources: TR 36.777 v15.0.0 (3GPP archive `36777-f00.zip`, Annex B rendered with LibreOffice); ETSI TR 138 901 V16.1.0.

| Constant in `channel/pathloss.py` | Code value | Standard value | Table | Match? |
|---|---|---|---|---|
| UMa-AV P_LOS d1 | max(460 log10 h − 700, 18) | same | 36.777 Table B-1 | yes |
| UMa-AV P_LOS p1 | 4300 log10 h − 3800 | same | 36.777 Table B-1 | yes |
| UMa-AV P_LOS = 1 above | 100 m | 100 m < h ≤ 300 m: 100% | 36.777 Table B-1 | yes |
| UMa-AV LOS PL | 28 + 22 log10 d3D + 20 log10 fc | same; no breakpoint for 22.5–300 m, d2D ≤ 4 km | 36.777 Table B-2 | yes |
| UMa-AV NLOS PL | −17.5 + (46 − 7 log10 h) log10 d3D + 20 log10(40π fc/3) | same, **without** max(LOS, ·); valid 10 m < h ≤ 100 m | 36.777 Table B-2 | formula yes; code had an extra max() → removed |
| UMa-AV σ_SF LOS | 4.64 exp(−0.0066 h) | same, 22.5 < h ≤ 300 m | 36.777 Table **B-3** (plan said B-2) | yes |
| UMa-AV σ_SF NLOS | 6 | 6, 22.5 < h ≤ 100 m | 36.777 Table B-3 | yes |
| UMa terrestrial P_LOS | 18/d + exp(−d/63)(1 − 18/d) × (1 + C'(h) 5/4 (d/100)^3 exp(−d/150)) | same | 38.901 Table 7.4.2-1 | yes |
| UMa terrestrial LOS PL | PL1 = 28 + 22 log10 d3D + 20 log10 fc | PL1 below d'BP, PL2 beyond | 38.901 Table 7.4.1-1 | PL1 yes; PL2 omitted (affects ground links > ~390 m only) |
| UMa terrestrial NLOS PL | max(LOS, 13.54 + 39.08 log10 d3D + 20 log10 fc − 0.6(h − 1.5)) | same | 38.901 Table 7.4.1-1 | yes |
| UMa terrestrial σ_SF | 4 (LOS), 6 (NLOS) | same | 38.901 Table 7.4.1-1 | yes |

## Related work: emitter-to-platform association

- Electronic support measures (ESM) maintain an Electronic Order of Battle of emitter–platform combinations, and multi-sensor ESM needs an association step so that every platform measures the same signal ([navalgazing EW Part 1](https://www.navalgazing.net/Electronic-Warfare-Part-1); [RF Cafe EW handbook, signal sorting](https://www.rfcafe.com/references/electrical/ew-radar-handbook/signal-sorting-methods-direction-finding.htm)). That work associates emitters with platforms by emitter parameters and direction of arrival. This project tests a co-location hypothesis between two heterogeneous civilian emitters from RSSI only, under an adversary who controls one emitter. A peer-reviewed ESM association reference is still needed before the paper; the sources found here are tutorials.
- LINKTRACE (author's own proposal, 2026-09-14) associates an unfamiliar RF signature with an independently tracked aircraft. The machinery is shared; the question and threat model differ.

## Novelty re-check (2026-10-24)

Queries: "Remote ID broadcast verify physical carrier airframe binding co-location downlink RSSI"; "Remote ID module swap transplant attack"; "verifying two transmitters co-located same platform".

- arXiv 2602.23760, "PLA for Drone RID Frames via Motion Estimation and Consistency Verification": authenticates RID frames with angle of arrival, Doppler, channel gain, and transmit-antenna count, checked against the **RID-claimed** motion (EKF + LSTM). It does not compare against a second emitter on the airframe.
- arXiv 2607.19650 and GhostBuster (CCNC 2024): consistency between claimed and physically inferred position.
- arXiv 2511.05796: cross-layer fingerprint fusion for a single link.

No work found that tests whether the Remote ID emitter and the airframe downlink share a carrier.
