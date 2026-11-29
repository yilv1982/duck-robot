@echo off
rem Start a headless Blender that serves the control bridge until told to quit.
setlocal
if not defined BRIDGE_PORT set "BRIDGE_PORT=9876"
set "BLENDER=%LOCALAPPDATA%\Programs\Blender\5.3.0\blender.exe"
if not exist "%BLENDER%" (
  echo Blender not found at "%BLENDER%"
  exit /b 1
)
"%BLENDER%" -b --factory-startup --python "%~dp0boot.py" -- --port %BRIDGE_PORT% --cycles-gpu
