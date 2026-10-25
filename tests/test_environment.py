import numpy as np

from ridbind.config import SimConfig
from ridbind.scenario.environment import make_environment, receiver_positions, shadow_values


def test_ring_layout_radius_and_height():
    cfg = SimConfig(receiver_layout="ring", n_receivers=6)
    rx = receiver_positions(np.random.default_rng(0), cfg)
    r = np.linalg.norm(rx[:, :2] - cfg.extent_m / 2, axis=1)
    assert np.allclose(r, 0.4 * cfg.extent_m) and np.all(rx[:, 2] == cfg.receiver_height_m)


def test_environment_has_one_field_per_receiver_and_band():
    cfg = SimConfig(extent_m=200.0, grid_res_m=4.0, n_receivers=3)
    env = make_environment(np.random.default_rng(0), cfg)
    assert len(env.shadow_m) == len(env.shadow_w) == len(env.los_u) == 3
    u = env.los_u[0].values
    assert u.min() >= 0.0 and u.max() <= 1.0


def test_band_a_correlation_follows_link_state():
    cfg = SimConfig(extent_m=400.0, grid_res_m=4.0, n_receivers=4, rho_los=0.2, rho_nlos=0.8)
    env = make_environment(np.random.default_rng(0), cfg)
    xy = np.random.default_rng(1).uniform(0, 400, size=(4000, 2))
    for los, rho in ((np.ones(4000, bool), 0.2), (np.zeros(4000, bool), 0.8)):
        r = np.mean([np.corrcoef(shadow_values(env, cfg, j, xy, "M", los), shadow_values(env, cfg, j, xy, "A", los))[0, 1] for j in range(4)])
        assert abs(r - rho) < 0.1, (rho, r)
