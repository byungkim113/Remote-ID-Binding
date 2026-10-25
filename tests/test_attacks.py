import numpy as np

from ridbind.config import AttackConfig, SimConfig
from ridbind.trajectories.attacks import module_trajectory
from ridbind.trajectories.paths import waypoint_path

CFG = SimConfig()
DRONE = waypoint_path(np.array([[100, 100, 60], [600, 100, 60], [600, 600, 60]], float), 10.0, 0.1, 60.0)


def test_bound_module_is_at_mount_offset():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(), CFG)
    assert np.allclose(np.linalg.norm(m.pos - DRONE.pos, axis=1), CFG.mount_offset_m)


def test_follower_separation():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(kind="follower", sep_m=25.0), CFG)
    assert np.allclose(np.linalg.norm(m.pos - DRONE.pos, axis=1), 25.0)


def test_follower_lag():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(kind="follower", lag_s=2.0), CFG)
    i = np.searchsorted(DRONE.t, 30.0)
    j = np.searchsorted(DRONE.t, 28.0)
    assert np.allclose(m.pos[i], DRONE.pos[j])


def test_ground_static():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(kind="ground_static"), CFG)
    assert np.allclose(m.pos, m.pos[0]) and m.pos[0, 2] == 1.5


def test_jitter_has_requested_scale():
    m = module_trajectory(np.random.default_rng(0), DRONE, AttackConfig(kind="follower", jitter_m=3.0), CFG)
    dev = (m.pos - DRONE.pos)[:, :2]
    assert 1.5 < dev.std() < 4.5
