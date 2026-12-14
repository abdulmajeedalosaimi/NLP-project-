@echo off
setlocal
cd /d "%~dp0"
set "NLP_LOCAL_MODEL=1"
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Follow the local model setup in README.md first.
    pause
    exit /b 1
)
"%PY%" -m scripts.fetch_models
if errorlevel 1 (
    pause
    exit /b 1
)
"%PY%" -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
