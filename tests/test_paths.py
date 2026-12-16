import sys
from pathlib import Path

import pytest

from snap_vanish import paths


def test_source_checkout_keeps_project_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)

    assert paths.data_directory() == paths.PROJECT_ROOT
    assert paths.models_directory() == paths.PROJECT_ROOT / "models"


def test_packaged_app_uses_application_support(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    directory = paths.data_directory()

    assert directory == tmp_path / "Library" / "Application Support" / "snap-vanish"
    assert directory.is_dir()


def test_packaged_models_come_from_bundle(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)

    assert paths.models_directory() == tmp_path / "models"
