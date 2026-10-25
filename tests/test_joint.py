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
