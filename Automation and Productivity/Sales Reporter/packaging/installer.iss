; Inno Setup script for the Windows installer. Build it with build_windows.ps1, which runs
; PyInstaller first and passes the version in. To build by hand after PyInstaller:
;     iscc /DAppVersion=1.0.0 packaging\installer.iss
; Output: installer_output\SalesReporter-Setup-<version>.exe

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "Daily Sales Reporter"
#define AppExe "SalesReporter.exe"

[Setup]
; Never change AppId: Windows uses it to recognise upgrades of the same app.
AppId={{6C3A4BC0-6AE7-4C68-BAB7-56E8E0CF90F2}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Daily Sales Reporter
DefaultDirName={autopf}\Sales Reporter
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Installs for the current user without needing an administrator, which suits shop PCs.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile=EULA.txt
SetupIconFile=..\app\assets\app-icon.ico
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=..\installer_output
OutputBaseFilename=SalesReporter-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Close a running copy (it may be in the tray) so its files can be replaced.
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "startup"; Description: "Start {#AppName} in the system tray when I sign in (needed for the automatic daily report)"; GroupDescription: "Daily report:"
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\SalesReporter\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "EULA.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; Start at sign-in, straight to the tray. Removed again on uninstall.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "SalesReporter"; ValueData: """{app}\{#AppExe}"" --background"; Tasks: startup; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "Open {#AppName} now"; Flags: nowait postinstall skipifsilent

; Settings, report history and logs live in %LOCALAPPDATA%\SalesReporter and are kept on
; uninstall, so reinstalling or upgrading never loses a customer's setup.
