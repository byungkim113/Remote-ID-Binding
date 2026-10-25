"""Result directories that record the exact config and code version."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

import numpy as np

from ridbind.config import config_hash


def git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True, cwd=Path(__file__).parent
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    raise TypeError(f"not JSON serializable: {type(o)}")


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, default=_jsonable, allow_nan=True))


def make_run_dir(root: str | Path, name: str, spec: dict) -> Path:
    """results/<name>_<hash of spec>/ with config.json holding spec, commit, and time."""
    out = Path(root) / f"{name}_{config_hash(spec)}"
    out.mkdir(parents=True, exist_ok=True)
    write_json(
        out / "config.json",
        {"spec": spec, "git_commit": git_commit(), "created": dt.datetime.now().isoformat(timespec="seconds")},
    )
    return out
