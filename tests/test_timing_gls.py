import numpy as np
import pytest

from ridbind.config import AttackConfig, SimConfig
from ridbind.detectors import tdoa
from ridbind.experiments.engine import (
    DETECTORS,
    FUSED_DETECTORS,
    HYBRID_DETECTORS,
    MAP_DETECTORS,
    Run,
    detector_names,
    simulate,
    window_stats,
)


def _gls(airframe, fixes, airframe_r95_m=10.0, tau_s=0.0, step_s=1.0):
    function = getattr(tdoa, "tdoa_gls_series", None)
    assert callable(function), "the known-covariance timing GLS comparator is missing"
    return function(airframe, fixes, airframe_r95_m, tau_s, step_s)


def _config(**changes):
    assert hasattr(SimConfig(), "timing_gls_enabled"), "the opt-in GLS configuration is missing"
    return SimConfig(**changes)


def _dense_prefix_scores(airframe, module, airframe_r95, module_r95, tau, step):
    difference = module - airframe
    variance = (airframe_r95**2 + module_r95**2) / 2.448**2
    scores = []
    for n in range(1, len(difference) + 1):
        times = np.arange(n) * step
        correlation = np.eye(n) if tau == 0 else np.exp(-np.abs(times[:, None] - times[None, :]) / tau)
        inverse_weight = np.linalg.solve(variance * correlation, np.ones(n))
        weighted_displacement = inverse_weight @ difference[:n]
        scores.append(weighted_displacement @ weighted_displacement / inverse_weight.sum())
    return np.asarray(scores)


@pytest.mark.parametrize("tau", [0.0, 5.0])
def test_every_prefix_agrees_with_dense_covariance_gls(tau):
    rng = np.random.default_rng(431)
    airframe = rng.normal(0, 12, (9, 2))
    fixes = {r: rng.normal(15, r, (9, 2)) for r in (15.0, 50.0, 150.0)}
    actual = _gls(airframe, fixes, tau_s=tau, step_s=0.7)
    assert set(actual) == {"tdoa_gls_15", "tdoa_gls_50", "tdoa_gls_150"}
    for r, module in fixes.items():
        expected = _dense_prefix_scores(airframe, module, 10.0, r, tau, 0.7)
        assert actual[f"tdoa_gls_{int(r)}"].shape == (9,)
        np.testing.assert_allclose(np.cumsum(actual[f"tdoa_gls_{int(r)}"]), expected, rtol=2e-13, atol=1e-13)
        single = _gls(airframe[:1], {r: module[:1]}, tau_s=tau, step_s=0.7)
        assert single[f"tdoa_gls_{int(r)}"][0] == pytest.approx(expected[0])


@pytest.mark.parametrize("tau", [0.0, 5.0])
def test_score_is_invariant_to_shared_rotation_and_translation(tau):
    rng = np.random.default_rng(12)
    airframe = rng.normal(0, 12, (12, 2))
    fixes = {50.0: rng.normal(5, 40, (12, 2))}
    angle = 0.73
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    shift = np.array([900.0, -200.0])
    actual = _gls(airframe, fixes, tau_s=tau)["tdoa_gls_50"]
    transformed = _gls(airframe @ rotation + shift, {50.0: fixes[50.0] @ rotation + shift}, tau_s=tau)
    np.testing.assert_allclose(transformed["tdoa_gls_50"], actual, rtol=1e-12, atol=1e-12)


def test_independent_samples_accumulate_information_linearly():
    airframe = np.zeros((64, 2))
    fixes = {50.0: np.tile([3.0, -4.0], (64, 1))}
    scores = np.cumsum(_gls(airframe, fixes)["tdoa_gls_50"])
    variance = (50.0**2 + 10.0**2) / 2.448**2
    np.testing.assert_allclose(scores, np.arange(1, 65) * 25 / variance)


def test_persistent_errors_contribute_less_information_than_independent_errors():
    airframe = np.zeros((64, 2))
    fixes = {50.0: np.tile([3.0, -4.0], (64, 1))}
    independent = np.cumsum(_gls(airframe, fixes)["tdoa_gls_50"])
    persistent = np.cumsum(_gls(airframe, fixes, tau_s=1e8)["tdoa_gls_50"])
    assert persistent[0] == pytest.approx(independent[0])
    assert persistent[-1] < persistent[0] * 1.000001
    assert persistent[-1] < independent[-1] / 60


@pytest.mark.parametrize("tau", [0.0, 5.0])
def test_identical_fixes_give_zero_score(tau):
    airframe = np.arange(14, dtype=float).reshape(7, 2)
    scores = _gls(airframe, {50.0: airframe.copy()}, tau_s=tau)
    np.testing.assert_array_equal(scores["tdoa_gls_50"], np.zeros(7))


def test_window_statistics_recover_prefix_gls_divided_by_number_of_bins():
    airframe = np.zeros((4, 2))
    module = np.array([[30.0, 10.0], [5.0, -5.0], [10.0, 7.0], [-50.0, 1.0]])
    scores = _gls(airframe, {50.0: module}, tau_s=5.0)["tdoa_gls_50"]
    expected = _dense_prefix_scores(airframe, module, 10.0, 50.0, 5.0, 1.0)
    actual = window_stats(scores[None, :], SimConfig(), [1.0, 2.0, 4.0])
    np.testing.assert_allclose(actual[0], expected[[0, 1, 3]] / [1, 2, 4])


@pytest.mark.parametrize("parameter", ["airframe_r95_m", "step_s"])
@pytest.mark.parametrize("value", [0.0, -1.0, np.nan, np.inf, -np.inf])
def test_positive_scalar_parameters_are_validated(parameter, value):
    with pytest.raises(ValueError, match=parameter):
        _gls(np.zeros((2, 2)), {50.0: np.ones((2, 2))}, **{parameter: value})


@pytest.mark.parametrize("tau", [-1.0, np.nan, np.inf, -np.inf])
def test_correlation_time_must_be_finite_and_nonnegative(tau):
    with pytest.raises(ValueError, match="tau_s"):
        _gls(np.zeros((2, 2)), {50.0: np.ones((2, 2))}, tau_s=tau)


@pytest.mark.parametrize("radius", [0.0, -1.0, np.nan, np.inf, -np.inf])
def test_module_radius_must_be_finite_and_positive(radius):
    with pytest.raises(ValueError, match="module.*r95"):
        _gls(np.zeros((2, 2)), {radius: np.ones((2, 2))})


@pytest.mark.parametrize("bad", [np.empty((0, 2)), np.zeros(2), np.zeros((2, 3)), np.full((2, 2), np.nan), np.full((2, 2), np.inf)])
def test_airframe_arrays_must_be_nonempty_finite_xy_pairs(bad):
    with pytest.raises(ValueError, match="airframe"):
        _gls(bad, {50.0: np.ones((2, 2))})


@pytest.mark.parametrize("bad", [np.empty((0, 2)), np.zeros(2), np.zeros((2, 3)), np.zeros((3, 2)), np.full((2, 2), np.nan), np.full((2, 2), np.inf)])
def test_module_arrays_must_match_finite_airframe_xy_pairs(bad):
    with pytest.raises(ValueError, match="module"):
        _gls(np.zeros((2, 2)), {50.0: bad})


def test_at_least_one_module_fix_series_is_required():
    with pytest.raises(ValueError, match="fixes"):
        _gls(np.zeros((2, 2)), {})


def test_opt_in_defaults_off_and_preserves_legacy_detector_registration():
    cfg = _config()
    assert cfg.timing_gls_enabled is False
    assert detector_names(cfg) == DETECTORS
    assert detector_names(cfg.replace(map_n_train=2)) == DETECTORS + MAP_DETECTORS
    assert detector_names(cfg.replace(map_n_train=2, hyb_enabled=True)) == (
        DETECTORS + MAP_DETECTORS + HYBRID_DETECTORS + FUSED_DETECTORS
    )


def test_gls_registration_requires_hybrid_and_trained_maps():
    cfg = _config(timing_gls_enabled=True)
    with pytest.raises(ValueError, match="hyb_enabled"):
        detector_names(cfg)
    with pytest.raises(ValueError, match="map_n_train"):
        detector_names(cfg.replace(hyb_enabled=True))
    actual = detector_names(cfg.replace(hyb_enabled=True, map_n_train=2))
    expected = DETECTORS + MAP_DETECTORS + HYBRID_DETECTORS + FUSED_DETECTORS
    assert actual == expected + ("tdoa_gls_15", "tdoa_gls_50", "tdoa_gls_150")


@pytest.mark.parametrize("tau", [0.0, 5.0])
def test_real_simulator_legacy_scores_are_bit_identical_when_gls_is_enabled(tau):
    cfg = _config(
        extent_m=200.0,
        grid_res_m=10.0,
        n_receivers=4,
        duration_s=4.0,
        localizer_res_m=20.0,
        map_n_train=3,
        map_n_holdout=2,
        map_res_m=20.0,
        map_bandwidth_m=20.0,
        hyb_enabled=True,
        hyb_label_source="tdoa",
        hyb_soft_anchor=True,
        map_nll_whiten=True,
        hyb_tdoa_tau_s=tau,
    )
    runs = [Run("honest", AttackConfig(), 2, 20), Run("attack", AttackConfig(kind="follower", sep_m=50.0), 2, 30)]
    legacy = simulate(cfg, runs, n_env=2, seed=41)
    enabled = simulate(cfg.replace(timing_gls_enabled=True), runs, n_env=2, seed=41)
    for run in runs:
        assert set(enabled[run.name]) == set(legacy[run.name]) | {"tdoa_gls_15", "tdoa_gls_50", "tdoa_gls_150"}
        for name, expected in legacy[run.name].items():
            assert enabled[run.name][name].tobytes() == expected.tobytes(), (run.name, name)
        for radius in (15, 50, 150):
            scores = enabled[run.name][f"tdoa_gls_{radius}"]
            assert scores.shape == (2, 4)
            assert np.isfinite(scores).all()
