@echo off
rem Double-click to start the Bittle X+Arm control panel (robot, camera, simulation, scripts) in the browser.
rem The first time it installs everything it needs into SOFTWARE TEAM\control_panel (a few minutes, needs internet).
title Bittle X+Arm control panel
cd /d "%~dp0SOFTWARE TEAM\control_panel"
if not exist ".venv\Scripts\python.exe" goto setup
rem Every start checks app\requirements.txt against .venv; anything missing or changed is installed by Setup.
".venv\Scripts\python.exe" app\install.py --check || goto setup
goto start

:setup
echo Installing or updating the control panel's packages. This can take a few minutes and needs the internet.
rem Setup ends with "pause"; reading from nul lets it go on by itself.
call "launchers\windows\Setup.cmd" < nul
".venv\Scripts\python.exe" app\install.py --check >nul 2>&1
if errorlevel 1 (
  echo.
  echo Installing did not finish. Read the messages above, fix what they say, then double-click this file again.
  pause
  exit /b 1
)

:start
echo Starting the control panel at http://127.0.0.1:8765/panel
echo Your browser opens by itself. Keep this window open; close it to stop the control panel.
".venv\Scripts\python.exe" app\launcher.py panel
pause
