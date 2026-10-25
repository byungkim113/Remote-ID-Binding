import numpy as np

from ridbind.trajectories.paths import lawnmower_waypoints, waypoint_path


def test_constant_speed_along_loop():
    wp = np.array([[0, 0, 50], [100, 0, 50], [100, 100, 50]], float)
    tr = waypoint_path(wp, speed=10.0, dt=0.1, duration=20.0)
    step = np.linalg.norm(np.diff(tr.pos, axis=0), axis=1)
    # Corners cut slightly short; straight segments move exactly speed * dt.
    assert np.isclose(np.median(step), 1.0)
    assert np.all(step <= 1.0 + 1e-9)


def test_heading_east():
    wp = np.array([[0, 0, 50], [500, 0, 50]], float)
    tr = waypoint_path(wp, speed=10.0, dt=0.1, duration=10.0)
    assert np.allclose(tr.heading([1.0, 5.0]), 0.0, atol=1e-6)


def test_lawnmower_alternates():
    w = lawnmower_waypoints(1000.0, 100.0, 60.0)
    assert w.shape[1] == 3 and np.all(w[:, 2] == 60.0)
    assert w[0, 0] < w[1, 0] and w[2, 0] > w[3, 0]
