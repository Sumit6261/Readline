@echo off
REM One-click start for Windows: creates a virtual environment, installs packages, loads demo data, starts the server.
cd /d "%~dp0"
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)
call venv\Scripts\activate
pip install -r requirements.txt
python seed_demo.py
python app.py
pause
