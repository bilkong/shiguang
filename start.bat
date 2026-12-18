@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe run.py %*
) else (
  where uv >nul 2>nul
  if not errorlevel 1 (
    uv run --no-project --python 3.12 run.py %*
  ) else (
    where py >nul 2>nul
    if not errorlevel 1 (py -3 run.py %*) else (python run.py %*)
  )
)
if errorlevel 1 pause
