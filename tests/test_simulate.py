import numpy as np

from ridbind.channel.antenna import random_pattern
from ridbind.channel.simulate import emission_times, mean_received_db, observe
from ridbind.config import SimConfig
from ridbind.scenario.environment import make_environment
from ridbind.trajectories.paths import waypoint_path


def test_emission_rate():
    t = emission_times(np.random.default_rng(0), 3.0, 60.0)
    assert 178 <= len(t) <= 181 and np.all(np.diff(t) > 0)


def test_antenna_pattern_std():
    rng = np.random.default_rng(0)
    az = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    stds = [random_pattern(rng, 2.0).gain_db(az).std() for _ in range(500)]
    assert abs(np.sqrt(np.mean(np.square(stds))) - 2.0) < 0.15


def test_noiseless_observation_matches_mean_level():
    # Altitude 150 m forces LOS; a huge K-factor removes fading.
    cfg = SimConfig(altitude_m=150.0, antenna_sigma_db=0.0, rician_k_db=80.0, meas_sigma_db=0.0, sensitivity_dbm=-200.0)
    rng = np.random.default_rng(0)
    env = make_environment(rng, cfg)
    tr = waypoint_path(np.array([[200, 200, 150], [600, 200, 150]], float), 10.0, 0.1, cfg.duration_s)
    obs = observe(rng, env, cfg, tr, "M", random_pattern(rng, 0.0))
    level, los = mean_received_db(env, cfg, tr.at(obs.t), "M")
    assert los.all()
    expect = np.round(cfg.ptx_m_dbm + level[np.arange(len(obs.t)), obs.rx])
    assert np.all(np.abs(obs.rssi - expect) <= 1.0)


def test_sensitivity_drops_packets():
    cfg = SimConfig(sensitivity_dbm=-60.0)
    rng = np.random.default_rng(0)
    env = make_environment(rng, cfg)
    tr = waypoint_path(np.array([[200, 200, 60], [600, 200, 60]], float), 10.0, 0.1, cfg.duration_s)
    obs = observe(rng, env, cfg, tr, "M", random_pattern(rng, 2.0))
    assert np.all(obs.rssi >= -60.0)
    assert np.all(obs.rssi == np.round(obs.rssi))
