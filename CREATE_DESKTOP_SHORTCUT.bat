@echo off
cd /d "%~dp0"
powershell -NoProfile -Command "$base=(Get-Location).Path; $exe=Join-Path $base 'dist\GestureApp.exe'; $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Gesture App.lnk')); if(Test-Path $exe){$s.TargetPath=$exe;$s.IconLocation=$exe+',0'}else{$s.TargetPath=(Join-Path $base 'START.bat');$s.IconLocation=(Join-Path $base 'assets\GestureApp.ico')+',0'}; $s.WorkingDirectory=$base; $s.Description='Gesture App - Final Competition Edition'; $s.Save()"
if errorlevel 1 (
 echo Could not create shortcut automatically.
) else (
 echo Gesture App shortcut created on Desktop.
)
pause
