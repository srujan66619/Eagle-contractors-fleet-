@echo off
setlocal
cd /d "%~dp0" || goto fail
if not exist ".server\Scripts\python.exe" goto setup
if not exist "office_server.py" goto setup
echo Checking this PC and https://fleet.eaglecontractors.in ...
".server\Scripts\python.exe" office_server.py --check || goto fail
pause
exit /b 0
:setup
echo Extract the complete Office PC ZIP and run Start-Office-Server.cmd first.
:fail
pause
exit /b 1
