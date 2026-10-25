import numpy as np

from ridbind.channel.antenna import random_pattern
from ridbind.channel.simulate import Observations, observe
from ridbind.config import SimConfig
from ridbind.detectors.binning import pairwise_diffs
from ridbind.detectors.statistics import consistency_series, window_stat
from ridbind.scenario.environment import make_environment
from ridbind.trajectories.paths import waypoint_path


def test_pairwise_diffs_by_hand():
    obs = Observations(
        packet=np.array([0, 0, 0, 1, 1]),
        t=np.array([0.2, 0.2, 0.2, 1.5, 1.5]),
        rx=np.array([0, 1, 2, 0, 2]),
        rssi=np.array([-50.0, -60.0, -70.0, -55.0, -65.0]),
        n_rx=3,
    )
    d = pairwise_diffs(obs, bin_s=1.0, duration_s=2.0)
    # pairs (0,1), (0,2), (1,2)
    assert np.allclose(d[0], [10.0, 20.0, 10.0])
    assert np.isnan(d[1, 0]) and d[1, 1] == 10.0 and np.isnan(d[1, 2])


def _sim_obs(seed, ptx_jitter_db):
    cfg = SimConfig()
    rng = np.random.default_rng(seed)
    env = make_environment(np.random.default_rng(99), cfg)
    tr = waypoint_path(np.array([[200, 200, 60], [600, 300, 60]], float), 10.0, 0.1, cfg.duration_s)
    return cfg, observe(rng, env, cfg, tr, "M", random_pattern(np.random.default_rng(5), 2.0), ptx_jitter_db)


def test_statistic_invariant_to_per_packet_power_offsets():
    cfg, obs = _sim_obs(0, 0.0)
    offsets = np.random.default_rng(1).normal(0, 6.0, size=obs.packet.max() + 1)
    shifted = Observations(obs.packet, obs.t, obs.rx, obs.rssi + offsets[obs.packet], obs.n_rx)
    d0 = pairwise_diffs(obs, cfg.bin_s, cfg.duration_s)
    d1 = pairwise_diffs(shifted, cfg.bin_s, cfg.duration_s)
    ref = d0 + 1.0
    assert np.allclose(consistency_series(d0, ref), consistency_series(d1, ref), equal_nan=True)


def test_consistency_zero_for_identical_inputs():
    _, obs = _sim_obs(0, 0.0)
    d = pairwise_diffs(obs, 1.0, 60.0)
    s = consistency_series(d, d)
    assert np.nanmax(s) == 0.0


def test_window_stat_ignores_missing_bins():
    cfg = SimConfig(bin_s=1.0)
    s = np.array([1.0, np.nan, 3.0, 100.0])
    assert window_stat(s, cfg, 3.0) == 2.0
    assert np.isnan(window_stat(np.array([np.nan, np.nan]), cfg, 2.0))
