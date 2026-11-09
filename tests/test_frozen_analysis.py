import importlib
import importlib.util
import json

import numpy as np
import pytest


def api():
    name = "ridbind.experiments.frozen_analysis"
    assert importlib.util.find_spec(name) is not None, "paired frozen analysis is missing"
    return importlib.import_module(name)


def fixture_scores():
    cal = np.repeat(np.linspace(0, 1, 100)[:, None, None], 2, axis=1)
    env = np.repeat(np.arange(10), 10)
    tests = {0.: np.zeros((100, 2, 1)), 10.: np.full((100, 2, 1), 2.)}
    return cal, env, tests, {s: env for s in tests}


def summarize(cal, env, tests, test_env, **changes):
    args = dict(detector_names=["fused_50", "tdoa_gls_50"], windows=[30], p_fa=.1,
                target_pd=.9, n_boot=100, seed=71)
    args.update(changes)
    return api().summarize_condition(cal, env, tests, test_env, **args)


def test_identical_detectors_have_zero_paired_radius_difference():
    summary = summarize(*fixture_scores())
    comparison = summary["comparisons"][0]
    assert comparison["radius_difference_m"] == 0
    assert comparison["radius_difference_ci_m"] == [0, 0]
    assert comparison["identified_bootstrap_fraction"] == 1
    row = summary["detectors"]["fused_50"]["windows"][0]
    assert row["radius_m"] == pytest.approx(9)
    assert row["pd_ci_hi"][0] > 0
    assert row["pd_ci_lo"][1] < 1


def test_paired_difference_preserves_sign_of_known_advantage():
    cal, env, tests, te = fixture_scores()
    tests[10.][:, 1, :] = 0
    tests[20.] = np.full((100, 2, 1), 2.)
    te[20.] = env
    result = summarize(cal, env, tests, te)
    ci = result["comparisons"][0]["radius_difference_ci_m"]
    assert ci[1] < 0
    assert result["comparisons"][0]["radius_difference_m"] < 0


def test_undetected_target_is_unbounded_and_difference_unidentified():
    cal, env, tests, te = fixture_scores()
    tests[10.][:] = 0
    result = summarize(cal, env, tests, te)
    row = result["detectors"]["fused_50"]["windows"][0]
    assert row["radius_m"] is None
    assert row["radius_status"] == "target_not_reached"
    assert row["radius_ci_m"] == [None, None]
    assert result["comparisons"][0]["radius_difference_ci_m"] is None
    assert result["comparisons"][0]["identified_bootstrap_fraction"] == 0
    json.dumps(result, allow_nan=False)


def test_analysis_is_reproducible_with_separate_pool_ids():
    cal, env, tests, te = fixture_scores()
    shifted = {s: ids + 1000 for s, ids in te.items()}
    first = summarize(cal, env, tests, shifted)
    assert first == summarize(cal, env, tests, shifted)
    assert first == summarize(cal, env, tests, te)
    assert "pointwise" in first["interval_method"]
    assert "approximate" in first["interval_method"]


def test_invalid_score_shapes_and_bootstrap_counts_are_rejected():
    cal, env, tests, te = fixture_scores()
    with pytest.raises(ValueError):
        summarize(cal[:-1], env, tests, te)
    with pytest.raises(ValueError):
        summarize(cal, env, tests, te, n_boot=0)
    with pytest.raises(ValueError):
        summarize(cal, env, {10.: tests[10.]}, {10.: te[10.]})


def test_calibration_diagnostic_uses_upper_bound_not_target_containment():
    result = summarize(*fixture_scores())
    row = result["detectors"]["fused_50"]["windows"][0]
    assert row["false_alarm_control"] is False  # 0/100 does not certify a 2% bound.
    assert row["pd_ci_hi"][0] > .02


def test_threshold_is_reestimated_when_calibration_sites_are_resampled():
    env = np.repeat(np.arange(4), 3)
    cal = np.repeat((2. * env)[:, None, None], 2, axis=1)
    tests = {0.: np.zeros_like(cal), 10.: np.full_like(cal, 5.), 20.: np.full_like(cal, 7.)}
    result = summarize(cal, env, tests, {s: env + 100 for s in tests}, p_fa=.25, n_boot=200)
    row = result["detectors"]["fused_50"]["windows"][0]
    assert row["pd"][1] == 0  # Original 75th percentile is six.
    assert row["pd_ci_hi"][1] == 1  # Resampling calibration sites sometimes lowers it below five.
    assert row["radius_ci_m"][0] < row["radius_ci_m"][1]


def test_cluster_pairing_preserves_equal_methods_with_variable_curves():
    env = np.repeat(np.arange(4), 10)
    cal = np.repeat((2. * env)[:, None, None], 2, axis=1)
    near = np.repeat((7. - 2. * env)[:, None, None], 2, axis=1)
    tests = {0.: np.zeros_like(cal), 10.: near, 20.: np.full_like(cal, 7.)}
    result = summarize(cal, env, tests, {s: env + 100 for s in tests}, p_fa=.25, n_boot=200)
    row = result["detectors"]["fused_50"]["windows"][0]
    assert row["radius_ci_m"][0] < row["radius_ci_m"][1]
    assert result["comparisons"][0]["radius_difference_ci_m"] == [0, 0]


def test_non_crossing_replicates_are_retained_in_radius_interval():
    env = np.repeat(np.arange(4), 3)
    cal = np.repeat((2. * env)[:, None, None], 2, axis=1)
    tests = {0.: np.zeros_like(cal), 10.: np.full_like(cal, 5.)}
    result = summarize(cal, env, tests, {s: env + 100 for s in tests}, p_fa=.25, n_boot=200)
    row = result["detectors"]["fused_50"]["windows"][0]
    assert 0 < row["bootstrap_target_reached_fraction"] < 1
    assert row["radius_ci_m"][0] is not None and row["radius_ci_m"][1] is None


@pytest.mark.parametrize("crossing_detector", [0, 1])
def test_one_sided_non_crossing_is_explicitly_unidentified(crossing_detector):
    cal, env, tests, te = fixture_scores()
    tests[10.][:, 1 - crossing_detector] = 0
    result = summarize(cal, env, tests, te)
    assert result["comparisons"][0]["radius_difference_ci_m"] is None
