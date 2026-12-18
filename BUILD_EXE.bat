@echo off
setlocal
cd /d "%~dp0"
title Gesture App - Final EXE Builder
echo Building Gesture App for Windows 10/11 x64...
echo Internet and Python 3.12 x64 are needed for this one-time build.
py -3.12 -c "import platform; assert platform.architecture()[0]=='64bit'" >nul 2>&1
if errorlevel 1 (
  echo Please install Python 3.12 x64 with the Python Launcher, then try again.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv ".venv"
if errorlevel 1 goto failed
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt "pyinstaller>=6,<7" "SpeechRecognition>=3.14,<4" "PyAudio>=0.2.14,<1" "screen-brightness-control>=0.23,<1" "pytesseract>=0.3.13,<1"
if errorlevel 1 goto failed
"%PY%" -m unittest discover -v
if errorlevel 1 goto failed
set "OFFLINE_ARGS="
"%PY%" -c "import vosk" >nul 2>&1
if not errorlevel 1 set "OFFLINE_ARGS=--collect-all vosk"
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name GestureApp --icon "assets\GestureApp.ico" --add-data "assets;assets" --collect-all mediapipe --collect-all speech_recognition --collect-all screen_brightness_control --hidden-import pyaudio --hidden-import PIL.ImageTk %OFFLINE_ARGS% gestureflow_easy.py
if errorlevel 1 goto failed
echo.
if not exist "dist\GestureApp.exe" goto failed
powershell -NoProfile -Command "$exe=(Resolve-Path 'dist\GestureApp.exe').Path; $desk=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desk 'Gesture App.lnk')); $s.TargetPath=$exe; $s.IconLocation=$exe+',0'; $s.WorkingDirectory=(Split-Path $exe); $s.Save()"
echo SUCCESS: dist\GestureApp.exe
echo Double-click GestureApp.exe. No VS Code or Python needed after build.
echo Test with a real camera before the competition.
explorer.exe "%~dp0dist"
pause
exit /b 0
:failed
echo Build failed. See the log above and follow README_AR.md troubleshooting.
pause
exit /b 1
