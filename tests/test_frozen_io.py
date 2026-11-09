from concurrent.futures import ThreadPoolExecutor, TimeoutError
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import threading

import numpy as np
import pytest


def api():
    name = "ridbind.experiments.frozen_io"
    assert importlib.util.find_spec(name) is not None, "frozen archive API is missing"
    return importlib.import_module(name)


def test_manifest_is_repeatable_and_rejects_protocol_drift(tmp_path):
    io = api()
    spec = {"seed": 97, "base": {"duration_s": 30}}
    manifest = io.freeze_manifest(tmp_path, spec)
    assert io.freeze_manifest(tmp_path, spec) == manifest
    assert manifest["protocol"] == spec
    assert "numpy" in manifest["versions"]
    assert len(manifest["fingerprint"]) == 64
    with pytest.raises(ValueError, match="frozen"):
        io.freeze_manifest(tmp_path, {**spec, "seed": 98})


def test_manifest_rejects_altered_source_fingerprint(tmp_path):
    io = api()
    io.freeze_manifest(tmp_path, {"seed": 1})
    path = tmp_path / "manifest.json"
    record = json.loads(path.read_text())
    record["source_hashes"]["invented.py"] = "changed"
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="frozen"):
        io.freeze_manifest(tmp_path, {"seed": 1})


def test_archive_round_trip_and_matching_reuse(tmp_path):
    io = api()
    arrays = {"scores": np.arange(24.).reshape(4, 2, 3), "env": np.array([0, 0, 1, 1]), "trial": np.arange(4)}
    meta = {"pool": "calibration", "seed": 9, "manifest": "abc"}
    path = tmp_path / "calibration.npz"
    io.write_archive(path, arrays, meta)
    original = path.read_bytes()
    io.write_archive(path, arrays, meta)
    assert path.read_bytes() == original
    loaded, saved = io.read_archive(path)
    assert saved == meta
    for key in arrays:
        np.testing.assert_array_equal(loaded[key], arrays[key])
    with pytest.raises(ValueError, match="different|mismatch"):
        io.write_archive(path, {**arrays, "scores": arrays["scores"] + 1}, meta)


def test_archive_detects_corruption(tmp_path):
    io = api()
    path = tmp_path / "scores.npz"
    io.write_archive(path, {"scores": np.ones((2, 1, 1))}, {"seed": 4})
    path.write_bytes(path.read_bytes() + b"corrupt")
    with pytest.raises(ValueError, match="checksum"):
        io.read_archive(path)


def test_archive_rejects_object_arrays_and_nonfinite_json(tmp_path):
    io = api()
    with pytest.raises(ValueError, match="object"):
        io.write_archive(tmp_path / "bad.npz", {"bad": np.array([{}], dtype=object)}, {})
    with pytest.raises(ValueError):
        io.write_json_atomic(tmp_path / "bad.json", {"bad": float("nan")})


@pytest.mark.parametrize(
    "original,replacement",
    [
        (np.array([1.0], dtype=np.float64), np.array([1.0], dtype=np.float32)),
        (np.array([0.0]), np.array([-0.0])),
        (np.array([0x7FF8000000000001], dtype=np.uint64).view(np.float64),
         np.array([0x7FF8000000000002], dtype=np.uint64).view(np.float64)),
    ],
    ids=["dtype", "signed-zero", "nan-payload"],
)
def test_archive_reuse_requires_exact_array_representation(tmp_path, original, replacement):
    io = api()
    path = tmp_path / "scores.npz"
    io.write_archive(path, {"scores": original}, {"seed": 4})
    before = path.read_bytes()
    io.write_archive(path, {"scores": original.copy()}, {"seed": 4})
    with pytest.raises(ValueError, match="different"):
        io.write_archive(path, {"scores": replacement}, {"seed": 4})
    assert path.read_bytes() == before


def test_manifest_stage_failure_never_publishes_final_path(tmp_path, monkeypatch):
    io = api()
    path = tmp_path / "manifest.json"

    def interrupted_fsync(fd):
        raise OSError("simulated interrupted manifest staging")

    with monkeypatch.context() as fault:
        fault.setattr(io.os, "fsync", interrupted_fsync)
        with pytest.raises(OSError, match="interrupted"):
            io.freeze_manifest(tmp_path, {"seed": 1})
    assert not path.exists(), "an incomplete manifest must not be published"
    manifest = io.freeze_manifest(tmp_path, {"seed": 1})
    assert json.loads(path.read_text()) == manifest


def test_archive_interrupted_before_final_publication_is_recoverable(tmp_path, monkeypatch):
    io = api()
    path = tmp_path / "scores.npz"
    receipt = path.with_suffix(".sha256.json")
    original_replace = Path.replace

    def interrupted_replace(source, destination):
        if Path(destination) == path:
            raise OSError("simulated interruption before archive publication")
        return original_replace(source, destination)

    with monkeypatch.context() as fault:
        fault.setattr(Path, "replace", interrupted_replace)
        with pytest.raises(OSError, match="interruption"):
            io.write_archive(path, {"scores": np.array([1.0])}, {"attempt": 1})
    assert not path.exists()
    assert receipt.exists(), "the checksum receipt must precede archive publication"
    # An orphan receipt is not a committed archive and can be replaced on retry.
    io.write_archive(path, {"scores": np.array([2.0])}, {"attempt": 2})
    arrays, metadata = io.read_archive(path)
    assert arrays["scores"].tolist() == [2.0]
    assert metadata == {"attempt": 2}
    assert json.loads(receipt.read_text())["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()


def test_archive_interrupted_after_publication_can_be_reused(tmp_path, monkeypatch):
    io = api()
    path = tmp_path / "scores.npz"
    original_replace = Path.replace
    arrays = {"scores": np.array([1.0])}
    metadata = {"seed": 4}

    def interrupted_replace(source, destination):
        result = original_replace(source, destination)
        if Path(destination) == path:
            raise OSError("simulated interruption after archive publication")
        return result

    with monkeypatch.context() as fault:
        fault.setattr(Path, "replace", interrupted_replace)
        with pytest.raises(OSError, match="interruption"):
            io.write_archive(path, arrays, metadata)
    assert path.exists()
    io.write_archive(path, arrays, metadata)
    loaded, saved = io.read_archive(path)
    assert loaded["scores"].tobytes() == arrays["scores"].tobytes()
    assert saved == metadata


def test_concurrent_different_archive_writers_cannot_overwrite_each_other(tmp_path, monkeypatch):
    io = api()
    path = tmp_path / "scores.npz"
    first_staging = threading.Event()
    release_first = threading.Event()
    original_save = io.np.savez_compressed

    def staged_save(file, **arrays):
        if arrays["scores"][0] == 1.0:
            first_staging.set()
            assert release_first.wait(10), "timed out releasing the first writer"
        return original_save(file, **arrays)

    def write(value):
        try:
            io.write_archive(path, {"scores": np.array([value])}, {"seed": 4})
        except ValueError:
            return "rejected"
        return "written"

    monkeypatch.setattr(io.np, "savez_compressed", staged_save)
    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(write, 1.0)
        try:
            assert first_staging.wait(10), "first writer did not reach staging"
            second = workers.submit(write, 2.0)
            # The first writer remains paused after checking the destination.
            # A locked second writer waits; an unlocked writer publishes now.
            try:
                second.result(timeout=0.5)
            except TimeoutError:
                pass
        finally:
            release_first.set()
        results = [first.result(timeout=10), second.result(timeout=10)]
    assert results == ["written", "rejected"]
    loaded, _ = io.read_archive(path)
    assert loaded["scores"].tolist() == [1.0]


@pytest.mark.parametrize("receipt_state", ["missing", "wrong-checksum"])
def test_existing_archive_with_bad_receipt_is_never_recertified(tmp_path, receipt_state):
    io = api()
    path = tmp_path / "scores.npz"
    receipt = path.with_suffix(".sha256.json")
    arrays = {"scores": np.array([1.0])}
    io.write_archive(path, arrays, {})
    original = path.read_bytes()
    if receipt_state == "missing":
        receipt.unlink()
    else:
        receipt.write_text(json.dumps({"schema": 1, "sha256": "0" * 64}))
    receipt_before = receipt.read_bytes() if receipt.exists() else None
    with pytest.raises((ValueError, FileNotFoundError)):
        io.write_archive(path, arrays, {})
    assert path.read_bytes() == original
    assert (receipt.read_bytes() if receipt.exists() else None) == receipt_before
