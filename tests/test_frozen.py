import importlib
import importlib.util
import json

import numpy as np
import pytest


def api():
    name = "ridbind.experiments.frozen"
    assert importlib.util.find_spec(name) is not None, "frozen evaluation runner is missing"
    return importlib.import_module(name)


def small_protocol():
    return {
        "purpose": "smoke", "seed": 901, "bootstrap_seed": 903, "n_boot": 30,
        "base": {"extent_m": 200., "grid_res_m": 10., "n_receivers": 4,
                 "duration_s": 6., "localizer_res_m": 20., "map_n_train": 5,
                 "map_n_holdout": 2, "map_res_m": 20., "map_bandwidth_m": 20.,
                 "hyb_enabled": True, "hyb_label_source": "tdoa",
                 "map_nll_whiten": True, "hyb_soft_anchor": True},
        "attack": {"kind": "follower", "lag_s": 0., "jitter_m": 0.},
        "conditions": [{"name": "independent", "overrides": {}},
                       {"name": "persistent", "overrides": {"hyb_tdoa_tau_s": 5.}}],
        "windows_s": [3, 6], "seps_m": [10, 30], "p_fa": .1, "target_pd": .9,
        "n_cal": 20, "n_honest": 20, "n_alt": 8, "n_env": 2, "n_min": 20,
    }


@pytest.mark.parametrize("change", [
    {"seps_m": [10, 5]}, {"windows_s": [6, 3]}, {"n_cal": 19},
    {"conditions": [{"name": "a"}, {"name": "a"}]}, {"seed": -1},
    {"n_alt": 0}, {"windows_s": [7]}, {"unexpected": True},
])
def test_invalid_protocols_fail_before_simulation(change):
    with pytest.raises(ValueError):
        api().resolve_protocol({**small_protocol(), **change})


def test_resolves_defaults_and_disjoint_pool_seeds():
    spec = api().resolve_protocol(small_protocol())
    assert spec["base"]["timing_gls_enabled"] is True
    assert spec["base"]["map_n_holdout"] == 2
    seeds = [x[key] for x in spec["conditions"] for key in ("calibration_seed", "evaluation_seed")]
    assert len(seeds) == len(set(seeds)) == 4


def test_real_simulator_run_archives_thresholds_and_replays_exactly(tmp_path):
    runner = api()
    runner.run_protocol(small_protocol(), tmp_path, workers=1)
    from ridbind.experiments.frozen_io import read_archive
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    first = (tmp_path / "summary.json").read_bytes()
    for condition in ("independent", "persistent"):
        directory = tmp_path / condition
        cal, cm = read_archive(directory / "calibration.npz")
        honest, hm = read_archive(directory / "honest.npz")
        assert cm["seed"] != hm["seed"]
        assert not np.intersect1d(cal["env"], honest["env"]).size
        assert cm["manifest"] == hm["manifest"] == manifest["fingerprint"]
        saved = json.loads((directory / "thresholds.json").read_text())
        expected = np.quantile(cal["scores"], .9, axis=0, method="higher")
        np.testing.assert_array_equal(saved["values"], expected)
        assert (tmp_path / "manifest.json").stat().st_mtime_ns <= (directory / "calibration.npz").stat().st_mtime_ns
        assert (directory / "thresholds.json").stat().st_mtime_ns <= (directory / "honest.npz").stat().st_mtime_ns
    runner.run_protocol(small_protocol(), tmp_path, workers=1, analysis_only=True)
    assert (tmp_path / "summary.json").read_bytes() == first
    runner.run_protocol(small_protocol(), tmp_path, workers=1)
    assert (tmp_path / "summary.json").read_bytes() == first


def test_analysis_only_requires_saved_trials(tmp_path):
    with pytest.raises(FileNotFoundError, match="archive|manifest"):
        api().run_protocol(small_protocol(), tmp_path, analysis_only=True)


def test_first_condition_must_match_reference_base():
    spec = small_protocol()
    spec["conditions"].reverse()
    with pytest.raises(ValueError, match="base"):
        api().resolve_protocol(spec)


@pytest.mark.parametrize("missing", ["thresholds.json", "calibration.npz"])
def test_resume_rejects_missing_prerequisites_after_evaluation(tmp_path, missing):
    spec = small_protocol()
    spec["conditions"] = spec["conditions"][:1]
    api().run_protocol(spec, tmp_path)
    (tmp_path / "independent" / missing).unlink()
    with pytest.raises(FileNotFoundError, match="prerequisite"):
        api().run_protocol(spec, tmp_path)
