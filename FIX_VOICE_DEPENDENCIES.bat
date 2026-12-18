@echo off
cd /d "%~dp0"
title GestureFlow - Voice Dependencies Repair
if not exist ".venv\Scripts\python.exe" (
 echo Could not find Python environment. Run install.bat first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip install --upgrade "SpeechRecognition>=3.14,<4" PyAudio
if errorlevel 1 (
 echo Voice dependencies could not be installed. Check internet and Python 3.12.
 pause
 exit /b 1
)
echo Voice dependencies updated. Close and reopen GestureFlow with START.bat.
pause
