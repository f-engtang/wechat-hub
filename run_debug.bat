@echo off
setlocal
cd /d "%~dp0"
set WECHAT_HUB_CONSOLE=1
if exist "D:\Python315\python.exe" (
  "D:\Python315\python.exe" "%~dp0app.py" --no-tray %*
) else (
  py -3.15 "%~dp0app.py" --no-tray %*
)
endlocal
