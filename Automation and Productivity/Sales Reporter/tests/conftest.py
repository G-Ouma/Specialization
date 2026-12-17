import os

# Run Qt without a display (CI, SSH sessions, containers). Set before PySide6 is
# imported anywhere. Export QT_QPA_PLATFORM yourself to override, e.g. "xcb".
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import keyring
import pytest

from app import config, history


@pytest.fixture(autouse=True)
def isolated_config_path(tmp_path, monkeypatch):
    """Keep tests from creating or changing the real config.json."""
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "config.json")
    monkeypatch.setattr(history, "HISTORY_PATH", tmp_path / "report_history.db")
    # Old app-folder locations: point them somewhere empty so a developer's real files are never copied in.
    monkeypatch.setattr(config, "LEGACY_CONFIG_PATH", tmp_path / "legacy" / "config.json")
    monkeypatch.setattr(history, "LEGACY_HISTORY_PATH", tmp_path / "legacy" / "report_history.db")


@pytest.fixture(autouse=True)
def fake_keyring(monkeypatch):
    """Keep passwords in memory so tests never touch the real credential store."""
    store = {}
    monkeypatch.setattr(keyring, "set_password", lambda service, user, password: store.__setitem__((service, user), password))
    monkeypatch.setattr(keyring, "get_password", lambda service, user: store.get((service, user)))

    def delete_password(service, user):
        if (service, user) not in store:
            raise keyring.errors.PasswordDeleteError("not found")
        del store[(service, user)]

    monkeypatch.setattr(keyring, "delete_password", delete_password)
    return store


@pytest.fixture(autouse=True)
def no_env_password(monkeypatch):
    monkeypatch.delenv("GMAIL_APP_PASSWORD", raising=False)
