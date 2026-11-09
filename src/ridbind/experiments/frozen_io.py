"""Frozen protocol records and checksummed numerical trial archives."""
from __future__ import annotations

from contextlib import contextmanager
import datetime as dt
import fcntl
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import tempfile

import numpy as np

from ridbind.experiments.io import git_commit


def _json_bytes(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


@contextmanager
def _publication_lock(path: Path):
    # Keep the lock file: unlinking it would let concurrent callers lock different
    # inodes. Closing this descriptor releases the advisory lock, even on a crash.
    with path.with_name(path.name + ".lock").open("a+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        yield


def write_json_atomic(path: Path, value) -> None:
    path = Path(path)
    payload = _json_bytes(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name, suffix=".tmp", delete=False) as f:
            tmp = Path(f.name)
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def freeze_manifest(out: Path, protocol: dict) -> dict:
    """Create once; permit replay only with identical protocol, source and versions."""
    out = Path(out)
    source = Path(__file__).resolve().parents[1]
    hashes = {str(p.relative_to(source)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(source.rglob("*.py"))}
    versions = {name: importlib.metadata.version(name) for name in ("numpy", "scipy", "PyYAML", "matplotlib")}
    versions["python"] = platform.python_version()
    identity = {"schema": 1, "protocol": protocol, "source_hashes": hashes, "versions": versions}
    fingerprint = hashlib.sha256(_json_bytes(identity)).hexdigest()
    out.mkdir(parents=True, exist_ok=True)
    path = out / "manifest.json"
    with _publication_lock(path):
        if path.exists():
            record = json.loads(path.read_text())
            saved_identity = {k: record.get(k) for k in identity}
            if saved_identity != identity or record.get("fingerprint") != fingerprint:
                raise ValueError("frozen protocol, source, or dependency versions changed; use a new run directory")
            return record
        record = {**identity, "fingerprint": fingerprint, "git_commit": git_commit(),
                  "created_utc": dt.datetime.now(dt.timezone.utc).isoformat()}
        # Publish only a fully serialized, flushed record, while holding the same
        # lock used for the identity check above.
        write_json_atomic(path, record)
        return record


def read_archive(path: Path) -> tuple[dict[str, np.ndarray], dict]:
    path = Path(path)
    receipt = json.loads(path.with_suffix(".sha256.json").read_text())
    if receipt.get("schema") != 1 or hashlib.sha256(path.read_bytes()).hexdigest() != receipt.get("sha256"):
        raise ValueError(f"archive checksum mismatch: {path}")
    with np.load(path, allow_pickle=False) as z:
        if "_metadata" not in z or z["_metadata"].shape != ():
            raise ValueError("invalid archive metadata schema")
        metadata = json.loads(str(z["_metadata"].item()))
        arrays = {name: z[name].copy() for name in z.files if name != "_metadata"}
    if not isinstance(metadata, dict):
        raise ValueError("archive metadata must be an object")
    return arrays, metadata


def write_archive(path: Path, arrays: dict[str, np.ndarray], metadata: dict) -> None:
    path = Path(path)
    arrays = {k: np.asarray(v) for k, v in arrays.items()}
    if "_metadata" in arrays or not arrays or any(v.dtype.hasobject for v in arrays.values()):
        raise ValueError("archive requires non-object arrays and no reserved metadata key")
    meta_text = _json_bytes(metadata).decode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _publication_lock(path):
        if path.exists():
            saved, saved_meta = read_archive(path)
            same = saved.keys() == arrays.keys() and saved_meta == metadata
            same = same and all(
                saved[k].shape == v.shape
                and saved[k].dtype == v.dtype
                and saved[k].tobytes() == v.tobytes()
                for k, v in arrays.items()
            )
            if not same:
                raise ValueError(f"refusing to replace archive with different arrays or metadata: {path}")
            return
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.stem, suffix=".npz", delete=False) as f:
                tmp = Path(f.name)
                np.savez_compressed(f, **arrays, _metadata=np.array(meta_text))
                f.flush()
                os.fsync(f.fileno())
            checksum = hashlib.sha256(tmp.read_bytes()).hexdigest()
            # A receipt without an archive is an interrupted, uncommitted write
            # and can be replaced. Once the archive exists, its receipt must
            # verify; never regenerate one from existing archive bytes.
            write_json_atomic(path.with_suffix(".sha256.json"), {"schema": 1, "sha256": checksum})
            tmp.replace(path)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
