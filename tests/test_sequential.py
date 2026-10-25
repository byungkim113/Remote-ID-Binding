import math

import numpy as np

from ridbind.experiments.sequential import cusum_paths, first_alarm_s


def test_cusum_accumulates_and_holds_through_missing_bins():
    s = cusum_paths(np.array([[1.5, np.nan, 1.5, -10.0]]), mu0=0.0, sd0=1.0, drift=0.5)
    assert np.allclose(s[0], [1.0, 1.0, 2.0, 0.0])
    assert first_alarm_s(s, h=1.5, bin_s=1.0)[0] == 3.0
    assert first_alarm_s(s, h=5.0, bin_s=1.0)[0] == math.inf
