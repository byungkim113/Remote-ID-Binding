import math

import numpy as np

from ridbind.experiments.sequential import cusum_paths, first_alarm_s


def test_cusum_accumulates_and_holds_through_missing_bins():
    s = cusum_paths(np.array([[1.5, np.nan, 1.5, -10.0]]), mu0=0.0, sd0=1.0, drift=0.5)
    assert np.allclose(s[0], [1.0, 1.0, 2.0, 0.0])
    assert first_alarm_s(s, h=1.5, bin_s=1.0)[0] == 3.0
    assert first_alarm_s(s, h=5.0, bin_s=1.0)[0] == math.inf


def test_main_runs_end_to_end_and_prints_every_detector(tmp_path, capsys):
    import yaml

    from ridbind.experiments.sequential import main

    spec = {
        "base": {"extent_m": 300.0, "grid_res_m": 4.0, "n_receivers": 4, "duration_s": 10.0, "localizer_res_m": 20.0},
        "attack": {"kind": "follower"},
        "attacks": [{"name": "far", "attack": {"kind": "follower", "sep_m": 100.0}}],
        "p_fa": 0.1, "drift": 0.5, "n_null": 20, "n_alt": 6, "n_env": 2, "seed": 1,
    }
    cfg = tmp_path / "e3.yaml"
    cfg.write_text(yaml.safe_dump(spec))
    main([str(cfg), "--out", str(tmp_path / "out")])
    out = capsys.readouterr().out
    assert "proposed {" in out and "wrote" in out
