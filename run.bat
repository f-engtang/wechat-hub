@echo off
setlocal
cd /d "%~dp0"
if exist "D:\Python315\pythonw.exe" (
  start "" "D:\Python315\pythonw.exe" "%~dp0app.py" %*
) else (
  start "" pyw -3.15 "%~dp0app.py" %*
)
endlocal
