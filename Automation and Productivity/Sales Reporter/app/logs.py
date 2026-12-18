"""A log file for the app, so problems on a customer's PC can be looked into afterwards.

The log lives next to the settings (Windows: AppData\\Local\\SalesReporter\\logs\\sales_reporter.log)
and rotates at about 1 MB, keeping three old files, so it never fills the disk.
Never log passwords or the contents of emails.
"""
import logging
import sys
from logging.handlers import RotatingFileHandler

from app.config import DATA_DIR

LOG_DIR = DATA_DIR / "logs"
LOG_FILE_NAME = "sales_reporter.log"
MAX_BYTES = 1_000_000
BACKUP_COUNT = 3
LOG_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"

# Marks the handler this module added, so calling setup_logging twice doesn't log every line twice.
_HANDLER_NAME = "sales_reporter_file"


def log_path():
    return LOG_DIR / LOG_FILE_NAME


def setup_logging(level=logging.INFO):
    """Send log records from every module to the rotating log file. Safe to call more than once.

    Returns the log file's path, or None if the file can't be opened (for example a read-only
    folder); the app keeps working without a log in that case.
    """
    root = logging.getLogger()
    root.setLevel(level)
    path = log_path()
    for handler in list(root.handlers):
        if handler.get_name() == _HANDLER_NAME:
            if getattr(handler, "baseFilename", None) == str(path.resolve()):
                return path
            # The log folder moved (tests do this): swap the old file for the new one.
            root.removeHandler(handler)
            handler.close()

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    except OSError:
        return None
    handler.set_name(_HANDLER_NAME)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    root.addHandler(handler)
    return path


def log_unhandled(error_type, error, traceback):
    """Write an error nothing else caught to the log, with its traceback."""
    logging.getLogger("sales_reporter").critical("Unexpected error", exc_info=(error_type, error, traceback))


def install_crash_logging():
    """Log uncaught errors on the main thread (the GUI adds its own dialog on top of this)."""
    previous = sys.excepthook

    def hook(error_type, error, traceback):
        log_unhandled(error_type, error, traceback)
        previous(error_type, error, traceback)

    sys.excepthook = hook
