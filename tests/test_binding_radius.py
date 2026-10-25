import math

import pytest

from ridbind.config import SimConfig
from ridbind.experiments.binding_radius import binding_radius, sweep_points


def test_binding_radius_interpolates_in_log_separation():
    r = binding_radius([10, 100], [0.5, 1.0], 0.75)
    assert r == pytest.approx(math.sqrt(10 * 100))
    assert binding_radius([0, 10], [0.0, 1.0], 0.5) == pytest.approx(5.0)
    assert binding_radius([0, 10], [0.0, 0.5], 0.9) == math.inf
    assert binding_radius([5, 10], [0.95, 1.0], 0.9) == 5.0


def test_sweep_points_skip_base_duplicates():
    pts = sweep_points(SimConfig(n_receivers=8), {"n_receivers": [4, 8, 12]})
    assert [(a, v) for a, v, _ in pts] == [("base", None), ("n_receivers", 4), ("n_receivers", 12)]
