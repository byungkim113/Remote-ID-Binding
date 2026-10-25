import numpy as np
import pytest

from ridbind.config import AttackConfig, SimConfig
from ridbind.detectors.calibration import alarm_rate, threshold
from ridbind.experiments.engine import DETECTORS, Run, simulate, window_stats

SMALL = SimConfig(extent_m=400.0, grid_res_m=4.0, n_receivers=5, duration_s=10.0, localizer_res_m=20.0)


def _runs(n):
    return [Run("null", AttackConfig(), n, 0), Run("far", AttackConfig(kind="follower", sep_m=150.0), n, 1)]


def test_shapes_and_reproducibility():
    a = simulate(SMALL, _runs(6), n_env=2, seed=3)
    b = simulate(SMALL, _runs(6), n_env=2, seed=3)
    for d in DETECTORS:
        assert a["null"][d].shape == (6, 10)
        assert np.array_equal(a["null"][d], b["null"][d], equal_nan=True)


def test_parallel_matches_serial():
    a = simulate(SMALL, _runs(4), n_env=2, seed=3, workers=1)
    b = simulate(SMALL, _runs(4), n_env=2, seed=3, workers=2)
    assert np.array_equal(a["far"]["proposed"], b["far"]["proposed"], equal_nan=True)


def test_streams_differ():
    r = simulate(SMALL, [Run("x", AttackConfig(), 4, 0), Run("y", AttackConfig(), 4, 1)], n_env=1, seed=3)
    assert not np.array_equal(r["x"]["proposed"], r["y"]["proposed"], equal_nan=True)


@pytest.mark.slow
def test_calibrated_false_alarm_rate_holds_on_fresh_nulls():
    cal = simulate(SMALL, [Run("null", AttackConfig(), 600, 0)], n_env=20, seed=11, workers=4)
    fresh = simulate(SMALL, [Run("null", AttackConfig(), 600, 1)], n_env=20, seed=11, workers=4)
    for d in DETECTORS:
        thr = threshold(window_stats(cal["null"][d], SMALL, [10])[:, 0], 0.1, n_min=600)
        rate = alarm_rate(window_stats(fresh["null"][d], SMALL, [10])[:, 0], thr)
        assert 0.05 < rate < 0.15, (d, rate)


def test_trial_envs_match_simulate_order():
    from ridbind.experiments.engine import trial_envs

    e = trial_envs(7, 3)
    assert e.tolist() == [0, 0, 0, 1, 1, 2, 2]
    r = simulate(SMALL, [Run("x", AttackConfig(), 7, 0)], n_env=3, seed=3)
    assert r["x"]["proposed"].shape[0] == len(e)


def test_map_detectors_appear_only_when_maps_are_trained():
    from ridbind.experiments.engine import MAP_DETECTORS, detector_names

    assert detector_names(SMALL) == DETECTORS
    cfg = SMALL.replace(map_n_train=5, map_n_holdout=2, map_res_m=20.0, map_bandwidth_m=20.0)
    assert detector_names(cfg) == DETECTORS + MAP_DETECTORS
    r = simulate(cfg, _runs(2), n_env=1, seed=3)
    for d in DETECTORS + MAP_DETECTORS:
        assert r["far"][d].shape == (2, 10)


def test_hybrid_detectors_appear_when_enabled():
    from ridbind.experiments.engine import FUSED_DETECTORS, HYBRID_DETECTORS, MAP_DETECTORS, detector_names

    cfg = SMALL.replace(map_n_train=5, map_n_holdout=2, map_res_m=20.0, map_bandwidth_m=20.0, hyb_enabled=True, hyb_label_source="tdoa")
    assert detector_names(cfg) == DETECTORS + MAP_DETECTORS + HYBRID_DETECTORS + FUSED_DETECTORS
    r = simulate(cfg, _runs(2), n_env=1, seed=3)
    for d in HYBRID_DETECTORS + FUSED_DETECTORS:
        assert r["far"][d].shape == (2, 10)


def test_hybrid_requires_maps():
    from ridbind.experiments.engine import detector_names

    with pytest.raises(ValueError, match="map_n_train"):
        detector_names(SMALL.replace(hyb_enabled=True))
