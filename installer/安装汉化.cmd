@echo off
setlocal
cd /d "%~dp0"
if not exist "%~dp0Momodora3ZH_Setup.exe" (
  echo Momodora3ZH_Setup.exe is missing. Please extract the complete one-click package.
  pause
  exit /b 1
)
start "" "%~dp0Momodora3ZH_Setup.exe"
