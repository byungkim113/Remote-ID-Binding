import numpy as np

from ridbind.config import SimConfig
from ridbind.detectors.joint import MapDetector, disk, path_min_costs
from ridbind.maps.learn import RadioMap


def _maps(k=4, n=12, res=10.0, seed=0):
    rng = np.random.default_rng(seed)
    out = {}
    for b in ("M", "A"):
        out[b] = RadioMap(band=b, res_m=res, mean=rng.normal(-80, 6, (k, n, n)), var=np.full((k, n, n), 0.5), sigma_d2=1.0)
    return out


def test_vectorized_nll_matches_per_bin_loop():
    maps = _maps()
    det = MapDetector(maps, SimConfig(map_res_m=10.0, track_vmax_mps=10.0))
    rng = np.random.default_rng(1)
    d = rng.normal(0, 5, (6, det.pred["M"].shape[1]))
    d[2, :3] = np.nan
    d[4] = np.nan
    got, npairs = det.nll(d, "M")
    for b in range(6):
        ok = ~np.isnan(d[b])
        v, e = det.var["M"][:, ok], d[b, ok] - det.pred["M"][:, ok]
        want = 0.5 * np.sum(e**2 / v + np.log(v), axis=1) if ok.any() else np.zeros(len(v))
        assert np.allclose(got[b], want)
        assert npairs[b] == ok.sum()


def test_path_min_costs_respects_speed_limit():
    n = 5
    nll = np.full((2, n * n), 10.0)
    nll[0, 0] = 0.0  # corner cell at t=0
    nll[1, n * n - 1] = 0.0  # opposite corner at t=1
    assert path_min_costs(nll, n, radius=1)[-1] == 10.0  # cannot jump across the grid
    assert path_min_costs(nll, n, radius=10)[-1] == 0.0


def test_joint_statistic_separates_known_tracks():
    # Noiseless: M and A at the true cells of their own maps.
    maps = _maps(k=6, n=15)
    for m in maps.values():
        m.var[:] = 1e-3
        m.sigma_d2 = 0.01
    det = MapDetector(maps, SimConfig(map_res_m=10.0, track_vmax_mps=10.0))
    km = maps["M"].mean.reshape(6, -1)
    ka = maps["A"].mean.reshape(6, -1)
    i, j = np.triu_indices(6, 1)
    path = [17, 18, 19, 20]
    far = [c + 9 for c in path]
    d_m = np.array([km[i, c] - km[j, c] for c in path])
    bound = det.series(d_m, np.array([ka[i, c] - ka[j, c] for c in path]), np.zeros((4, 2)))["joint"]
    apart = det.series(d_m, np.array([ka[i, c] - ka[j, c] for c in far]), np.zeros((4, 2)))["joint"]
    assert abs(bound.sum()) < 1e-6 and apart.sum() > 100.0


def _noiseless_det(r95=10.0):
    maps = _maps(k=6, n=15)
    for m in maps.values():
        m.var[:] = 1e-3
        m.sigma_d2 = 0.01
    det = MapDetector(maps, SimConfig(map_res_m=10.0, track_vmax_mps=10.0, hyb_track_r95_m=r95))
    km = maps["M"].mean.reshape(6, -1)
    i, j = np.triu_indices(6, 1)
    return det, km, i, j


def test_hybrid_near_zero_when_module_is_on_the_fixed_airframe_track():
    det, km, i, j = _noiseless_det()
    path = [17, 18, 19, 20]
    d_m = np.array([km[i, c] - km[j, c] for c in path])
    fixes = np.array([[(c // 15) * 10.0, (c % 15) * 10.0] for c in path])  # cell centres
    out = det.series(d_m, d_m * np.nan, np.zeros((4, 2)), airframe_fix_xy=fixes)
    assert abs(out["hybrid"].sum()) < 1e-6


def test_hybrid_large_when_module_is_outside_the_corridor():
    det, km, i, j = _noiseless_det(r95=10.0)
    path = [17, 18, 19, 20]
    far = [c + 9 for c in path]  # 90 m away; corridor radius is 10 + 10 = 20 m
    d_m = np.array([km[i, c] - km[j, c] for c in far])
    fixes = np.array([[(c // 15) * 10.0, (c % 15) * 10.0] for c in path])
    out = det.series(d_m, d_m * np.nan, np.zeros((4, 2)), airframe_fix_xy=fixes)
    assert out["hybrid"].sum() > 100.0


def test_no_hybrid_series_without_airframe_fixes():
    det, km, i, j = _noiseless_det()
    d = np.array([km[i, c] - km[j, c] for c in [17, 18]])
    assert "hybrid" not in det.series(d, d, np.zeros((2, 2)))


def test_fused_near_zero_when_module_and_fix_sit_on_the_airframe_track():
    det, km, i, j = _noiseless_det()
    path = [17, 18, 19, 20]
    xy = np.array([[(c // 15) * 10.0, (c % 15) * 10.0] for c in path])
    d_m = np.array([km[i, c] - km[j, c] for c in path])
    out = det.series(d_m, d_m * np.nan, np.zeros((4, 2)), airframe_fix_xy=xy, module_fix_xy={50.0: xy})
    assert abs(out["fused_50"].sum()) < 1e-6


def test_fused_uses_timing_when_the_map_is_uninformative():
    det, km, i, j = _noiseless_det(r95=10.0)
    path = [17, 18, 19, 20]
    air = np.array([[(c // 15) * 10.0, (c % 15) * 10.0] for c in path])
    nan = np.full((4, len(i)), np.nan)  # no module RSSI at all
    near = det.series(nan, nan, np.zeros((4, 2)), airframe_fix_xy=air, module_fix_xy={15.0: air})
    far = det.series(nan, nan, np.zeros((4, 2)), airframe_fix_xy=air, module_fix_xy={15.0: air + [90.0, 0.0]})
    assert abs(near["fused_15"].sum()) < 1e-6 and far["fused_15"].sum() > 50.0


def test_whitened_nll_equals_proper_rank_k_minus_1_likelihood():
    k, n, u = 6, 8, 0.7
    rng = np.random.default_rng(3)
    maps = {b: RadioMap(band=b, res_m=10.0, mean=rng.normal(-80, 6, (k, n, n)), var=np.full((k, n, n), u / 2), sigma_d2=0.0) for b in ("M", "A")}
    det = MapDetector(maps, SimConfig(map_res_m=10.0, map_nll_whiten=True))
    i, j = np.triu_indices(k, 1)
    mu = maps["M"].mean.reshape(k, -1)
    y = rng.normal(-80, 6, size=k)  # per-receiver levels in one bin
    d = (y[i] - y[j])[None, :]
    got, _ = det.nll(d, "M")
    e = y[:, None] - mu  # (k, C) per-receiver residuals at each cell
    ec = e - e.mean(axis=0)
    # Pair variance is var_i + var_j = u; per-receiver variance in the proper form is u/2.
    want = 0.5 * np.sum(ec**2, axis=0) / (u / 2) + 0.5 * (k - 1) * np.log(u)
    assert np.allclose(got[0], want)


def test_whitening_counts_only_receivers_heard():
    k, n = 6, 5
    maps = {b: RadioMap(band=b, res_m=10.0, mean=np.zeros((k, n, n)), var=np.full((k, n, n), 0.5), sigma_d2=0.0) for b in ("M", "A")}
    plain = MapDetector(maps, SimConfig(map_res_m=10.0))
    white = MapDetector(maps, SimConfig(map_res_m=10.0, map_nll_whiten=True))
    i, j = np.triu_indices(k, 1)
    d = np.where((i < 3) & (j < 3), 1.0, np.nan)[None, :]  # only receivers 0-2 heard
    ratio = white.nll(d, "M")[0] / plain.nll(d, "M")[0]
    assert np.allclose(ratio, 2 / 3)


def test_soft_anchor_detects_a_decoy_inside_the_old_hard_corridor():
    path = [17, 18, 19, 20]
    xy = np.array([[(c // 15) * 10.0, (c % 15) * 10.0] for c in path])
    beside = [c + 1 for c in path]  # module one cell (10 m) from the airframe fixes
    stats = {}
    for soft in (False, True):
        maps = _maps(k=6, n=15)
        for m in maps.values():
            m.var[:] = 1e-3
            m.sigma_d2 = 0.01
        det = MapDetector(maps, SimConfig(map_res_m=10.0, track_vmax_mps=10.0, hyb_track_r95_m=10.0, hyb_soft_anchor=soft))
        km = maps["M"].mean.reshape(6, -1)
        i, j = np.triu_indices(6, 1)
        d_m = np.array([km[i, c] - km[j, c] for c in beside])
        mfix = {50.0: np.array([[(c // 15) * 10.0, (c % 15) * 10.0] for c in beside])}
        stats[soft] = det.series(d_m, d_m * np.nan, np.zeros((4, 2)), airframe_fix_xy=xy, module_fix_xy=mfix)
    # Hard corridor (radius 10 + 10 = 20 m) gives the 10 m decoy zero cost under H0.
    assert abs(stats[False]["hybrid"].sum()) < 1e-6 and abs(stats[False]["fused_50"].sum()) < 1e-6
    # Soft anchor: 10 m from a fix with sigma = 10/2.448 m costs 0.5*100/16.7 ~ 3 per bin.
    assert stats[True]["hybrid"].sum() > 8.0 and stats[True]["fused_50"].sum() > 8.0


def test_soft_anchor_zero_when_module_sits_on_the_fixes():
    det, km, i, j = _noiseless_det()
    det = MapDetector(det.maps, SimConfig(map_res_m=10.0, track_vmax_mps=10.0, hyb_track_r95_m=10.0, hyb_soft_anchor=True))
    path = [17, 18, 19, 20]
    xy = np.array([[(c // 15) * 10.0, (c % 15) * 10.0] for c in path])
    d_m = np.array([km[i, c] - km[j, c] for c in path])
    out = det.series(d_m, d_m * np.nan, np.zeros((4, 2)), airframe_fix_xy=xy, module_fix_xy={50.0: xy})
    assert abs(out["hybrid"].sum()) < 1e-6 and abs(out["fused_50"].sum()) < 1e-6
