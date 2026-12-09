import pytest
from unittest.mock import patch
from keyring.errors import PasswordDeleteError

from app.credentials import save_password, get_password, delete_password, SERVICE_NAME


@patch("app.credentials.keyring.set_password")
def test_save_password(mock_set):
    save_password("user@example.com", "secret")
    mock_set.assert_called_once_with(SERVICE_NAME, "user@example.com", "secret")


@pytest.mark.parametrize("username,password", [("", "secret"), ("user@example.com", "")])
def test_save_password_rejects_empty_values(username, password):
    with pytest.raises(ValueError, match="Username and password are required"):
        save_password(username, password)


@patch("app.credentials.keyring.get_password", return_value="secret")
def test_get_password(mock_get):
    assert get_password("user@example.com") == "secret"
    mock_get.assert_called_once_with(SERVICE_NAME, "user@example.com")


def test_get_password_rejects_empty_username():
    with pytest.raises(ValueError, match="Username is required"):
        get_password("")


@patch("app.credentials.keyring.delete_password")
def test_delete_password(mock_delete):
    delete_password("user@example.com")
    mock_delete.assert_called_once_with(SERVICE_NAME, "user@example.com")


@patch("app.credentials.keyring.delete_password", side_effect=PasswordDeleteError("Not found"))
def test_delete_password_ignores_missing_credentials(mock_delete):
    delete_password("user@example.com")
    mock_delete.assert_called_once_with(SERVICE_NAME, "user@example.com")


@patch("app.credentials.keyring.set_password")
def test_save_password_updates_existing_password(mock_set):
    save_password("user@example.com", "old-password")
    save_password("user@example.com", "new-password")
    assert mock_set.call_count == 2
    mock_set.assert_called_with(SERVICE_NAME, "user@example.com", "new-password")


@patch("app.credentials.keyring.get_password", return_value=None)
def test_get_password_returns_none_when_not_saved(mock_get):
    assert get_password("user@example.com") is None
    mock_get.assert_called_once_with(SERVICE_NAME, "user@example.com")


def test_delete_password_rejects_empty_username():
    with pytest.raises(ValueError, match="Username is required"):
        delete_password("")


@pytest.mark.parametrize("username,password", [(None, "secret"), ("user@example.com", None)])
def test_save_password_rejects_none_values(username, password):
    with pytest.raises(ValueError, match="Username and password are required"):
        save_password(username, password)