# PyInstaller build for the desktop app. Run from the Sales Reporter folder:
#     pyinstaller packaging/sales_reporter.spec --noconfirm
# Output: dist/SalesReporter/SalesReporter.exe plus its _internal folder (a "one-folder" build,
# which starts faster and trips antivirus less often than a single exe).
from pathlib import Path

ROOT = Path(SPECPATH).parent  # the Sales Reporter folder

datas = [
    (str(ROOT / "app" / "theme.qss"), "app"),
    (str(ROOT / "app" / "assets"), "app/assets"),
    (str(ROOT / "data" / "sales.csv"), "data"),
]
public_key = ROOT / "app" / "licence_public_key.pem"
if public_key.exists():
    datas.append((str(public_key), "app"))
else:
    print("WARNING: app/licence_public_key.pem is missing, so this build has licensing switched off.")

a = Analysis(
    [str(ROOT / "sales_reporter.py")],
    pathex=[str(ROOT)],
    datas=datas,
    # keyring picks its Windows backend at run time, so PyInstaller can't see the import.
    hiddenimports=["keyring.backends.Windows", "win32ctypes.core"],
    excludes=["tkinter", "matplotlib", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SalesReporter",
    icon=str(ROOT / "app" / "assets" / "app-icon.ico"),
    console=False,  # a windowed app: no black console box
)

coll = COLLECT(exe, a.binaries, a.datas, name="SalesReporter")
