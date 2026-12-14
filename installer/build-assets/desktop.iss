#define ProductName "Whatnot Stream Tracker"
#define ProductVersion "1.4.3"
#define ProductPublisher "AX Cards"
#define ProductExe "WhatnotStreamTracker.exe"
#define ProjectRoot AddBackslash(SourcePath) + "..\\.."
#define TesseractStage AddBackslash(SourcePath) + "..\\.runtime-build\\tesseract"

[Setup]
AppId={{180597F2-40DE-4A36-A1A2-101C929B2964}
AppName={#ProductName}
AppVersion={#ProductVersion}
AppPublisher={#ProductPublisher}
DefaultDirName={localappdata}\Programs\Whatnot Stream Tracker
DefaultGroupName={#ProductName}
DisableProgramGroupPage=yes
OutputDir={#ProjectRoot}\dist
OutputBaseFilename=Whatnot-Stream-Tracker-v{#ProductVersion}-Setup
SetupIconFile={#ProjectRoot}\assets\app.ico
UninstallDisplayIcon={app}\{#ProductExe}
LicenseFile={#ProjectRoot}\installer\THIRD_PARTY_NOTICES.txt
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
MinVersion=10.0.17763
CloseApplications=yes
RestartApplications=no
DisableDirPage=no
AllowNoIcons=yes

[Languages]
Name: "german"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "Eine Desktopverknüpfung erstellen"; GroupDescription: "Zusätzliche Verknüpfungen:"; Flags: unchecked

[Files]
Source: "{#ProjectRoot}\build\WhatnotStreamTracker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#TesseractStage}\*"; DestDir: "{app}\runtime\tesseract"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#ProductName}"; Filename: "{app}\{#ProductExe}"
Name: "{autodesktop}\{#ProductName}"; Filename: "{app}\{#ProductExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#ProductExe}"; Description: "Whatnot Stream Tracker jetzt starten"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\runtime\tesseract"
