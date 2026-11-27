@echo off
setlocal
cd /d "%~dp0"
if not exist "%~dp0Momodora3ZH_Setup.exe" (
  echo Momodora3ZH_Setup.exe is missing. Please extract the complete one-click package.
  pause
  exit /b 1
)
rem Opens the GUI. Choose your game folder and click the uninstall button.
start "" "%~dp0Momodora3ZH_Setup.exe"
