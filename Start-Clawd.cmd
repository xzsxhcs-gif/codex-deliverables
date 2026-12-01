@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv ".venv" || goto :fail
)
if not exist ".venv\clawd-1.0.0.ready" (
  ".venv\Scripts\python.exe" -m pip install -r desktop\requirements.txt || goto :fail
  type nul > ".venv\clawd-1.0.0.ready"
)
start "" ".venv\Scripts\pythonw.exe" "%~dp0launcher.py"
exit /b 0
:fail
echo Install Python 3.11 for Windows, then try again.
pause
exit /b 1
