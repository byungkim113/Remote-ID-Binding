"""Trial generation shared by all experiments."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np

from ridbind.channel.antenna import random_pattern
from ridbind.channel.simulate import observe
from ridbind.config import AttackConfig, SimConfig
from ridbind.detectors.binning import pairwise_diffs
from ridbind.detectors.localize import Localizer, track_distance_series
from ridbind.detectors.statistics import consistency_series, oracle_series, window_stat
from ridbind.scenario.environment import Environment, make_environment
from ridbind.trajectories.attacks import module_trajectory
from ridbind.trajectories.paths import random_waypoints, waypoint_path

DETECTORS = ("proposed", "baseline", "oracle")


@dataclass(frozen=True)
class Run:
    """A batch of trials under one hypothesis. `stream` keeps its random draws distinct."""

    name: str
    attack: AttackConfig
    n_trials: int
    stream: int


def run_trial(rng, env: Environment, cfg: SimConfig, attack: AttackConfig, localizer: Localizer) -> dict:
    """Per-bin series for each detector from one simulated flight."""
    wps = random_waypoints(rng, cfg.extent_m, cfg.n_waypoints, cfg.altitude_m)
    drone = waypoint_path(wps, cfg.speed_mps, cfg.dt_s, cfg.duration_s)
    module = module_trajectory(rng, drone, attack, cfg)
    obs_a = observe(rng, env, cfg, drone, "A", random_pattern(rng, cfg.antenna_sigma_db))
    obs_m = observe(rng, env, cfg, module, "M", random_pattern(rng, cfg.antenna_sigma_db), attack.ptx_jitter_db)
    d_m = pairwise_diffs(obs_m, cfg.bin_s, cfg.duration_s)
    d_a = pairwise_diffs(obs_a, cfg.bin_s, cfg.duration_s)
    return {
        "proposed": consistency_series(d_m, d_a),
        "baseline": track_distance_series(localizer.locate(d_m), localizer.locate(d_a)),
        "oracle": oracle_series(env, cfg, drone, d_m),
    }


def _split(n: int, parts: int) -> np.ndarray:
    out = np.full(parts, n // parts)
    out[: n % parts] += 1
    return out


def trial_envs(n_trials: int, n_env: int) -> np.ndarray:
    """Environment index of each trial, in the order `simulate` returns them."""
    return np.repeat(np.arange(n_env), _split(n_trials, n_env))


def _env_job(args):
    cfg, runs, seed, env_idx, n_env = args
    env_rng = np.random.default_rng(np.random.SeedSequence([seed, env_idx]))
    env = make_environment(env_rng, cfg)
    rx_known = env.rx.copy()
    if cfg.rx_pos_error_m > 0:
        # The localizer only knows the surveyed receiver positions.
        rx_known[:, :2] += env_rng.normal(0, cfg.rx_pos_error_m, size=(len(env.rx), 2))
    loc = Localizer(rx_known, cfg, cfg.altitude_m)
    result = {}
    for run in runs:
        n = int(_split(run.n_trials, n_env)[env_idx])
        rng = np.random.default_rng(np.random.SeedSequence([seed, env_idx, run.stream]))
        out = [run_trial(rng, env, cfg, run.attack, loc) for _ in range(n)]
        n_bins = int(np.ceil(cfg.duration_s / cfg.bin_s))
        result[run.name] = {
            d: np.stack([o[d] for o in out]) if out else np.empty((0, n_bins)) for d in DETECTORS
        }
    return result


def simulate(cfg: SimConfig, runs: list[Run], n_env: int, seed: int, workers: int = 1) -> dict:
    """{run name: {detector: (n_trials, n_bins) series}}.

    Each environment is built once and shared by every run, so hypotheses are
    compared on the same receiver layouts and radio maps.
    """
    jobs = [(cfg, runs, seed, e, n_env) for e in range(n_env)]
    if workers > 1:
        with ProcessPoolExecutor(workers) as ex:
            parts = list(ex.map(_env_job, jobs))
    else:
        parts = [_env_job(j) for j in jobs]
    return {
        r.name: {d: np.concatenate([p[r.name][d] for p in parts]) for d in DETECTORS} for r in runs
    }


def window_stats(series: np.ndarray, cfg: SimConfig, windows_s) -> np.ndarray:
    """(n_trials, n_windows) mean of each series over the first T seconds."""
    return np.array([[window_stat(s, cfg, w) for w in windows_s] for s in series]).reshape(len(series), len(windows_s))
