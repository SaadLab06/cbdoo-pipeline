@echo off
rem ======================================================================
rem  Install check. Run this once after plugging the devices in, and again
rem  whenever the operator says "it stopped working".
rem
rem  It is a separate file because start-expedition.bat opens a window with
rem  no address bar - which is the point of that window, and also the reason
rem  nobody can type a diagnostic URL into it.
rem
rem  Assumes the service is already running (start-expedition.bat).
rem ======================================================================

set "URL=http://localhost:8000/devices"

curl -s -o nul "http://127.0.0.1:8000/carriers" || (
  echo Le service n'est pas demarre. Lancez d'abord start-expedition.bat.
  pause
  exit /b 1
)

set "BROWSER="
for %%P in (
  "%ProgramFiles%\Google\Chrome\Application\chrome.exe"
  "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
  "%LocalAppData%\Google\Chrome\Application\chrome.exe"
  "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
  "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
) do if not defined BROWSER if exist %%P set "BROWSER=%%~P"

rem Same profile as the bench app on purpose: the camera permission being
rem tested here has to be the one the bench app will actually use.
if defined BROWSER (
  start "" "%BROWSER%" --app=%URL% --user-data-dir="%LocalAppData%\cbdoo-station"
) else (
  start "" "%URL%"
)
