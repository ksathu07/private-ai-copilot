; ============================================================================
;  Private AI Copilot - Inno Setup Installer Script
;
;  Creates a professional Windows installer with:
;    - Welcome page
;    - License agreement
;    - Install location selection
;    - Start menu shortcuts
;    - Desktop shortcut (optional)
;    - Uninstaller
;
;  Requirements:
;    1. Build the app first: build\build.bat
;    2. Install Inno Setup 6: https://jrsoftware.org/isinfo.php
;    3. Compile this script: iscc build\installer.iss
;
;  Output:
;    dist\installer\PrivateAICopilot_Setup.exe
; ============================================================================

#define MyAppName "Private AI Copilot"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Private AI Copilot"
#define MyAppURL "https://github.com/yourname/private-ai-copilot"
#define MyAppExeName "PrivateAICopilot.exe"
#define MyAppDescription "Local-first, real-time AI desktop assistant"
#define MyAppCopyright "Copyright (C) 2024"

; Source directory (where PyInstaller output lives)
#define SourceDir "..\dist\PrivateAICopilot"
; Icon file
#define IconFile "..\build\icons\app_icon.ico"
; License file
#define LicenseFile "..\LICENSE"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
AppCopyright={#MyAppCopyright}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
; LicenseFile={#LicenseFile}
OutputDir=..\dist\installer
OutputBaseFilename=PrivateAICopilot_Setup_{#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=110

; Appearance
WizardImageFile=..\build\icons\wizard_image.bmp
WizardSmallImageFile=..\build\icons\wizard_small.bmp
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\{#MyAppExeName}

; Version info
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppDescription}
VersionInfoCopyright={#MyAppCopyright}
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}

; Privileges - require admin for Program Files install, but allow non-admin
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

; Misc
CloseApplications=force
RestartApplications=no
MinVersion=10.0.17763

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked; OnlyBelowVersion: 6.1
Name: "associatefiles"; Description: "Associate .aicopilot files with Private AI Copilot"; GroupDescription: "File associations:"; Flags: checkedonce

[Files]
; Main application files (from PyInstaller output)
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; Config defaults (override with user config later)
Source: "..\config\defaults.yaml"; DestDir: "{app}\config"; Flags: ignoreversion skipifsourcedoesntexist

; README
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
; Start Menu
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "{#MyAppDescription}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"

; Desktop (optional)
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; Comment: "{#MyAppDescription}"

; Quick Launch (optional, legacy)
Name: "{autoquicklaunch}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: quicklaunchicon

[Run]
; Launch after install
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

; Show README
Filename: "{app}\README.md"; Description: "View README"; Flags: postinstall shellexec skipifsilent skipifnotsilent

[Registry]
; Register the application for Windows "Open with" and Start Menu search
Root: HKCU; Subkey: "Software\Classes\.aicopilot\OpenWithProgids"; ValueType: string; ValueName: "PrivateAICopilot.File"; ValueData: ""; Flags: uninsdeletevalue; Tasks: associatefiles
Root: HKCU; Subkey: "Software\Classes\PrivateAICopilot.File"; ValueType: string; ValueName: ""; ValueData: "Private AI Copilot Session"; Flags: uninsdeletekey; Tasks: associatefiles
Root: HKCU; Subkey: "Software\Classes\PrivateAICopilot.File\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"; Tasks: associatefiles
Root: HKCU; Subkey: "Software\Classes\PrivateAICopilot.File\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: associatefiles

; Register as a potential default handler
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Flags: uninsdeletekey

; Application capabilities
Root: HKCU; Subkey: "Software\RegisteredApplications\PrivateAICopilot"; ValueType: string; ValueName: ""; ValueData: "Software\Classes\Applications\{#MyAppExeName}"; Flags: uninsdeletevalue

[UninstallDelete]
; Clean up user data directory
Type: filesandordirs; Name: "{localappdata}\PrivateAICopilot"
Type: filesandordirs; Name: "{app}\logs"
Type: filesandordirs; Name: "{app}\data"

[Code]
// ── Custom install logic ───────────────────────────────────────────────────

function InitializeSetup: Boolean;
begin
  Result := True;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    // Create the data directory if it doesn't exist
    CreateDir(ExpandConstant('{app}\data'));
    CreateDir(ExpandConstant('{app}\logs'));
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
end;
