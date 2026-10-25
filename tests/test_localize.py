import numpy as np

from ridbind.channel import pathloss
from ridbind.config import SimConfig
from ridbind.detectors.binning import receiver_pairs
from ridbind.detectors.localize import Localizer


def test_localizer_recovers_noiseless_position():
    cfg = SimConfig(localizer_res_m=10.0)
    rx = np.array([[100, 100, 25], [700, 120, 25], [400, 700, 25], [650, 650, 25], [150, 600, 25]], float)
    loc = Localizer(rx, cfg, 60.0)
    true = np.array([430.0, 270.0])
    d3d = np.sqrt(np.sum((true - rx[:, :2]) ** 2, axis=1) + (60.0 - rx[:, 2]) ** 2)
    level = -pathloss.pl_los(d3d, 2.44)
    i, j = receiver_pairs(len(rx))
    est = loc.locate((level[i] - level[j])[None, :])
    assert np.allclose(est[0], true)
