"""3GPP path loss: TR 36.777 Annex B UMa-AV for aerial UEs, TR 38.901 UMa below 22.5 m.

Constants checked against TR 36.777 v15.0.0 Tables B-1 to B-3 and TR 38.901 v16.1.0
Tables 7.4.1-1 and 7.4.2-1 (docs/literature/p0-parameters.md). Simplification: the
terrestrial LOS breakpoint (PL2) is omitted; it only affects ground links beyond ~390 m.
"""
from __future__ import annotations

import numpy as np

AERIAL_MIN_H = 22.5


def p_los(d2d, h_ut):
    d2d = np.maximum(np.asarray(d2d, dtype=float), 1.0)
    h = np.broadcast_to(np.asarray(h_ut, dtype=float), d2d.shape)
    # Terrestrial UMa (TR 38.901 Table 7.4.2-1), C'(h)=0 for h <= 13 m.
    hc = np.clip(h, 13.0, 23.0)
    c_prime = np.where(h <= 13.0, 0.0, ((hc - 13.0) / 10.0) ** 1.5)
    terr = np.where(
        d2d <= 18.0,
        1.0,
        (18.0 / d2d + np.exp(-d2d / 63.0) * (1 - 18.0 / d2d))
        * (1 + c_prime * 1.25 * (d2d / 100.0) ** 3 * np.exp(-d2d / 150.0)),
    )
    # UMa-AV (TR 36.777 Table B-1), 22.5 < h <= 100 m; P_LOS = 1 above 100 m.
    hs = np.clip(h, AERIAL_MIN_H, 100.0)
    d1 = np.maximum(460.0 * np.log10(hs) - 700.0, 18.0)
    p1 = 4300.0 * np.log10(hs) - 3800.0
    aer = np.where(d2d <= d1, 1.0, d1 / d2d + np.exp(-d2d / p1) * (1 - d1 / d2d))
    aer = np.where(h > 100.0, 1.0, aer)
    return np.clip(np.where(h <= AERIAL_MIN_H, terr, aer), 0.0, 1.0)


def pl_los(d3d, fc_ghz):
    return 28.0 + 22.0 * np.log10(np.maximum(d3d, 1.0)) + 20.0 * np.log10(fc_ghz)


def pl_nlos(d3d, h_ut, fc_ghz):
    d3d = np.maximum(np.asarray(d3d, dtype=float), 1.0)
    h = np.broadcast_to(np.asarray(h_ut, dtype=float), d3d.shape)
    los = pl_los(d3d, fc_ghz)
    hs = np.maximum(h, AERIAL_MIN_H)
    aer = -17.5 + (46.0 - 7.0 * np.log10(hs)) * np.log10(d3d) + 20.0 * np.log10(40.0 * np.pi * fc_ghz / 3.0)
    terr = 13.54 + 39.08 * np.log10(d3d) + 20.0 * np.log10(fc_ghz) - 0.6 * (h - 1.5)
    # TR 38.901 takes max(LOS, NLOS') for UMa; TR 36.777 Table B-2 does not for UMa-AV.
    return np.where(h <= AERIAL_MIN_H, np.maximum(los, terr), aer)


def sigma_sf(los, h_ut):
    los = np.asarray(los, dtype=bool)
    h = np.broadcast_to(np.asarray(h_ut, dtype=float), los.shape)
    aer_los = 4.64 * np.exp(-0.0066 * h)
    s_los = np.where(h <= AERIAL_MIN_H, 4.0, aer_los)
    return np.where(los, s_los, 6.0)


def pl_logdist(d3d, fc_ghz, exponent):
    """Alternative model for E4 mismatch: free space at 1 m, then exponent n."""
    d3d = np.maximum(np.asarray(d3d, dtype=float), 1.0)
    fspl_1m = 20.0 * np.log10(4.0 * np.pi * fc_ghz * 1e9 / 299_792_458.0)
    return fspl_1m + 10.0 * exponent * np.log10(d3d)
