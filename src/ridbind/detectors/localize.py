"""Baseline: locate each emitter from cross-receiver differences, then compare tracks."""
from __future__ import annotations

import numpy as np

from ridbind.channel import pathloss
from ridbind.config import SimConfig
from ridbind.detectors.binning import receiver_pairs


class Localizer:
    """Grid search at a known altitude using the LOS path-loss model.

    LOS state and shadowing are unknown to the localizer; carrier frequency
    cancels in the differences, so one localizer serves both bands.
    """

    def __init__(self, rx: np.ndarray, cfg: SimConfig, altitude_m: float):
        g = np.arange(0.0, cfg.extent_m + 1e-9, cfg.localizer_res_m)
        gx, gy = np.meshgrid(g, g, indexing="ij")
        self.cand = np.column_stack([gx.ravel(), gy.ravel()])
        d3d = np.sqrt(
            np.sum((self.cand[:, None, :] - rx[None, :, :2]) ** 2, axis=-1) + (altitude_m - rx[None, :, 2]) ** 2
        )
        level = -pathloss.pl_los(d3d, 1.0)
        i, j = receiver_pairs(len(rx))
        self.pred = level[:, i] - level[:, j]  # (C, P)

    def locate(self, d: np.ndarray, min_pairs: int = 3) -> np.ndarray:
        """(n_bins, 2) least-squares position per bin; NaN if too few pairs."""
        out = np.full((d.shape[0], 2), np.nan)
        for b in range(d.shape[0]):
            ok = ~np.isnan(d[b])
            if ok.sum() < min_pairs:
                continue
            r = np.sum((self.pred[:, ok] - d[b, ok]) ** 2, axis=1)
            out[b] = self.cand[np.argmin(r)]
        return out


def track_distance_series(xy_m: np.ndarray, xy_a: np.ndarray) -> np.ndarray:
    return np.linalg.norm(xy_m - xy_a, axis=1)
