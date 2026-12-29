; Inno Setup 6 script for BookWrite Voice (guj-offline-asr)
; Installs per-user (%LOCALAPPDATA%\Programs\BookWrite Voice) with NO admin UAC prompt,
; just like Wispr Flow and VS Code.
;
; Build full offline installer (default):
;   ISCC.exe /DINCLUDE_MODELS=1 installer\BookWriteVoice.iss
; Build slim installer (without models/):
;   ISCC.exe /DINCLUDE_MODELS=0 installer\BookWriteVoice.iss

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

#ifndef INCLUDE_MODELS
  #define INCLUDE_MODELS "1"
#endif

#define AppName "BookWrite Voice"
#define AppExeName "BookWriteVoice.exe"
#define AppPublisher "BookWrite Voice (Open Source)"
#define AppURL "https://github.com/digantk31/guj-offline-asr"

#if Str(INCLUDE_MODELS) == "1"
  #define SetupSuffix "-Offline"
#else
  #define SetupSuffix "-Slim"
#endif

[Setup]
AppId={{8F9E4A2C-7B31-4D56-9E12-6C3D4A5B7E89}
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
OutputBaseFilename=BookWriteVoice-Setup-{#AppVersion}{#SetupSuffix}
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
; Compiled app & native runtimes (includes bundled libcactus.dll, sherpa-onnx, onnxruntime, PortAudio)
Source: "..\dist\BookWriteVoice\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "models\*"
; Docs & license
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\docs\*"; DestDir: "{app}\docs"; Flags: ignoreversion recursesubdirs createallsubdirs
#if Str(INCLUDE_MODELS) == "1"
; 100% offline speech & punctuation models (zero internet ever required after installing!)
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
// Optional note shown on finish page explaining the shortcuts immediately.
procedure InitializeWizard();
begin
  WizardForm.WelcomeLabel2.Caption :=
    'This wizard installs BookWrite Voice (100% offline Gujarati, English & Gujlish dictation for Microsoft Word).' + #13#10 + #13#10 +
    'Shortcuts:' + #13#10 +
    '  • Hold Left Ctrl + Left Shift: Short dictation' + #13#10 +
    '  • Left Ctrl + Left Shift + X (or 2× tap): Long Session' + #13#10 +
    '  • Esc: Cancel without pasting' + #13#10 + #13#10 +
    'Zero cloud, zero telemetry, zero audio saved to disk.';
end;
