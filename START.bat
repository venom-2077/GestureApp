@echo off
cd /d "%~dp0"
title Gesture App - Final Competition Edition
if exist "dist\GestureApp.exe" (
  start "Gesture App" "%~dp0dist\GestureApp.exe"
  exit /b 0
)
if not exist ".venv\Scripts\python.exe" (
  echo Dependencies are not installed. Run install.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" "gestureflow_easy.py"
if errorlevel 1 (
  echo.
  echo GestureFlow stopped with an error. Read the traceback above.
  pause
)
