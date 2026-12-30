@echo off
setlocal
cd /d "%~dp0" || goto fail
if not exist "office_server.py" goto incomplete
if not exist "prepare_office.py" goto incomplete
if exist ".server\Scripts\python.exe" goto install
py -3.12 -m venv .server || python -m venv .server || goto fail
:install
".server\Scripts\python.exe" -I prepare_office.py || goto fail
".server\Scripts\python.exe" -m pip install --no-index --find-links="%~dp0office-wheels" --require-hashes -r requirements-office.txt || goto fail
".server\Scripts\python.exe" office_server.py || goto fail
exit /b 0
:incomplete
echo Missing setup files. Right-click the Windows ZIP and choose Extract All.
:fail
echo Setup stopped. See the message above.
pause
exit /b 1
