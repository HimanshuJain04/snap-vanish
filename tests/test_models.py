import hashlib
from pathlib import Path

import pytest

from snap_vanish.errors import SetupError
from snap_vanish.models import HAND_LANDMARKER, ModelSpec, ensure_model

MODEL_BYTES = b"pretend model weights"


def make_spec(source: Path, sha256: str) -> ModelSpec:
    return ModelSpec(filename="model.bin", url=source.as_uri(), sha256=sha256)


def test_ensure_model_downloads_and_verifies(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(MODEL_BYTES)
    target_directory = tmp_path / "models"

    path = ensure_model(
        make_spec(source, hashlib.sha256(MODEL_BYTES).hexdigest()), target_directory
    )

    assert path.read_bytes() == MODEL_BYTES


def test_ensure_model_rejects_wrong_checksum(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(MODEL_BYTES)
    target_directory = tmp_path / "models"

    with pytest.raises(SetupError, match="checksum"):
        ensure_model(make_spec(source, "0" * 64), target_directory)

    assert list(target_directory.iterdir()) == []


def test_ensure_model_skips_download_when_present(tmp_path: Path) -> None:
    target_directory = tmp_path / "models"
    target_directory.mkdir()
    (target_directory / "model.bin").write_bytes(MODEL_BYTES)
    missing_source = tmp_path / "does-not-exist.bin"

    path = ensure_model(
        make_spec(missing_source, hashlib.sha256(MODEL_BYTES).hexdigest()), target_directory
    )

    assert path == target_directory / "model.bin"


def test_ensure_model_replaces_corrupted_existing_file(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(MODEL_BYTES)
    target_directory = tmp_path / "models"
    target_directory.mkdir()
    (target_directory / "model.bin").write_bytes(b"truncated")

    path = ensure_model(
        make_spec(source, hashlib.sha256(MODEL_BYTES).hexdigest()), target_directory
    )

    assert path.read_bytes() == MODEL_BYTES


def test_ensure_model_unreachable_url_names_the_model(tmp_path: Path) -> None:
    missing_source = tmp_path / "does-not-exist.bin"

    with pytest.raises(SetupError, match=r"could not download model\.bin"):
        ensure_model(make_spec(missing_source, "0" * 64), tmp_path / "models")


def test_packaged_app_reports_a_missing_model_instead_of_downloading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("snap_vanish.models.is_packaged", lambda: True)

    def refuse_download(model: object, destination: Path) -> None:
        raise AssertionError("a packaged app must not download models")

    monkeypatch.setattr("snap_vanish.models.download", refuse_download)

    with pytest.raises(SetupError, match="reinstall"):
        ensure_model(HAND_LANDMARKER, tmp_path)


def test_packaged_app_reports_a_damaged_model_and_keeps_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("snap_vanish.models.is_packaged", lambda: True)

    def refuse_download(model: object, destination: Path) -> None:
        raise AssertionError("a packaged app must not download models")

    monkeypatch.setattr("snap_vanish.models.download", refuse_download)
    damaged = tmp_path / HAND_LANDMARKER.filename
    damaged.write_bytes(b"not the real model")

    with pytest.raises(SetupError, match="reinstall"):
        ensure_model(HAND_LANDMARKER, tmp_path)
    assert damaged.read_bytes() == b"not the real model"
