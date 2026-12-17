import os

# Run Qt without a display (CI, SSH sessions, containers). Set before PySide6 is
# imported anywhere. Export QT_QPA_PLATFORM yourself to override, e.g. "xcb".
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from app import config


@pytest.fixture(autouse=True)
def isolated_config_path(tmp_path, monkeypatch):
    """Keep tests from creating or changing the real config.json."""
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "config.json")
