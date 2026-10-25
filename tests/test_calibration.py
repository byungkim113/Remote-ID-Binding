import numpy as np
import pytest

from ridbind.detectors.calibration import InsufficientNullError, alarm_rate, threshold, wilson_interval


def test_threshold_and_alarm_rate():
    null = np.arange(1000, dtype=float)
    thr = threshold(null, 0.01, n_min=1000)
    assert alarm_rate(null, thr) == pytest.approx(0.009, abs=0.002)
    assert alarm_rate(np.array([np.nan, 1e9]), thr) == 0.5  # NaN never alarms


def test_threshold_requires_enough_null_samples():
    with pytest.raises(InsufficientNullError):
        threshold(np.zeros(10), 0.01, n_min=2000)


def test_wilson_interval():
    lo, hi = wilson_interval(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-3) and hi == pytest.approx(0.7634, abs=1e-3)


def test_cluster_bootstrap_contains_target_for_iid_data():
    from ridbind.detectors.calibration import bootstrap_rate_interval

    rng = np.random.default_rng(0)
    cal, test = rng.normal(size=4000), rng.normal(size=4000)
    env = np.arange(4000) // 10
    lo, hi = bootstrap_rate_interval(cal, env, test, env, 0.01, paired=False, n_boot=400, seed=1)
    assert lo < 0.01 < hi and hi - lo < 0.02


def test_cluster_bootstrap_is_wider_when_environments_shift_the_statistic():
    from ridbind.detectors.calibration import bootstrap_rate_interval

    rng = np.random.default_rng(0)
    env = np.arange(4000) // 40
    offsets = rng.normal(0, 1.0, size=100)
    cal = rng.normal(size=4000) + offsets[env]
    test = rng.normal(size=4000) + rng.normal(0, 1.0, size=100)[env]
    lo_c, hi_c = bootstrap_rate_interval(cal, env, test, env, 0.01, paired=False, n_boot=400, seed=1)
    k = int(np.mean(test > np.quantile(cal, 0.99, method="higher")) * 4000)
    lo_w, hi_w = wilson_interval(k, 4000)
    assert hi_c - lo_c > 1.5 * (hi_w - lo_w)


def test_cluster_bootstrap_paired_requires_test_envs_within_calibration_envs():
    from ridbind.detectors.calibration import bootstrap_rate_interval

    env = np.arange(100) // 10
    with pytest.raises(ValueError, match="paired"):
        bootstrap_rate_interval(np.zeros(100), env, np.zeros(50), np.arange(50) // 5 + 20, 0.1, paired=True, n_boot=10)
    # Attack runs may cover only some environments (fewer trials than environments).
    lo, hi = bootstrap_rate_interval(np.arange(100.0), env, np.full(3, 1e9), np.array([0, 1, 2]), 0.1, paired=True, n_boot=50)
    assert lo == hi == 1.0


def test_clopper_pearson_interval():
    from ridbind.detectors.calibration import clopper_pearson

    lo, hi = clopper_pearson(0, 300)
    assert lo == 0.0 and abs(hi - 0.01222) < 2e-4  # 1 - 0.025**(1/300)
    lo, hi = clopper_pearson(3, 300)
    assert lo < 0.01 < hi


def test_rates_interval_never_narrower_than_exact_binomial():
    from ridbind.config import SimConfig
    from ridbind.experiments.common import rates, thresholds

    cfg = SimConfig(bin_s=1.0, duration_s=10.0)
    rng = np.random.default_rng(0)
    null = {"proposed": rng.normal(size=(400, 10))}
    alt = {"proposed": rng.normal(-5.0, 1.0, size=(300, 10))}  # never alarms
    thr = thresholds(null, cfg, [10], 0.05, n_min=400)
    r = rates(alt, cfg, [10], thr, null_series=null, env_null=np.arange(400) // 10, env_test=np.arange(300) % 40, paired=True, p_fa=0.05)["proposed"][0]
    assert r["rate"] == 0.0 and r["ci"][1] > 0.01  # not the degenerate [0, 0]
