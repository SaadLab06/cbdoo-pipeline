@echo off
setlocal enabledelayedexpansion
rem ======================================================================
rem  CBDOO - poste d'expedition. Double-click this. That is the whole UI.
rem
rem  ponytail: no Electron, no packaged .exe, no installer. The bench app is
rem  already an HTML page, and every device it needs is one a browser speaks
rem  natively: the scanner is a keyboard, the pedal is a keyboard, the camera
rem  is UVC. Wrapping that in a 200 MB Chromium of our own would ship a second
rem  copy of the browser already on the machine and buy nothing back.
rem
rem  What this does instead:
rem    1. starts the line service (uvicorn) minimised
rem    2. waits until it actually answers, rather than guessing at a sleep
rem    3. opens Chrome or Edge in --app mode: a window with no tabs, no address
rem       bar and nothing for the operator to navigate away into
rem
rem  --user-data-dir is not decoration. It gives this station its own browser
rem  profile, which is where Chrome remembers "yes, localhost:8000 may use the
rem  camera". Share the default profile and that permission gets lost the first
rem  time someone clears browsing data on their own account.
rem ======================================================================

cd /d "%~dp0.."

rem One folder holds the database and the parcel photos. Back up data\, and you
rem have backed up the station.
if not exist "data" mkdir "data"
set "CBDOO_DB=data\cbdoo.db"
set "CBDOO_PHOTOS=data\photos"

set "PORT=8000"
set "CBDOO_PORT=%PORT%"
rem The laptop's window runs the scanner, the pedal and the camera. The tablet opens
rem http://<this laptop's address>:%PORT%/poste and is the screen the packer touches.
set "URL=http://localhost:%PORT%/poste?appareils=1"

rem v2, the carrier label printed on the bin scan: the shop's own label, read out of
rem WordPress once cbdoo-label-endpoint.php is live (docs\EXPEDITION_SETUP_GUIDE.md section 4).
rem Until then keep these two lines commented: nothing prints on the scan, which is v1.
rem The printer itself is chosen on the install check page (check-devices.bat, section 6).
rem set "CBDOO_WOO_URL=https://cbdoo.fr"
rem set "CBDOO_LABEL_TOKEN=the token defined in wp-config.php"

rem -- 1. the service ----------------------------------------------------
rem 0.0.0.0, not 127.0.0.1: the tablet reaches this machine over the LAN.
rem Windows Firewall asks once on the first run - answer "Private networks".
rem
rem Two ways to run this: cbdoo-station.exe next to this script (the packaged
rem station - no Python needed, that is the whole point of it), or `python -m
rem uvicorn` for a dev machine that has the source checked out instead. Same
rem app either way; run_station.py is the one-file difference between them.
echo Demarrage du service...
if exist "cbdoo-station.exe" (
  start "CBDOO line" /min cmd /c cbdoo-station.exe
) else (
  start "CBDOO line" /min cmd /c python -m uvicorn cbdoo.api:app --host 0.0.0.0 --port %PORT%
)

rem -- 2. wait for it to answer ------------------------------------------
set /a tries=0
:wait
curl -s -o nul "http://127.0.0.1:%PORT%/carriers" && goto ready
set /a tries+=1
if !tries! GEQ 30 (
  echo.
  echo Le service ne repond pas apres 30 secondes.
  echo Regardez la fenetre "CBDOO line" : elle contient l'erreur.
  echo Cause la plus frequente : dependances manquantes.
  echo   pip install -r requirements.txt
  echo.
  pause
  exit /b 1
)
timeout /t 1 /nobreak >nul
goto wait
:ready

rem -- 3. the window -----------------------------------------------------
set "BROWSER="
for %%P in (
  "%ProgramFiles%\Google\Chrome\Application\chrome.exe"
  "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
  "%LocalAppData%\Google\Chrome\Application\chrome.exe"
  "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
  "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
) do if not defined BROWSER if exist %%P set "BROWSER=%%~P"

if not defined BROWSER (
  echo Ni Chrome ni Edge trouves. Ouvrez %URL% a la main.
  pause
  exit /b 1
)

start "" "%BROWSER%" --app=%URL% --user-data-dir="%LocalAppData%\cbdoo-station" ^
  --start-maximized --disable-features=TranslateUI

exit /b 0
