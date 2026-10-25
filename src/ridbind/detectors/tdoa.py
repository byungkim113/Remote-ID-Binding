"""Pure-timing baseline: fix both emitters by TDOA and compare the fixes."""
from __future__ import annotations

import numpy as np

from ridbind.maps.training import R95_PER_SIGMA

# 95% errors assumed for a TDOA fix of the ~1 MHz Bluetooth Remote ID module (no source
# found); reported as a bracket, optimistic to pessimistic.
TDOA_ONLY_R95 = (15.0, 50.0, 150.0)


def tdoa_only_series(rng, airframe_fix_xy: np.ndarray, module_xy: np.ndarray) -> dict[str, np.ndarray]:
    """Per-bin distance between the airframe fix and a module fix of each assumed accuracy."""
    out = {}
    for r in TDOA_ONLY_R95:
        m_fix = module_xy[:, :2] + rng.normal(0.0, r / R95_PER_SIGMA, size=(len(module_xy), 2))
        out[f"tdoa_only_{int(r)}"] = np.linalg.norm(m_fix - airframe_fix_xy[:, :2], axis=1)
    return out
