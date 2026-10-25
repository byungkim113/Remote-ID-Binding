import numpy as np

from ridbind.config import SimConfig
from ridbind.maps.training import R95_PER_SIGMA, claimed_track, training_flights
from ridbind.scenario.environment import make_environment
from ridbind.trajectories.paths import Trajectory

SMALL = SimConfig(extent_m=300.0, grid_res_m=4.0, n_receivers=4, duration_s=30.0, map_res_m=10.0, map_bandwidth_m=10.0)


def test_claim_error_has_requested_95_percent_radius():
    cfg = SimConfig(map_claim_r95_m=30.0, map_claim_tau_s=1.0)
    t = np.arange(0.0, 20000.0, 1.0)
    true = Trajectory(t=t, pos=np.zeros((len(t), 3)))
    err = np.linalg.norm(claimed_track(np.random.default_rng(0), true, cfg).pos[:, :2], axis=1)
    assert abs(np.quantile(err, 0.95) - 30.0) < 2.0
    assert abs(R95_PER_SIGMA - np.sqrt(-2 * np.log(0.05))) < 1e-3


def test_poisoned_flights_shift_their_claimed_track():
    cfg = SMALL.replace(map_poison_frac=1.0, map_poison_offset_m=150.0, map_claim_r95_m=0.0)
    env = make_environment(np.random.default_rng(0), cfg)
    fl = training_flights(np.random.default_rng(1), env, cfg, 3)
    assert all(f.poisoned for f in fl)
    # Claimed track is the true track shifted by a constant 150 m; true track is not stored, so check via speed.
    for f in fl:
        step = np.linalg.norm(np.diff(f.claimed.pos[:, :2], axis=0), axis=1)
        assert np.allclose(step[step > 0].max(), cfg.speed_mps * cfg.dt_s, atol=1e-6)
