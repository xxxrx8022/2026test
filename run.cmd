@echo off
setlocal
cd /d "%~dp0" || exit /b 1

if exist ".venv\Scripts\python.exe" (
    set "APP_PYTHON=.venv\Scripts\python.exe"
) else if exist "Scripts\python.exe" (
    set "APP_PYTHON=Scripts\python.exe"
)

if defined APP_PYTHON (
    "%APP_PYTHON%" -c "import sys" >nul 2>&1
    if errorlevel 1 set "APP_PYTHON="
)

if not defined APP_PYTHON (
    python -m venv .venv
    if errorlevel 1 exit /b 1
    set "APP_PYTHON=.venv\Scripts\python.exe"
)

"%APP_PYTHON%" -c "import streamlit; assert streamlit.__version__ == '1.68.0'" >nul 2>&1
if errorlevel 1 (
    "%APP_PYTHON%" -m pip install -r requirements.txt
    if errorlevel 1 exit /b 1
)

"%APP_PYTHON%" -m streamlit run app.py %*
exit /b %errorlevel%
