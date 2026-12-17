"""Turn exceptions into short messages that tell a shop owner what happened and what to do next."""

import zipfile
from pathlib import Path

import keyring.errors
import pandas as pd

UNEXPECTED = "Something unexpected went wrong ({detail}). Try again, and if it keeps happening, restart the app."


def _file_name(error):
    name = getattr(error, "filename", None)
    return Path(str(name)).name if name else "the file"


def friendly_error(error, action="read the sales file"):
    """A plain-language message for error. action completes "Couldn't ...", e.g. "save your settings".

    Our own ValueErrors are already written for people, so they pass through unchanged.
    """
    if isinstance(error, FileNotFoundError):
        return (
            f"Can't find {_file_name(error)}. It may have been moved, renamed or deleted. "
            "Choose it again on the Sales Data page."
        )

    if isinstance(error, PermissionError):
        if action.startswith("read"):
            return (
                f"Windows won't let the app open {_file_name(error)}. "
                "If it's open in Excel, close it and try again."
            )
        return (
            f"Couldn't {action}: Windows blocked access to {_file_name(error)}. "
            "Close other programs that might be using it, then try again."
        )

    if isinstance(error, pd.errors.EmptyDataError):
        return "The sales file is empty. Add a row of column headings and at least one sale."

    if isinstance(error, (zipfile.BadZipFile, pd.errors.ParserError)) or type(error).__name__ == "InvalidFileException":
        return (
            "This file can't be read as a spreadsheet. It may be damaged or saved in another format. "
            "Open it in Excel and use Save As, choosing Excel Workbook (.xlsx) or CSV."
        )

    if isinstance(error, UnicodeDecodeError):
        return "The file uses text characters the app can't read. In Excel, use Save As and choose \"CSV UTF-8\"."

    if isinstance(error, keyring.errors.KeyringError):
        return (
            f"Couldn't {action}: the app can't reach Windows Credential Manager to store your password. "
            "Restart the app and try again."
        )

    if isinstance(error, ValueError):
        return str(error)

    if isinstance(error, OSError):
        return f"Couldn't {action}. {error.strerror or error}."

    return UNEXPECTED.format(detail=str(error) or type(error).__name__)
