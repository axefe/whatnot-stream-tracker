#define ProductName "Whatnot Stream Tracker"
#define ProductVersion "1.0.0"
#define ProductPublisher "Whatnot Stream Tracker"

[Setup]
AppId={{180597F2-40DE-4A36-A1A2-101C929B2964}
AppName={#ProductName}
AppVersion={#ProductVersion}
AppPublisher={#ProductPublisher}
DefaultDirName={localappdata}\Programs\Whatnot Stream Tracker
DefaultGroupName={#ProductName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\dist
OutputBaseFilename=Whatnot-Stream-Tracker-Setup-v1.0.0
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupLogging=yes
Uninstallable=yes
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Desktop-Verknüpfung erstellen"; GroupDescription: "Zusätzliche Verknüpfungen:"; Flags: unchecked

[Files]
Source: "..\stream_tracker.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\region_selector.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\run.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\select_region.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\config.example.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\tracker\*"; DestDir: "{app}\tracker"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "__pycache__\*;*.pyc"
Source: "..\Ergebnisse\.gitkeep"; DestDir: "{app}\Ergebnisse"; DestName: ".gitkeep"; Flags: ignoreversion
Source: "bootstrap.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "versions.json"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "requirements-lock.txt"; DestDir: "{app}\installer"; Flags: ignoreversion

[Icons]
Name: "{group}\Whatnot Stream Tracker starten"; Filename: "{app}\run.bat"; WorkingDir: "{app}"
Name: "{group}\Spot-Bereich auswählen"; Filename: "{app}\select_region.bat"; WorkingDir: "{app}"
Name: "{group}\Ergebnisse öffnen"; Filename: "{sys}\explorer.exe"; Parameters: """{app}\Ergebnisse"""
Name: "{userdesktop}\Whatnot Stream Tracker"; Filename: "{app}\run.bat"; WorkingDir: "{app}"; Tasks: desktopicon

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  Params: String;
  PowerShellPath: String;
  ScriptPath: String;
  InstallPath: String;
begin
  if CurStep = ssPostInstall then
  begin
    PowerShellPath := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
    ScriptPath := ExpandConstant('{app}\installer\bootstrap.ps1');
    InstallPath := ExpandConstant('{app}');
    Params := '-NoLogo -NoProfile -ExecutionPolicy Bypass -File "' + ScriptPath + '" -InstallDir "' + InstallPath + '"';

    if not Exec(PowerShellPath, Params, InstallPath, SW_HIDE, ewWaitUntilTerminated, ResultCode) then
      RaiseException('Der automatische Setup-Assistent konnte nicht gestartet werden. Details stehen in setup-v1.log.');
    if ResultCode <> 0 then
      RaiseException('Die automatische Installation der Voraussetzungen ist fehlgeschlagen. Details stehen in setup-v1.log. Bitte Internetverbindung prüfen und Setup erneut ausführen.');
  end;
end;
