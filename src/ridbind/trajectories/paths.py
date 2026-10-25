"""Drone flight paths."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Trajectory:
    t: np.ndarray  # (N,)
    pos: np.ndarray  # (N, 3)

    def at(self, times) -> np.ndarray:
        times = np.asarray(times, dtype=float)
        return np.column_stack([np.interp(times, self.t, self.pos[:, i]) for i in range(3)])

    def heading(self, times) -> np.ndarray:
        """Horizontal heading (rad) from the local velocity."""
        vel = np.gradient(self.pos[:, :2], self.t, axis=0)
        hd = np.unwrap(np.arctan2(vel[:, 1], vel[:, 0]))
        return np.interp(np.asarray(times, dtype=float), self.t, hd)


def waypoint_path(waypoints: np.ndarray, speed: float, dt: float, duration: float) -> Trajectory:
    """Constant-speed flight around the closed loop of waypoints."""
    wp = np.vstack([waypoints, waypoints[:1]])
    seg = np.linalg.norm(np.diff(wp, axis=0), axis=1)
    s_knots = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.arange(0.0, duration + dt / 2, dt)
    s = np.mod(speed * t, s_knots[-1])
    pos = np.column_stack([np.interp(s, s_knots, wp[:, i]) for i in range(3)])
    return Trajectory(t=t, pos=pos)


def random_waypoints(rng, extent: float, n: int, altitude: float, margin: float = 0.15) -> np.ndarray:
    xy = rng.uniform(margin * extent, (1 - margin) * extent, size=(n, 2))
    return np.column_stack([xy, np.full(n, altitude)])


def lawnmower_waypoints(extent: float, spacing: float, altitude: float, margin: float = 0.15) -> np.ndarray:
    lo, hi = margin * extent, (1 - margin) * extent
    pts = []
    for i, y in enumerate(np.arange(lo, hi + 1e-9, spacing)):
        xs = (lo, hi) if i % 2 == 0 else (hi, lo)
        pts += [(xs[0], y, altitude), (xs[1], y, altitude)]
    return np.array(pts)
