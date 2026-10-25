"""Spatially correlated Gaussian fields on a square grid."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.fft import next_fast_len
from scipy.ndimage import map_coordinates


def gaussian_field(rng: np.random.Generator, n: int, res_m: float, decorr_m: float) -> np.ndarray:
    """Unit-variance field with correlation approximately exp(-r / decorr_m).

    Spectral synthesis on a periodic grid of at least twice the size; the crop removes most
    wrap-around correlation.
    """
    m = next_fast_len(2 * n)
    k = np.fft.fftfreq(m, d=res_m)  # cycles per metre
    kx, ky = np.meshgrid(k, k, indexing="ij")
    k2 = kx**2 + ky**2
    # 2-D Fourier transform of exp(-r/L) is proportional to (1 + (2 pi k L)^2)^(-3/2).
    psd = (1.0 + (2.0 * np.pi * decorr_m) ** 2 * k2) ** -1.5
    white = rng.standard_normal((m, m))
    field = np.real(np.fft.ifft2(np.fft.fft2(white) * np.sqrt(psd)))[:n, :n]
    field -= field.mean()
    return field / field.std()


@dataclass
class GridField:
    values: np.ndarray  # (n, n), index [ix, iy]
    res_m: float

    def sample(self, xy: np.ndarray) -> np.ndarray:
        """Bilinear lookup at (..., 2) positions in metres; edges are clamped."""
        xy = np.asarray(xy, dtype=float)
        idx = xy[..., :2] / self.res_m
        n = self.values.shape[0]
        idx = np.clip(idx, 0, n - 1)
        flat = idx.reshape(-1, 2).T
        out = map_coordinates(self.values, flat, order=1, mode="nearest")
        return out.reshape(xy.shape[:-1])
