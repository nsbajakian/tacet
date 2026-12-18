@echo off
rem Create .venv and install Tacet. Arguments pass through, e.g. install.cmd -Recreate
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1" %*
set RC=%ERRORLEVEL%
rem Keep the window open when started by double-click from Explorer.
echo %CMDCMDLINE% | find /i "/c" >nul && pause
exit /b %RC%
