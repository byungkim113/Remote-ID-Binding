import numpy as np

from ridbind.detectors.tdoa import TDOA_ONLY_R95, module_fixes, tdoa_only_series


def test_module_fixes_keys_and_scale():
    fx = module_fixes(np.random.default_rng(0), np.zeros((20000, 2)), tau_s=0.0, step_s=1.0)
    assert set(fx) == set(TDOA_ONLY_R95)
    for r, f in fx.items():
        assert abs(np.quantile(np.linalg.norm(f, axis=1), 0.95) - r) < 0.05 * r


def test_keys_and_shapes():
    fx = module_fixes(np.random.default_rng(0), np.zeros((30, 2)), 0.0, 1.0)
    out = tdoa_only_series(np.zeros((30, 2)), fx)
    assert set(out) == {f"tdoa_only_{int(r)}" for r in TDOA_ONLY_R95}
    assert all(v.shape == (30,) for v in out.values())


def test_statistic_grows_with_separation_and_shrinks_with_accuracy():
    rng = np.random.default_rng(1)
    air = np.zeros((5000, 2))
    near = tdoa_only_series(air, module_fixes(rng, np.zeros((5000, 2)), 0.0, 1.0))
    far = tdoa_only_series(air, module_fixes(rng, np.tile([200.0, 0.0], (5000, 1)), 0.0, 1.0))
    for r in TDOA_ONLY_R95:
        k = f"tdoa_only_{int(r)}"
        assert far[k].mean() > near[k].mean()
    assert near["tdoa_only_15"].mean() < near["tdoa_only_150"].mean()
