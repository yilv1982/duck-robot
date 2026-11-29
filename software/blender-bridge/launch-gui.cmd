@echo off
rem Launch the Blender GUI with the control bridge enabled.
setlocal
if not defined BRIDGE_PORT set "BRIDGE_PORT=9876"
set "BLENDER=%LOCALAPPDATA%\Programs\Blender\5.3.0\blender.exe"
if not exist "%BLENDER%" (
  echo Blender not found at "%BLENDER%"
  echo Install it first, or edit BLENDER in this file.
  exit /b 1
)
start "" "%BLENDER%" --python "%~dp0boot.py" -- --port %BRIDGE_PORT% --cycles-gpu
