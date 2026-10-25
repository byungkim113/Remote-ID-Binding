"""Pure-timing baseline: fix both emitters by TDOA and compare the fixes."""
from __future__ import annotations

import numpy as np

from ridbind.maps.training import R95_PER_SIGMA, fix_errors

# 95% errors assumed for a TDOA fix of the ~1 MHz Bluetooth Remote ID module (no source
# found); reported as a bracket, optimistic to pessimistic.
TDOA_ONLY_R95 = (15.0, 50.0, 150.0)


def tdoa_only_series(rng, airframe_fix_xy: np.ndarray, module_xy: np.ndarray, tau_s: float = 0.0, step_s: float = 1.0) -> dict[str, np.ndarray]:
    """Per-bin distance between the airframe fix and a module fix of each assumed accuracy."""
    out = {}
    for r in TDOA_ONLY_R95:
        m_fix = module_xy[:, :2] + fix_errors(rng, len(module_xy), r / R95_PER_SIGMA, tau_s, step_s)
        out[f"tdoa_only_{int(r)}"] = np.linalg.norm(m_fix - airframe_fix_xy[:, :2], axis=1)
    return out
