@echo off
rem Stops only the pets, not IDLE or other Python programs.
set "PETS_MAIN=%~dp0main.py"
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'pythonw.exe' -and $_.CommandLine -and $_.CommandLine.Contains($env:PETS_MAIN) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
echo The pets have been stopped.
timeout /t 2 >nul
