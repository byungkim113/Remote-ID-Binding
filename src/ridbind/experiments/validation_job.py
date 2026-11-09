"""Run the frozen evaluation through archived reanalysis and report generation."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import os
from pathlib import Path

from ridbind.config import load_yaml
from ridbind.experiments.frozen import run_protocol
from ridbind.experiments.frozen_io import write_json_atomic
from ridbind.experiments.frozen_report import write_report


def execute_job(spec, out, workers=1):
    out = Path(out)
    status = {"state": "running", "pid": os.getpid(), "workers": workers,
              "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "planned_conditions": len(spec.get("conditions", [])), "completed_conditions": 0}
    write_json_atomic(out / "status.json", status)
    def record_progress(completed, manifest):
        status.update(completed_conditions=completed, manifest=manifest)
        write_json_atomic(out / "status.json", status)
    try:
        result = run_protocol(spec, out, workers, progress=record_progress)
        before = hashlib.sha256((out / "summary.json").read_bytes()).hexdigest()
        run_protocol(spec, out, workers, analysis_only=True)
        after = hashlib.sha256((out / "summary.json").read_bytes()).hexdigest()
        if before != after:
            raise RuntimeError("archived reanalysis differs from the original summary")
        write_report(out)
        if len(result["conditions"]) != status["planned_conditions"]:
            raise RuntimeError("not all planned conditions completed")
        status.update(state="complete", completed_conditions=len(result["conditions"]),
                      reanalysis_identical=True, summary_sha256=after, manifest=result["manifest"])
    except BaseException as error:
        status.update(state="failed", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        status["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        write_json_atomic(out / "status.json", status)
    print(f"Complete: {out / 'report.md'}", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    parser.add_argument("--out", required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    execute_job(load_yaml(args.config), args.out, args.workers)


if __name__ == "__main__":
    main()
