; CBDOO Station installer (Inno Setup 6). Build it with
;     python software/make_station_setup.py --config label_button/private/config_live.json
; which compiles this file around dist\cbdoo-station\ (PyInstaller one-folder: the exe and _internal\).
;
; The data (database, photos, station.log) lives in %LOCALAPPDATA%\CBDOO Station, outside {app}:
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
Name: "{autoprograms}\CBDOO Station\Vérifier les appareils"; Filename: "{app}\cbdoo-station.exe"; Parameters: "--app /devices"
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
// A running station locks its files. /T: the one-file builds before 2026-09-24 ran as a parent
// and a child, and an update may still find one of those running.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM cbdoo-station.exe /T /F', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Sleep(1500);
  Result := '';
end;
