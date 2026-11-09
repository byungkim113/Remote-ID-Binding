"""Paired, environment-cluster analysis of archived fixed-window scores."""
from __future__ import annotations

import numpy as np

from ridbind.detectors.calibration import clopper_pearson
from ridbind.experiments.binding_radius import binding_radius


def _finite(value):
    return float(value) if np.isfinite(value) else None


def _interval(values):
    # An order statistic remains defined when a radius is infinite.
    return np.quantile(values, [.025, .975], axis=0, method="inverted_cdf")


def _groups(ids):
    return {key: np.flatnonzero(ids == key) for key in np.unique(ids)}


def _indices(groups, draw):
    pieces = [groups[key] for key in draw if key in groups]
    return np.concatenate(pieces) if pieces else np.empty(0, dtype=int)


def summarize_condition(cal, cal_env, test_by_sep, test_env_by_sep, detector_names,
                        windows, p_fa, target_pd, n_boot, seed):
    """Resample sites jointly across methods and independently across the two pools.

    Scores have shape (trials, detectors, windows). Separation zero is a separate
    honest-test population, never the data used to set the threshold. Intervals
    are approximate and pointwise. The binomial floor prevents degenerate rate
    endpoints; it does not establish exact coverage for clustered observations.
    """
    cal = np.asarray(cal, dtype=float)
    cal_env = np.asarray(cal_env)
    seps = sorted(test_by_sep)
    if (not seps or seps[0] != 0 or any(not np.isfinite(s) or s < 0 for s in seps)
            or set(test_env_by_sep) != set(seps)):
        raise ValueError("test scores require separation zero and matching environment arrays")
    if (not isinstance(n_boot, int) or n_boot < 2 or not 0 < p_fa < 1
            or not 0 < target_pd < 1 or len(set(detector_names)) != len(detector_names)):
        raise ValueError("invalid bootstrap count, probability, or detector names")
    shape = (len(detector_names), len(windows))
    tests = {s: np.asarray(test_by_sep[s], float) for s in seps}
    ids = {s: np.asarray(test_env_by_sep[s]) for s in seps}
    for scores, env in [(cal, cal_env)] + [(tests[s], ids[s]) for s in seps]:
        if (scores.ndim != 3 or scores.shape[1:] != shape or len(scores) == 0
                or env.shape != (len(scores),) or not np.isfinite(scores).all()):
            raise ValueError("scores must be finite (trials, detectors, windows) with matching environment IDs")
    thresholds = np.quantile(cal, 1 - p_fa, axis=0, method="higher")
    observed = np.stack([(tests[s] > thresholds).mean(axis=0) for s in seps], axis=-1)
    cg = _groups(cal_env)
    tg = {s: _groups(ids[s]) for s in seps}
    cal_ids = np.array(list(cg))
    test_ids = np.unique(np.concatenate(list(ids.values())))
    rng = np.random.default_rng(seed)
    boot = []
    attempts = 0
    while len(boot) < n_boot:
        attempts += 1
        if attempts > 20 * n_boot:
            raise ValueError("too few overlapping test environments for joint curve bootstrap")
        ci = _indices(cg, rng.choice(cal_ids, len(cal_ids)))
        draw = rng.choice(test_ids, len(test_ids))
        ti = {s: _indices(tg[s], draw) for s in seps}
        if any(len(i) == 0 for i in ti.values()):
            continue
        thr = np.quantile(cal[ci], 1 - p_fa, axis=0, method="higher")
        boot.append(np.stack([(tests[s][ti[s]] > thr).mean(axis=0) for s in seps], axis=-1))
    boot = np.stack(boot)
    lower, upper = _interval(boot)
    for d in range(shape[0]):
        for w in range(shape[1]):
            for j, s in enumerate(seps):
                n = len(tests[s])
                lo, hi = clopper_pearson(int(round(observed[d, w, j] * n)), n)
                lower[d, w, j] = min(lower[d, w, j], lo)
                upper[d, w, j] = max(upper[d, w, j], hi)
    radii = np.array([[binding_radius(seps, observed[d, w], target_pd)
                       for w in range(shape[1])] for d in range(shape[0])])
    boot_radii = np.array([[[binding_radius(seps, sample[d, w], target_pd)
                            for w in range(shape[1])] for d in range(shape[0])] for sample in boot])
    rlo, rhi = _interval(boot_radii)
    detectors = {}
    for d, name in enumerate(detector_names):
        rows = []
        for w, window in enumerate(windows):
            rows.append({
                "window_s": float(window), "threshold": float(thresholds[d, w]),
                "pd": observed[d, w].tolist(), "pd_ci_lo": lower[d, w].tolist(),
                "pd_ci_hi": upper[d, w].tolist(), "n": [len(tests[s]) for s in seps],
                "radius_m": _finite(radii[d, w]),
                "radius_status": "finite" if np.isfinite(radii[d, w]) else "target_not_reached",
                "radius_ci_m": [_finite(rlo[d, w]), _finite(rhi[d, w])],
                "bootstrap_target_reached_fraction": float(np.isfinite(boot_radii[:, d, w]).mean()),
                "false_alarm_control": bool(upper[d, w, 0] <= .02),
            })
        detectors[name] = {"windows": rows}
    comparisons = []
    for d, name in enumerate(detector_names):
        baseline = name.replace("fused_", "tdoa_gls_", 1)
        if not name.startswith("fused_") or baseline not in detector_names:
            continue
        b = detector_names.index(baseline)
        for w, window in enumerate(windows):
            f, g = boot_radii[:, d, w], boot_radii[:, b, w]
            identified = np.isfinite(f) & np.isfinite(g)
            point_identified = np.isfinite(radii[[d, b], w]).all()
            # Conditioning on only finite replicates would hide failed crossings.
            # Report the whole difference interval as unidentified if any replicate
            # is censored, rather than erasing the sign of an infinite endpoint.
            diff_ci = [_finite(v) for v in _interval(f - g)] if identified.all() else None
            comparisons.append({
                "fused": name, "baseline": baseline, "window_s": float(window),
                "radius_difference_m": float(radii[d, w] - radii[b, w]) if point_identified else None,
                "radius_difference_ci_m": diff_ci,
                "identified_bootstrap_fraction": float(identified.mean()),
                "both_false_alarm_bounds_at_most_002": bool(upper[d, w, 0] <= .02 and upper[b, w, 0] <= .02),
                "fused_advantage_supported": bool(point_identified and diff_ci is not None
                    and diff_ci[1] is not None and diff_ci[1] < 0
                    and upper[d, w, 0] <= .02 and upper[b, w, 0] <= .02),
            })
    return {
        "interval_method": "approximate pointwise 95% environment-cluster percentile bootstrap; rate intervals include a binomial floor",
        "radius_interval_method": "percentiles of bootstrap first-crossing radii, including non-crossings",
        "null_convention": "null radius/endpoint means above tested grid; null difference interval means an unidentified paired difference",
        "n_boot": n_boot, "bootstrap_seed": seed, "seps_m": [float(s) for s in seps],
        "windows_s": list(windows), "p_fa_target": p_fa, "target_pd": target_pd,
        "false_alarm_upper_limit": .02, "detectors": detectors, "comparisons": comparisons,
    }
