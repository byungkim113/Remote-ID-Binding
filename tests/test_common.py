import numpy as np

from ridbind.config import SimConfig
from ridbind.experiments.common import rates, thresholds


def test_rates_report_cluster_and_iid_intervals():
    cfg = SimConfig(bin_s=1.0, duration_s=10.0)
    rng = np.random.default_rng(0)
    null = {d: rng.normal(size=(400, 10)) for d in ("proposed", "baseline", "oracle")}
    alt = {d: rng.normal(1.0, 1.0, size=(40, 10)) for d in ("proposed", "baseline", "oracle")}
    env_null, env_alt = np.arange(400) // 10, np.arange(40)
    thr = thresholds(null, cfg, [10], 0.05, n_min=400)
    r = rates(alt, cfg, [10], thr, null_series=null, env_null=env_null, env_test=env_alt, paired=True, p_fa=0.05)
    row = r["proposed"][0]
    assert set(row) == {"rate", "ci", "ci_iid", "n"}
    assert row["n"] == 40
    assert row["ci"][0] <= row["rate"] <= row["ci"][1]
