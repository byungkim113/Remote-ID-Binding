import numpy as np

from ridbind.detectors.tdoa import TDOA_ONLY_R95, tdoa_only_series


def test_keys_and_shapes():
    fixes = np.zeros((30, 2))
    out = tdoa_only_series(np.random.default_rng(0), fixes, np.zeros((30, 2)))
    assert set(out) == {f"tdoa_only_{int(r)}" for r in TDOA_ONLY_R95}
    assert all(v.shape == (30,) for v in out.values())


def test_statistic_grows_with_separation_and_shrinks_with_accuracy():
    rng = np.random.default_rng(1)
    fixes = np.zeros((5000, 2))
    near = tdoa_only_series(rng, fixes, np.zeros((5000, 2)))
    far = tdoa_only_series(rng, fixes, np.tile([200.0, 0.0], (5000, 1)))
    for r in TDOA_ONLY_R95:
        k = f"tdoa_only_{int(r)}"
        assert far[k].mean() > near[k].mean()
    assert near["tdoa_only_15"].mean() < near["tdoa_only_150"].mean()
