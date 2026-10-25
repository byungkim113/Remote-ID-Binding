import json
import math

from ridbind.experiments.verdict import ratio_check, verdict


def test_ratio_check():
    assert ratio_check(20.0, 50.0, 2.0) == (2.5, True)
    assert ratio_check(30.0, 50.0, 2.0)[1] is False
    assert ratio_check(math.inf, math.inf, 2.0)[1] is False
    assert ratio_check(20.0, math.inf, 2.0) == (math.inf, True)


def test_verdict_reads_base_and_rho_los_entries():
    def entry(axis, rho, rp, rb):
        w = lambda r: {"windows": [{"radius_m": r}]}  # noqa: E731
        res = {"proposed": w(rp), "baseline": w(rb), "oracle": w(1.0)}
        return {"axis": axis, "value": None if axis == "base" else rho, "cfg": {"rho_los": rho}, "results": res}

    summary = {
        "windows_s": [30],
        "entries": [entry("base", 0.0, 90, 120), entry("rho_los", 0.3, 40, 60), entry("rho_los", 0.6, 20, 60), entry("n_receivers", 0.0, 1, 1)],
    }
    v = verdict(json.loads(json.dumps(summary)), 30, 2.0)
    assert [r["rho_los"] for r in v["rows"]] == [0.0, 0.3, 0.6]
    assert v["pass"] is False and v["break_even_rho_los"] == 0.6


def test_map_verdict_applies_all_three_conditions():
    from ridbind.experiments.verdict import map_verdict

    def summary(joint, oracle, loc):
        w = lambda r: {"windows": [{"radius_m": r}]}  # noqa: E731
        res = {"joint": w(joint), "oracle": w(oracle), "map_localize": w(loc)}
        cfg = {"map_n_train": 300, "map_claim_r95_m": 30.0, "map_poison_frac": 0.0}
        return {"windows_s": [30], "entries": [{"axis": "base", "value": None, "cfg": cfg, "results": res}]}

    assert map_verdict(summary(80.0, 50.0, 120.0), 30, 100.0, 2.0)["pass"] is True
    assert map_verdict(summary(110.0, 60.0, 200.0), 30, 100.0, 2.0)["checks"]["radius_le_max"] is False
    assert map_verdict(summary(90.0, 40.0, 200.0), 30, 100.0, 2.0)["checks"]["within_oracle_factor"] is False
    assert map_verdict(summary(90.0, 50.0, 90.0), 30, 100.0, 2.0)["checks"]["beats_map_localize"] is False
    assert map_verdict(summary(math.inf, 50.0, math.inf), 30, 100.0, 2.0)["pass"] is False


def test_hybrid_verdict_applies_spec_conditions():
    from ridbind.experiments.verdict import hybrid_verdict

    def summary(hyb, oracle, joint, tdoa50):
        w = lambda r: {"windows": [{"radius_m": r}]}  # noqa: E731
        res = {"hybrid": w(hyb), "oracle": w(oracle), "joint": w(joint), "tdoa_only_50": w(tdoa50)}
        cfg = {"map_n_train": 300, "hyb_label_source": "tdoa", "hyb_track_r95_m": 10.0, "map_poison_frac": 0.0}
        return {"windows_s": [30], "entries": [{"axis": "base", "value": None, "cfg": cfg, "results": res}]}

    ok = hybrid_verdict(summary(60.0, 45.0, 90.0, 120.0), 30, 100.0, 1.5)
    assert ok["pass"] is True
    assert hybrid_verdict(summary(110.0, 80.0, 200.0, 200.0), 30, 100.0, 1.5)["checks"]["radius_le_max"] is False
    assert hybrid_verdict(summary(80.0, 50.0, 200.0, 200.0), 30, 100.0, 1.5)["checks"]["within_oracle_factor"] is False
    assert hybrid_verdict(summary(60.0, 45.0, 55.0, 200.0), 30, 100.0, 1.5)["checks"]["beats_joint_and_tdoa"] is False
    assert hybrid_verdict(summary(60.0, 45.0, 90.0, 50.0), 30, 100.0, 1.5)["checks"]["beats_joint_and_tdoa"] is False


def test_fused_verdict_gates_on_both_error_models():
    import math as m

    from ridbind.experiments.verdict import fused_verdict

    def entry(axis, value, fused, hyb=60.0, oracle=45.0, tdoa=(10.0, 35.0, 90.0)):
        w = lambda r: {"windows": [{"radius_m": r}]}  # noqa: E731
        res = {"oracle": w(oracle), "hybrid": w(hyb)}
        for r, t, f in zip((15, 50, 150), tdoa, fused):
            res[f"tdoa_only_{r}"] = w(t)
            res[f"fused_{r}"] = w(f)
        return {"axis": axis, "value": value, "cfg": {"hyb_tdoa_tau_s": value or 0.0}, "results": res}

    good = (10.5, 30.0, 55.0)
    s = {"windows_s": [30], "entries": [entry("base", None, good), entry("hyb_tdoa_tau_s", 5.0, good)]}
    assert fused_verdict(s, 30, 100.0, 1.5)["pass"] is True
    # Fails the strict improvement at r = 50 on the correlated point only.
    s2 = {"windows_s": [30], "entries": [entry("base", None, good), entry("hyb_tdoa_tau_s", 5.0, (10.5, 36.0, 55.0))]}
    v2 = fused_verdict(s2, 30, 100.0, 1.5)
    assert v2["pass"] is False and v2["points"]["base"]["pass"] is True
    # Exceeds 1.10 x the better component at r = 15.
    s3 = {"windows_s": [30], "entries": [entry("base", None, (12.0, 30.0, 55.0)), entry("hyb_tdoa_tau_s", 5.0, good)]}
    assert fused_verdict(s3, 30, 100.0, 1.5)["points"]["base"]["checks"]["never_worse_15"] is False
    # Infinite components make condition 2 hold automatically.
    s4 = {"windows_s": [30], "entries": [entry("base", None, (m.inf, 30.0, 55.0), tdoa=(m.inf, 35.0, 90.0), hyb=m.inf), entry("hyb_tdoa_tau_s", 5.0, good)]}
    assert fused_verdict(s4, 30, 100.0, 1.5)["points"]["base"]["checks"]["never_worse_15"] is True
