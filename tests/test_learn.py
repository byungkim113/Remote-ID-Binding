import numpy as np

from ridbind.channel.simulate import mean_received_db
from ridbind.config import SimConfig
from ridbind.maps.learn import grid_axis, learn_maps
from ridbind.maps.training import training_flights
from ridbind.scenario.environment import make_environment

SMALL = SimConfig(extent_m=300.0, grid_res_m=4.0, n_receivers=4, duration_s=30.0, map_res_m=10.0, map_bandwidth_m=10.0)


def _centered_rmse(cfg, seed=0, n=150):
    env = make_environment(np.random.default_rng(seed), cfg)
    rng = np.random.default_rng(seed + 1)
    maps = learn_maps(training_flights(rng, env, cfg, n), training_flights(rng, env, cfg.replace(map_poison_frac=0.0), 10), cfg, env.rx)
    ax = grid_axis(cfg)
    gx, gy = np.meshgrid(ax, ax, indexing="ij")
    xy = np.column_stack([gx.ravel(), gy.ravel()])
    inner = np.all((xy > 60) & (xy < cfg.extent_m - 60), axis=1)
    truth, _ = mean_received_db(env, cfg, np.column_stack([xy, np.full(len(xy), cfg.altitude_m)]), "A")
    lm = maps["A"].mean.reshape(cfg.n_receivers, -1).T
    c = lambda x: x - x.mean(axis=1, keepdims=True)  # noqa: E731
    return float(np.sqrt(np.mean((c(lm) - c(truth))[inner] ** 2)))


def test_learned_map_recovers_noiseless_field():
    quiet = SMALL.replace(
        antenna_sigma_db=0.0, rician_k_db=80.0, meas_sigma_db=0.0, sensitivity_dbm=-200.0,
        map_ptx_spread_db=0.0, map_claim_r95_m=0.0, map_alt_jitter_m=0.0, altitude_m=150.0,
    )
    assert _centered_rmse(quiet) < 1.0


def test_robust_trimming_limits_poisoning_damage():
    poisoned = SMALL.replace(map_poison_frac=0.2, map_poison_offset_m=150.0, map_claim_r95_m=0.0)
    assert _centered_rmse(poisoned) < _centered_rmse(poisoned.replace(map_robust=False))
