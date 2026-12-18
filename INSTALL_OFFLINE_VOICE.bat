@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run install.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install "vosk>=0.3.45,<1" "SpeechRecognition>=3.14,<4" "PyAudio>=0.2.14,<1"
if errorlevel 1 goto failed
echo Extract an English Vosk model into models\vosk-en.
echo Re-run BUILD_EXE.bat to package offline voice into the EXE.
pause
exit /b 0
:failed
echo Offline voice dependency installation failed.
pause
exit /b 1
