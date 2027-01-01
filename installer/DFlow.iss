; Inno Setup 6 script for DFlow (guj-offline-asr)
; Installs per-user (%LOCALAPPDATA%\Programs\DFlow) with NO admin UAC prompt.
;
; Build full offline installer (default):
;   ISCC.exe /DINCLUDE_MODELS=1 installer\DFlow.iss
; Build slim installer (without models/):
;   ISCC.exe /DINCLUDE_MODELS=0 installer\DFlow.iss

#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif

#ifndef INCLUDE_MODELS
  #define INCLUDE_MODELS "1"
#endif

#define AppName "DFlow"
#define AppExeName "DFlow.exe"
#define AppPublisher "DFlow (Open Source)"
#define AppURL "https://github.com/digantk31/guj-offline-asr"

#if Str(INCLUDE_MODELS) == "1"
  #define SetupSuffix "-Offline"
#else
  #define SetupSuffix "-Slim"
#endif

[Setup]
AppId={{4C7D9B12-8F34-4E2A-B165-9D0F3E8A7C21}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}/releases
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=output
OutputBaseFilename=DFlow-Setup-{#AppVersion}{#SetupSuffix}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName}
Compression=lzma2/fast
SolidCompression=no
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
LicenseFile=..\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "autostart"; Description: "Start {#AppName} automatically when Windows signs in (Low-RAM standby)"; GroupDescription: "Startup:"

[Files]
Source: "..\dist\DFlow\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "models\*"
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSES\*"; DestDir: "{app}\LICENSES"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\docs\*"; DestDir: "{app}\docs"; Flags: ignoreversion recursesubdirs createallsubdirs
#if Str(INCLUDE_MODELS) == "1"
Source: "..\models\*"; DestDir: "{app}\models"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "*.metadata,.gitignore,CACHEDIR.TAG"
#endif

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\{#AppExeName}"
Name: "{autoprograms}\{#AppName} (User Guide)"; Filename: "{app}\docs\USER_GUIDE.md"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\{#AppExeName}"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\{#AppExeName}"; Tasks: autostart

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch {#AppName} now (opens in Low-RAM Standby)"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{userstartup}\{#AppName}.lnk"
Type: filesandordirs; Name: "{app}\models"
Type: filesandordirs; Name: "{app}\_internal"

[Code]
procedure InitializeWizard();
begin
  WizardForm.WelcomeLabel2.Caption :=
    'This wizard installs DFlow (100% offline Gujarati, English & Gujlish voice dictation for Microsoft Word).' + #13#10 + #13#10 +
    'Shortcuts:' + #13#10 +
    '  • Hold Left Ctrl + Left Shift: Short dictation' + #13#10 +
    '  • Double-tap Left Ctrl + Left Shift (or click pill): Long Session' + #13#10 +
    '  • Esc: Cancel without pasting' + #13#10 + #13#10 +
    'Zero cloud, zero telemetry, zero audio saved to disk.';
end;
