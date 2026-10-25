import numpy as np

from ridbind.scenario.fields import GridField, gaussian_field


def test_field_has_unit_variance():
    z = gaussian_field(np.random.default_rng(0), 200, 2.0, 20.0)
    assert abs(z.mean()) < 1e-9 and abs(z.std() - 1) < 1e-9


def test_correlation_at_decorrelation_distance_is_about_one_over_e():
    rng = np.random.default_rng(1)
    lag = 10  # 10 cells * 2 m = decorrelation distance 20 m
    cors = []
    for _ in range(20):
        z = gaussian_field(rng, 200, 2.0, 20.0)
        cors.append(np.mean(z[:-lag] * z[lag:]))
    assert abs(np.mean(cors) - np.exp(-1)) < 0.08


def test_bilinear_sample():
    f = GridField(np.array([[0.0, 1.0], [2.0, 3.0]]), res_m=10.0)
    assert np.allclose(f.sample(np.array([[0.0, 0.0], [10.0, 10.0], [5.0, 5.0]])), [0.0, 3.0, 1.5])
