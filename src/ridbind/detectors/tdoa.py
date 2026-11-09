"""Pure-timing baseline: fix both emitters by TDOA and compare the fixes."""
from __future__ import annotations

import numpy as np

from ridbind.maps.training import R95_PER_SIGMA, fix_errors

# 95% errors assumed for a TDOA fix of the ~1 MHz Bluetooth Remote ID module (no source
# found); reported as a bracket, optimistic to pessimistic.
TDOA_ONLY_R95 = (15.0, 50.0, 150.0)


def module_fixes(rng, module_xy: np.ndarray, tau_s: float, step_s: float) -> dict[float, np.ndarray]:
    """Module TDOA fixes for each assumed accuracy; shared by pure timing and the fused test."""
    return {r: module_xy[:, :2] + fix_errors(rng, len(module_xy), r / R95_PER_SIGMA, tau_s, step_s) for r in TDOA_ONLY_R95}


def tdoa_only_series(airframe_fix_xy: np.ndarray, fixes: dict[float, np.ndarray]) -> dict[str, np.ndarray]:
    """Per-bin distance between the airframe fix and the module fix, per assumed accuracy."""
    return {f"tdoa_only_{int(r)}": np.linalg.norm(f - airframe_fix_xy[:, :2], axis=1) for r, f in fixes.items()}


def tdoa_gls_series(
    airframe_fix_xy: np.ndarray,
    fixes: dict[float, np.ndarray],
    airframe_r95_m: float,
    tau_s: float,
    step_s: float,
) -> dict[str, np.ndarray]:
    """Known-simulator-covariance GLRT for a constant horizontal displacement.

    Independent airframe/module errors have per-coordinate variance
    (r_airframe**2 + r_module**2) / R95_PER_SIGMA**2 and common AR(1)
    correlation. These covariance parameters are simulator inputs, not estimates.
    The comparator is specialized to constant displacement, not arbitrary motion.

    For each prefix, Q = ||1' R^-1 D||**2 / (sigma2 * 1' R^-1 1).
    Return successive differences of Q: existing prefix means then equal Q/n,
    preserving the ranking at each fixed window. All prefixes take O(n) work.
    """
    for name, value in (("airframe_r95_m", airframe_r95_m), ("step_s", step_s)):
        if not np.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be finite and positive")
    if not np.isfinite(tau_s) or tau_s < 0:
        raise ValueError("tau_s must be finite and nonnegative")
    airframe = np.asarray(airframe_fix_xy, dtype=float)
    if airframe.ndim != 2 or airframe.shape[1] != 2 or len(airframe) == 0 or not np.isfinite(airframe).all():
        raise ValueError("airframe fixes must be a nonempty finite (n, 2) array")
    if not fixes:
        raise ValueError("fixes must contain at least one module fix series")

    a = 0.0 if tau_s == 0 else np.exp(-step_s / tau_s)
    endpoint = 1.0 / (1.0 + a)
    interior = (1.0 - a) / (1.0 + a)
    # R^-1 1 has endpoint weights 1/(1+a) and interior weights
    # (1-a)/(1+a). Its one-bin value is 1, handled separately below.
    q_sum = 2.0 * endpoint + (np.arange(1, len(airframe) + 1) - 2) * interior
    q_sum[0] = 1.0
    out = {}
    for radius, module_fix in fixes.items():
        if not np.isfinite(radius) or radius <= 0:
            raise ValueError("module r95 must be finite and positive")
        module = np.asarray(module_fix, dtype=float)
        if module.shape != airframe.shape or not np.isfinite(module).all():
            raise ValueError("module fixes must match the finite airframe (n, 2) array")
        difference = module - airframe
        weighted_sum = interior * np.cumsum(difference, axis=0) + (endpoint - interior) * (difference[0] + difference)
        weighted_sum[0] = difference[0]
        sigma = np.hypot(radius, airframe_r95_m) / R95_PER_SIGMA
        prefix_q = np.sum((weighted_sum / sigma)**2, axis=1) / q_sum
        out[f"tdoa_gls_{int(radius)}"] = np.diff(prefix_q, prepend=0.0)
    return out
