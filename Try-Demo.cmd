@echo off
setlocal
cd /d "%~dp0"
if exist ".office\Scripts\python.exe" goto install
py -3.12 -m venv .office || python -m venv .office || goto fail
:install
".office\Scripts\python.exe" -m pip install --no-index --find-links=office-wheels --require-hashes -r requirements-office.txt || goto fail
".office\Scripts\python.exe" office.py demo || goto fail
exit /b 0
:fail
echo Check the message above. Install Python 3.12 and extract the entire ZIP before starting.
pause
exit /b 1
