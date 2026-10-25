"""Per-receiver radio maps learned from Remote ID traffic at claimed positions."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import gaussian_filter

from ridbind.channel import pathloss
from ridbind.config import SimConfig
from ridbind.detectors.binning import bin_centers, pairwise_diffs, receiver_pairs
from ridbind.maps.training import TrainingFlight


@dataclass
class RadioMap:
    """Received level minus transmit power, per receiver, on a square grid of cell centres."""

    band: str
    res_m: float
    mean: np.ndarray  # (K, n, n) dB
    var: np.ndarray  # (K, n, n) variance of the mean estimate, dB^2
    sigma_d2: float  # per-bin variance of cross-receiver differences not explained by the map

    @property
    def n(self) -> int:
        return self.mean.shape[1]

    def cells(self, xy: np.ndarray) -> np.ndarray:
        """Flat index of the nearest cell for (..., 2) positions; edges are clamped."""
        ij = np.clip(np.rint(np.asarray(xy)[..., :2] / self.res_m).astype(int), 0, self.n - 1)
        return ij[..., 0] * self.n + ij[..., 1]


def grid_axis(cfg: SimConfig) -> np.ndarray:
    return np.arange(0.0, cfg.map_res_m * np.floor(cfg.extent_m / cfg.map_res_m) + 1e-9, cfg.map_res_m)


def model_level(xy: np.ndarray, alt: np.ndarray, rx: np.ndarray, fc_ghz: float) -> np.ndarray:
    """LOS 3GPP level toward each receiver, (n, K); LOS state and shadowing are left to the map."""
    d2 = np.sum((xy[:, None, :2] - rx[None, :, :2]) ** 2, axis=-1)
    d3d = np.sqrt(d2 + (np.asarray(alt)[..., None] - rx[None, :, 2]) ** 2)
    return -pathloss.pl_los(d3d, fc_ghz)


def _residuals(flights, band, cfg, rx):
    """Per-packet residuals after the LOS model and each flight's own power offset."""
    fc = cfg.freq_m_ghz if band == "M" else cfg.freq_a_ghz
    cells, rxs, res, fid = [], [], [], []
    g = cfg.map_res_m
    n = len(grid_axis(cfg))
    for f, fl in enumerate(flights):
        obs = fl.obs_m if band == "M" else fl.obs_a
        if len(obs.t) == 0:
            continue
        pos = fl.claimed.at(obs.t)
        lvl = model_level(pos[:, :2], pos[:, 2], rx, fc)[np.arange(len(obs.t)), obs.rx]
        r = obs.rssi - lvl
        r = r - np.median(r)  # transmit power differs per drone
        ij = np.clip(np.rint(pos[:, :2] / g).astype(int), 0, n - 1)
        cells.append(ij[:, 0] * n + ij[:, 1])
        rxs.append(obs.rx)
        res.append(r)
        fid.append(np.full(len(r), f))
    return np.concatenate(cells), np.concatenate(rxs), np.concatenate(res), np.concatenate(fid)


def _smooth_fit(cells, rxs, res, k, n, sigma_cells, lam):
    s = np.zeros((k, n * n))
    c = np.zeros((k, n * n))
    np.add.at(s, (rxs, cells), res)
    np.add.at(c, (rxs, cells), 1.0)
    s = np.stack([gaussian_filter(x.reshape(n, n), sigma_cells, mode="constant") for x in s])
    c = np.stack([gaussian_filter(x.reshape(n, n), sigma_cells, mode="constant") for x in c])
    return s, c, s / (c + lam)


def learn_band(flights: list[TrainingFlight], holdout: list[TrainingFlight], band: str, cfg: SimConfig, rx: np.ndarray) -> RadioMap:
    k, axis = len(rx), grid_axis(cfg)
    n, sig = len(axis), cfg.map_bandwidth_m / cfg.map_res_m
    cells, rxs, res, fid = _residuals(flights, band, cfg, rx)
    keep = np.ones(len(res), bool)
    for _ in range(2 if cfg.map_robust else 1):
        # Shrinkage toward the LOS model: lam = noise variance / field variance.
        _, _, f0 = _smooth_fit(cells[keep], rxs[keep], res[keep], k, n, sig, 1.0)
        e = res - f0.reshape(k, -1)[rxs, cells]
        s2_e = float(np.var(e[keep]))
        s2_f = max(float(np.var(res[keep])) - s2_e, 0.25)
        _, cnt, fhat = _smooth_fit(cells[keep], rxs[keep], res[keep], k, n, sig, s2_e / s2_f)
        if not cfg.map_robust:
            break
        # Drop flights whose residuals do not fit the map (e.g. false claimed tracks).
        score = np.array([np.median(np.abs(e[fid == f])) if np.any(fid == f) else 0.0 for f in range(len(flights))])
        med = np.median(score)
        mad = 1.4826 * np.median(np.abs(score - med)) + 1e-9
        keep = ~np.isin(fid, np.nonzero(score > med + 3.0 * mad)[0])
    lam = s2_e / s2_f
    gx, gy = np.meshgrid(axis, axis, indexing="ij")
    xy = np.column_stack([gx.ravel(), gy.ravel()])
    fc = cfg.freq_m_ghz if band == "M" else cfg.freq_a_ghz
    base = model_level(xy, np.full(len(xy), cfg.altitude_m), rx, fc).T.reshape(k, n, n)
    rmap = RadioMap(band=band, res_m=cfg.map_res_m, mean=base + fhat, var=s2_e / (cnt + lam), sigma_d2=0.0)
    rmap.sigma_d2 = _sigma_d2(rmap, holdout, band, cfg)
    return rmap


def _sigma_d2(rmap: RadioMap, holdout: list[TrainingFlight], band: str, cfg: SimConfig) -> float:
    """Variance of binned differences around the map at claimed positions, minus map variance."""
    i, j = receiver_pairs(rmap.mean.shape[0])
    mean, var = rmap.mean.reshape(len(rmap.mean), -1), rmap.var.reshape(len(rmap.var), -1)
    tc = bin_centers(cfg.bin_s, cfg.duration_s)
    r2, mv = [], []
    for fl in holdout:
        d = pairwise_diffs(fl.obs_m if band == "M" else fl.obs_a, cfg.bin_s, cfg.duration_s)
        c = rmap.cells(fl.claimed.at(tc))
        e = d - (mean[i][:, c] - mean[j][:, c]).T
        ok = ~np.isnan(e)
        r2.append((e[ok] - np.mean(e[ok])) ** 2 if ok.any() else np.empty(0))
        mv.append((var[i][:, c] + var[j][:, c]).T[ok])
    r2, mv = np.concatenate(r2), np.concatenate(mv)
    return float(max(np.mean(r2) - np.mean(mv), 0.25)) if len(r2) else 4.0


def learn_maps(flights, holdout, cfg: SimConfig, rx: np.ndarray) -> dict[str, RadioMap]:
    return {b: learn_band(flights, holdout, b, cfg, rx) for b in ("M", "A")}
