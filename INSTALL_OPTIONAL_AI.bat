@echo off
cd /d "%~dp0"
title GestureFlow Pro - Optional Features
if not exist ".venv\Scripts\python.exe" (
  echo Run install.bat first.
  pause
  exit /b 1
)
echo Installing OPTIONAL speech, OCR wrapper and brightness support.
".venv\Scripts\python.exe" -m pip install screen-brightness-control "SpeechRecognition>=3.14,<4" pytesseract
if errorlevel 1 goto failed
echo Note: SpeechRecognition needs a microphone backend e.g. PyAudio and internet.
echo Note: OCR also requires the separately installed Tesseract OCR Windows program on PATH.
echo You can attempt PyAudio with:
echo  .venv\Scripts\python.exe -m pip install PyAudio
echo Optional libraries installed. External tools and device support still required.
pause
exit /b 0
:failed
echo Optional setup failed. Core mouse and drawing continue to work.
pause
exit /b 1
