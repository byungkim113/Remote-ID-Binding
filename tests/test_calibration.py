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
