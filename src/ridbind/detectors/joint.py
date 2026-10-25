"""Detectors that use learned radio maps."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import minimum_filter

from ridbind.config import SimConfig
from ridbind.detectors.binning import receiver_pairs
from ridbind.maps.learn import RadioMap
from ridbind.maps.training import R95_PER_SIGMA


# Finite stand-in for "forbidden" so cost differences never become inf - inf.
_OUTSIDE_COST = 1e9


def disk(radius: int) -> np.ndarray:
    r = np.arange(-radius, radius + 1)
    return (r[:, None] ** 2 + r[None, :] ** 2) <= radius**2


def path_min_costs(nll: np.ndarray, n: int, radius: int) -> np.ndarray:
    """Minimum cumulative cost over speed-limited grid paths, after each bin.

    The transition allows any move within `radius` cells per bin at zero cost, so
    the dynamic programme is a running minimum filter.
    """
    fp = disk(radius)
    acc = nll[0].reshape(n, n)
    out = [acc.min()]
    for b in range(1, len(nll)):
        acc = nll[b].reshape(n, n) + minimum_filter(acc, footprint=fp, mode="constant", cval=np.inf)
        out.append(acc.min())
    return np.array(out)


class MapDetector:
    def __init__(self, maps: dict[str, RadioMap], cfg: SimConfig):
        self.n = maps["M"].n
        self.radius = int(np.ceil(cfg.track_vmax_mps * cfg.bin_s / cfg.map_res_m))
        self.maps = maps
        res = maps["M"].res_m
        c = np.arange(self.n * self.n)
        self.cell_xy = np.column_stack([(c // self.n) * res, (c % self.n) * res])
        # Hybrid corridor: a fix's 95% error radius plus one cell of grid quantization.
        self.corridor_m = cfg.hyb_track_r95_m + cfg.map_res_m
        self.soft_anchor = cfg.hyb_soft_anchor
        self.sigma_a2 = (cfg.hyb_track_r95_m / R95_PER_SIGMA) ** 2
        k = maps["M"].mean.shape[0]
        i, j = receiver_pairs(k)
        self.whiten = cfg.map_nll_whiten
        # Pair-to-receiver incidence, to count the receivers heard in each bin.
        self._incidence = np.zeros((len(i), k))
        self._incidence[np.arange(len(i)), i] = 1.0
        self._incidence[np.arange(len(i)), j] = 1.0
        self.pred, self.var = {}, {}
        for b, m in maps.items():
            mean, var = m.mean.reshape(k, -1), m.var.reshape(k, -1)
            self.pred[b] = (mean[i] - mean[j]).T  # (C, P)
            self.var[b] = (var[i] + var[j]).T + m.sigma_d2
        # Terms of sum_p w_p [(d_p - pred_p)^2 / v_p + log v_p], expanded so each bin is a matrix product.
        self._inv_v = {b: 1.0 / v for b, v in self.var.items()}
        self._pred_over_v = {b: self.pred[b] / self.var[b] for b in self.var}
        self._const = {b: self.pred[b] ** 2 / self.var[b] + np.log(self.var[b]) for b in self.var}

    def nll(self, d: np.ndarray, band: str) -> tuple[np.ndarray, np.ndarray]:
        """(n_bins, C) Gaussian negative log-likelihood per cell, and valid-pair counts per bin."""
        w = (~np.isnan(d)).astype(float)
        x = np.where(w > 0, d, 0.0)
        out = 0.5 * ((x**2) @ self._inv_v[band].T - 2.0 * x @ self._pred_over_v[band].T + w @ self._const[band].T)
        if self.whiten:
            # The P = K(K-1)/2 pair differences carry only K-1 independent residuals; with
            # equal variances their summed NLL is K/2 times the proper one (fused v2 spec §2).
            k_b = ((w @ self._incidence) > 0).sum(axis=1)
            out *= np.where(k_b >= 2, 2.0 / np.maximum(k_b, 1), 0.0)[:, None]
        return out, w.sum(axis=1).astype(int)

    def series(
        self,
        d_m: np.ndarray,
        d_a: np.ndarray,
        claimed_m_xy: np.ndarray,
        airframe_fix_xy: np.ndarray | None = None,
        module_fix_xy: dict[float, np.ndarray] | None = None,
    ) -> dict[str, np.ndarray]:
        nm, pm = self.nll(d_m, "M")
        na, pa = self.nll(d_a, "A")
        # Joint test: one shared path (H0) vs. separate paths (H1); per-bin increments
        # of the cumulative gain, so a window mean is proportional to the window total.
        g = path_min_costs(nm + na, self.n, self.radius) - path_min_costs(nm, self.n, self.radius) - path_min_costs(na, self.n, self.radius)
        joint = np.diff(g, prepend=0.0)
        # Fingerprint localization of each emitter, then distance between the fixes.
        res = self.maps["M"].res_m
        both = (pm > 0) & (pa > 0)
        cm, ca = np.argmin(nm, axis=1), np.argmin(na, axis=1)
        dxy = np.column_stack([cm // self.n - ca // self.n, cm % self.n - ca % self.n]) * res
        loc = np.where(both, np.linalg.norm(dxy, axis=1), np.nan)
        # Claim check: does M's signal fit the map at M's own reported position?
        c = self.maps["M"].cells(claimed_m_xy)
        claim = np.where(pm > 0, nm[np.arange(len(c)), c] / np.maximum(pm, 1), np.nan)
        out = {"joint": joint, "map_localize": loc, "claim_check": claim}
        if airframe_fix_xy is not None:
            # Hybrid: M's path confined to a corridor around the airframe's TDOA fixes (H0)
            # vs. a free path (H1), both on the band-M map only.
            d2 = np.sum((self.cell_xy[None, :, :] - airframe_fix_xy[:, None, :2]) ** 2, axis=-1)
            if self.soft_anchor:
                # v3: H0 pays the airframe-fix likelihood for every metre away from the fix,
                # so a decoy inside the old corridor is no longer free (fused v3 spec §1).
                anchor = 0.5 * d2 / self.sigma_a2
            else:
                anchor = np.where(d2 > self.corridor_m**2, _OUTSIDE_COST, 0.0)
            h0 = nm + anchor
            g = path_min_costs(h0, self.n, self.radius) - path_min_costs(nm, self.n, self.radius)
            out["hybrid"] = np.diff(g, prepend=0.0)
            # Fused: the same corridor test on map NLL plus the module's timing-fix likelihood.
            for r, fx in (module_fix_xy or {}).items():
                sig2 = (r / R95_PER_SIGMA) ** 2
                cost = nm + 0.5 * np.sum((self.cell_xy[None, :, :] - fx[:, None, :2]) ** 2, axis=-1) / sig2
                h0f = cost + anchor
                gf = path_min_costs(h0f, self.n, self.radius) - path_min_costs(cost, self.n, self.radius)
                out[f"fused_{int(r)}"] = np.diff(gf, prepend=0.0)
        return out
