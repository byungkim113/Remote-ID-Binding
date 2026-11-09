import importlib
import importlib.util
import json

import pytest

from test_frozen import small_protocol


def api():
    name = "ridbind.experiments.validation_job"
    assert importlib.util.find_spec(name) is not None, "durable validation job is missing"
    return importlib.import_module(name)


def test_job_completes_simulation_reanalysis_and_report(tmp_path):
    spec = small_protocol()
    spec["conditions"] = spec["conditions"][:1]
    api().execute_job(spec, tmp_path, workers=1)
    status = json.loads((tmp_path / "status.json").read_text())
    assert status["state"] == "complete"
    assert status["completed_conditions"] == status["planned_conditions"] == 1
    assert status["reanalysis_identical"] is True
    assert (tmp_path / "independent.pdf").exists()
    assert (tmp_path / "rates.csv").exists()
    assert "Smoke" in (tmp_path / "report.md").read_text()


def test_job_records_failure_instead_of_claiming_completion(tmp_path):
    with pytest.raises(ValueError):
        api().execute_job({**small_protocol(), "n_cal": 0}, tmp_path)
    status = json.loads((tmp_path / "status.json").read_text())
    assert status["state"] == "failed"
    assert "n_cal" in status["error"]


def test_report_failure_retains_completed_simulation_count(tmp_path, monkeypatch):
    job = api()
    spec = small_protocol()
    spec["conditions"] = spec["conditions"][:1]
    def fail_report(out):
        raise OSError("injected report write failure")
    monkeypatch.setattr(job, "write_report", fail_report)
    with pytest.raises(OSError, match="report"):
        job.execute_job(spec, tmp_path)
    status = json.loads((tmp_path / "status.json").read_text())
    assert status["state"] == "failed"
    assert status["completed_conditions"] == 1


def test_failed_resume_reports_only_conditions_revalidated_before_failure(tmp_path):
    job = api()
    spec = small_protocol()
    job.execute_job(spec, tmp_path)
    (tmp_path / "persistent" / "calibration.npz").write_bytes(b"injected corruption")
    with pytest.raises(ValueError, match="checksum"):
        job.execute_job(spec, tmp_path)
    status = json.loads((tmp_path / "status.json").read_text())
    assert status["state"] == "failed"
    assert status["completed_conditions"] == 1
