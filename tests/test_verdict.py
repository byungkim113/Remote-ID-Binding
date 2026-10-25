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
