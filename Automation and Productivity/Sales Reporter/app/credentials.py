import keyring

SERVICE_NAME = "SalesReporter"


def save_password(username, password):
    if not username or not password:
        raise ValueError("Username and password are required.")

    keyring.set_password(SERVICE_NAME, username, password)


def get_password(username):
    if not username:
        raise ValueError("Username is required.")

    return keyring.get_password(SERVICE_NAME, username)


def delete_password(username):
    if not username:
        raise ValueError("Username is required.")

    try:
        keyring.delete_password(SERVICE_NAME, username)
    except keyring.errors.PasswordDeleteError:
        pass