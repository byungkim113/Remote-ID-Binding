"""Smooth random azimuth gain pattern of an airframe-mounted antenna."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class AntennaPattern:
    a: np.ndarray  # cosine coefficients, harmonics 1..H
    b: np.ndarray  # sine coefficients

    def gain_db(self, az) -> np.ndarray:
        az = np.asarray(az, dtype=float)[..., None]
        n = np.arange(1, len(self.a) + 1)
        return (self.a * np.cos(n * az) + self.b * np.sin(n * az)).sum(-1)


def random_pattern(rng, sigma_db: float, n_harm: int = 3) -> AntennaPattern:
    # Each harmonic contributes (a^2 + b^2)/2 to the variance over azimuth.
    s = sigma_db / np.sqrt(n_harm)
    return AntennaPattern(a=rng.normal(0, s, n_harm), b=rng.normal(0, s, n_harm))
