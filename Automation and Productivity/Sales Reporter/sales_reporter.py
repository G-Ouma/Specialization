"""Start the desktop app. This is the entry point the Windows build (PyInstaller) packages.

Same as `python -m app.gui`; pass --background to start in the system tray.
"""
from app.gui import run_app

if __name__ == "__main__":
    run_app()
