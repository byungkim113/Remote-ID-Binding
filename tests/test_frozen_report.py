import importlib
import importlib.util

from ridbind.config import load_yaml
from ridbind.experiments.frozen import resolve_protocol


def api():
    name = "ridbind.experiments.frozen_report"
    assert importlib.util.find_spec(name) is not None, "frozen results reporting is missing"
    return importlib.import_module(name)


def test_production_config_matches_prespecified_counts_and_conditions():
    p = resolve_protocol(load_yaml("configs/frozen_validation.yaml"))
    assert len(p["conditions"]) == 9
    assert p["n_cal"] == p["n_honest"] == 4000
    assert p["n_env"] == 400 and p["n_alt"] == 300
    assert p["windows_s"] == [10, 30, 60]
    assert p["p_fa"] == .01


def fixture_summary():
    row = {"window_s": 30, "radius_m": None, "radius_ci_m": [20., None],
           "pd": [.05, .5], "pd_ci_lo": [.03, .4], "pd_ci_hi": [.08, .6],
           "false_alarm_control": False}
    own = {"seps_m": [0, 320], "windows_s": [30],
           "detectors": {"fused_50": {"windows": [row]}, "tdoa_gls_50": {"windows": [row]}},
           "comparisons": [{"window_s": 30, "fused": "fused_50", "baseline": "tdoa_gls_50",
                            "radius_difference_m": None, "radius_difference_ci_m": None,
                            "both_false_alarm_bounds_at_most_002": False, "fused_advantage_supported": False}]}
    return {"purpose": "smoke", "manifest": "abc", "conditions": [{"name": "independent", "own_calibration": own}]}


def test_report_marks_smoke_partial_unbounded_and_failed_calibration():
    manifest = {"git_commit": "def", "protocol": {"conditions": [{"name": "independent"}, {"name": "persistent"}]}}
    report = api().render_report(fixture_summary(), manifest)
    assert "Smoke" in report and "not scientific evidence" in report
    assert "1/2" in report
    assert ">320" in report
    assert "unidentified" in report
    assert "fails" in report
    assert "abc" in report


def test_report_preserves_finite_negative_effect_and_no_guarantee():
    summary = fixture_summary()
    summary["purpose"] = "production"
    comparison = summary["conditions"][0]["own_calibration"]["comparisons"][0]
    comparison.update(radius_difference_m=-10., radius_difference_ci_m=[-15., -5.],
                      both_false_alarm_bounds_at_most_002=True, fused_advantage_supported=True)
    manifest = {"git_commit": "def", "protocol": {"conditions": [{"name": "independent"}]}}
    report = api().render_report(summary, manifest)
    assert "-10.0" in report and "[-15.0, -5.0]" in report
    assert "pointwise" in report and "approximate" in report
    assert "guaranteed" not in report
