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
