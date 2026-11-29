@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>&1
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
        if errorlevel 1 python -m venv .venv
    )
    if not exist ".venv\Scripts\python.exe" goto failure
)
".venv\Scripts\python.exe" -c "import gradio, matplotlib" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto failure
)
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto failure
exit /b 0
:failure
echo.
echo WallScope could not start. Review the error above.
pause
exit /b 1
