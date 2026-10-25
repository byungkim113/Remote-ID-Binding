import numpy as np

from ridbind.channel import pathloss as pl


def test_los_pathloss_reference_value():
    # 28 + 22 log10(100) + 20 log10(2.4)
    assert np.isclose(pl.pl_los(100.0, 2.4), 28 + 44 + 20 * np.log10(2.4))


def test_aerial_p_los():
    assert pl.p_los(50.0, 60.0) == 1.0  # inside d1 = 460 log10(60) - 700 = 118 m
    d1, p1 = 460 * np.log10(60) - 700, 4300 * np.log10(60) - 3800
    assert np.isclose(pl.p_los(400.0, 60.0), d1 / 400 + np.exp(-400 / p1) * (1 - d1 / 400))
    assert pl.p_los(2000.0, 150.0) == 1.0


def test_terrestrial_p_los_close_in():
    assert pl.p_los(10.0, 1.5) == 1.0
    assert np.isclose(pl.p_los(100.0, 1.5), 18 / 100 + np.exp(-100 / 63) * (1 - 18 / 100))


def test_terrestrial_nlos_never_below_los():
    # TR 38.901 Table 7.4.1-1: PL_UMa-NLOS = max(PL_UMa-LOS, PL'_UMa-NLOS).
    d = np.linspace(10, 2000, 50)
    assert np.all(pl.pl_nlos(d, 1.5, 2.4) >= pl.pl_los(d, 2.4) - 1e-12)


def test_aerial_nlos_matches_table_b2():
    # TR 36.777 Table B-2, UMa-AV NLOS, no max() with LOS.
    h, d, fc = 60.0, 300.0, 2.4
    expect = -17.5 + (46 - 7 * np.log10(h)) * np.log10(d) + 20 * np.log10(40 * np.pi * fc / 3)
    assert np.isclose(pl.pl_nlos(d, h, fc), expect)


def test_shadowing_sigma():
    assert np.isclose(pl.sigma_sf(True, 60.0), 4.64 * np.exp(-0.0066 * 60))
    assert pl.sigma_sf(False, 60.0) == 6.0
    assert pl.sigma_sf(True, 1.5) == 4.0
