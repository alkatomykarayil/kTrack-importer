@echo off
REM One-click start for Windows. Double-click inside the project folder.
cd /d "%~dp0"
echo Installing packages (first time takes a few minutes)...
python -m pip install --user -q -r requirements.txt
if errorlevel 1 goto :fail
if not exist data\gold_labels.csv python data\generate_test_data.py
if "%ANTHROPIC_API_KEY%"=="" (
  echo LLM: OFF - offline keyword matching. To enable, run: set ANTHROPIC_API_KEY=your_key
) else (
  echo LLM: ON
)
start "" cmd /c "timeout /t 4 /nobreak >nul & start http://localhost:8000"
echo Opening http://localhost:8000  - press Ctrl+C to stop
python -m uvicorn app.api:app --port 8000
goto :end
:fail
echo Install failed. Check that Python is installed and that you are in the folder with requirements.txt.
:end
pause
