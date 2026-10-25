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


def test_tdoa_fixes_have_requested_radius_and_vary_independently_per_bin():
    from ridbind.maps.training import tdoa_track

    t = np.arange(0.0, 4000.0, 0.1)
    true = Trajectory(t=t, pos=np.zeros((len(t), 3)))
    fix = tdoa_track(np.random.default_rng(0), true, r95=10.0, bin_s=1.0)
    per_bin = fix.pos[::10, :2]  # one sample per 1 s bin
    err = np.linalg.norm(per_bin, axis=1)
    assert abs(np.quantile(err, 0.95) - 10.0) < 0.6
    assert abs(np.corrcoef(per_bin[:-1, 0], per_bin[1:, 0])[0, 1]) < 0.05
    assert np.allclose(fix.pos[0:10], fix.pos[0])  # constant within a bin


def test_tdoa_labels_cannot_be_poisoned_by_false_claims():
    cfg = SMALL.replace(hyb_label_source="tdoa", hyb_track_r95_m=5.0, map_poison_frac=1.0, map_poison_offset_m=500.0)
    env = make_environment(np.random.default_rng(0), cfg)
    fl = training_flights(np.random.default_rng(1), env, cfg, 3)
    assert not any(f.poisoned for f in fl)
    for f in fl:
        # Labels stay within the domain; a 500 m claim shift would push them far outside it.
        assert np.all(np.abs(f.claimed.pos[:, :2] - cfg.extent_m / 2) < cfg.extent_m)


def test_fix_errors_white_or_ar1():
    from ridbind.maps.training import fix_errors

    rng = np.random.default_rng(0)
    white = fix_errors(rng, 20000, std=5.0, tau_s=0.0, step_s=1.0)
    corr = fix_errors(rng, 20000, std=5.0, tau_s=5.0, step_s=1.0)
    lag1 = lambda e: np.corrcoef(e[:-1, 0], e[1:, 0])[0, 1]  # noqa: E731
    assert abs(lag1(white)) < 0.03
    assert abs(lag1(corr) - np.exp(-1 / 5.0)) < 0.03
    assert abs(corr.std() - 5.0) < 0.3 and abs(white.std() - 5.0) < 0.2
