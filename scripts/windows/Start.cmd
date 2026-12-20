@echo off
setlocal
rem The repository is two folders up; everything below is named from there.
pushd "%~dp0..\.." || exit /b 1
if exist ".venv\Scripts\python.exe" goto dependencies
where.exe py >nul 2>nul
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if errorlevel 1 goto failed

:dependencies
if exist ".venv\installed.txt" (
    fc /b requirements.txt .venv\installed.txt >nul 2>nul
    if not errorlevel 1 goto launch
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt ".venv\installed.txt" >nul

:launch
if /i "%~1"=="--check" (
    ".venv\Scripts\python.exe" -B -c "import runpy; runpy.run_path('legacy/inbox.pyw')"
    if errorlevel 1 goto failed
    echo Agent Inbox imports OK.
) else (
    start "" ".venv\Scripts\pythonw.exe" -B "legacy\inbox.pyw"
)
popd
exit /b 0

:failed
echo Setup failed. Check your Python installation and internet connection.
echo See README.md for manual installation.
popd
if /i not "%~1"=="--check" pause
exit /b 1
