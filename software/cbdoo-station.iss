; CBDOO Station installer (Inno Setup 6). Build it with
;     python software/make_station_setup.py --config label_button/private/config_live.json
; which compiles this file around dist\cbdoo-station\ (PyInstaller one-folder: the exe and _internal\).
;
; The data (database, photos, logs\) lives in %LOCALAPPDATA%\CBDOO Station, outside {app}:
; an update or an uninstall never touches the records of packed parcels.
; Saved as UTF-8 WITH a BOM, or Inno reads the accents wrong.

#ifndef Config
  #error Pass /DConfig=<the label_button config.json to install>
#endif
#ifndef Version
  #define Version "dev"
#endif

[Setup]
AppId={{8F3C2A51-6D1E-4B7A-9C2F-CBD000057A71}
AppName=CBDOO Station
AppVersion={#Version}
AppPublisher=CBDOO
DefaultDirName={autopf}\CBDOO Station
DisableDirPage=yes
DisableProgramGroupPage=yes
; admin for the firewall rule the tablet needs; /CURRENTUSER installs without it (tests)
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=commandline
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=.
OutputBaseFilename=CBDOO-Station-Setup
SetupIconFile=desktop\cbdoo.ico
UninstallDisplayIcon={app}\cbdoo-station.exe
UninstallDisplayName=CBDOO Station
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
; PrepareToInstall stops the station itself, no "close these apps" page
CloseApplications=no
ShowLanguageDialog=auto

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[InstallDelete]
; a previous build's packages: what this build dropped must not linger next to it
Type: filesandordirs; Name: "{app}\_internal"

[Files]
; one folder, not one file: the one-file exe unpacked 249 MB into %TEMP% at every start (2026-09-24)
Source: "dist\cbdoo-station\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Config}"; DestDir: "{app}\label_button"; DestName: "config.json"; Flags: ignoreversion
Source: "..\label_button\private\service_account.json"; DestDir: "{app}\label_button\private"; Flags: ignoreversion
; the shop's read-only key for the website check (Lukas, 2026-09-25); absent = no check
Source: "..\label_button\private\woo.json"; DestDir: "{app}\label_button\private"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{autodesktop}\Poste d'expédition"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--app"
Name: "{autoprograms}\CBDOO Station\Poste d'expédition"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--app"
Name: "{autodesktop}\Étiquettes du jour"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--app /etiquettes"
Name: "{autoprograms}\CBDOO Station\Étiquettes du jour"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--app /etiquettes"
Name: "{autodesktop}\Vérifier les appareils"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--app /devices"
Name: "{autoprograms}\CBDOO Station\Vérifier les appareils"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--app /devices"
; the restart that needs no Task Manager: stops only the server on port 8000, the watchdog starts
; a new one (or --service is started when none runs), 2026-10-12
Name: "{autodesktop}\Redémarrer le poste"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--redemarrer"
Name: "{autoprograms}\CBDOO Station\Redémarrer le poste"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--redemarrer"
; starts with Windows, no window, and starts the station again if it stops (D-v13 col 2)
Name: "{commonstartup}\CBDOO Station"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--service"

[Run]
; the tablet reaches the laptop on port 8000; private networks only, never a public Wi-Fi
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""CBDOO Station"""; Flags: runhidden; Check: IsAdminInstallMode
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""CBDOO Station"" dir=in action=allow protocol=TCP localport=8000 profile=private"; Flags: runhidden; Check: IsAdminInstallMode
Filename: "{app}\cbdoo-station.exe"; Parameters: "--service"; Flags: nowait runhidden runasoriginaluser
Filename: "{app}\cbdoo-station.exe"; Parameters: "--app"; Description: "Ouvrir le poste d'expédition"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM cbdoo-station.exe /T /F"; Flags: runhidden; RunOnceId: "StopStation"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""CBDOO Station"""; Flags: runhidden; RunOnceId: "FirewallRule"; Check: IsAdminInstallMode

[Code]
// 2026-10-07: the station's own browser windows (bench, labels, devices), stopped after the
// station. --app starts Chrome or Edge with the profile %LOCALAPPDATA%\cbdoo-station and exits,
// so that window has no live parent and taskkill /T never reaches it: left open over an update,
// the old page kept its cameras and QR loop running next to the new window. Only processes
// started with that profile are stopped, never the person's own browser. Hidden, and a failure
// only leaves the window open.
procedure FermerFenetresPoste();
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -NonInteractive -Command "Get-CimInstance Win32_Process -OperationTimeoutSec 20 ' +
    '-Filter \"Name=''chrome.exe'' or Name=''msedge.exe''\" | ' +
    'Where-Object { $_.CommandLine -like ''*--user-data-dir=*\cbdoo-station*'' } | ' +
    'ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"',
    '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

// A running station locks its files. /T: the one-file builds before 2026-09-24 ran as a parent
// and a child, and an update may still find one of those running.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM cbdoo-station.exe /T /F', '', SW_HIDE, ewWaitUntilTerminated, Code);
  FermerFenetresPoste();
  Sleep(1500);
  Result := '';
end;

// [UninstallRun] has stopped the station by now, so no --app is left to open a window again
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    FermerFenetresPoste();
end;
