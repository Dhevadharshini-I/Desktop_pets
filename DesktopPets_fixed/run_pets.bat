@echo off
cd /d "%~dp0"
if not exist characters\maomao\manifest.json goto nochars
if not exist characters\jinshi\manifest.json goto nochars
if not exist venv\Scripts\python.exe (
  echo Creating virtual environment, please wait...
  python -m venv venv
)
venv\Scripts\python.exe -c "import PySide6, PIL" 2>nul || (
  echo Installing PySide6 and Pillow - needs internet, takes a few minutes...
  venv\Scripts\python.exe -m pip install -r requirements.txt
)
if not exist venv\Scripts\pythonw.exe goto nopython
rem Start the pets through a hidden launcher: no window, and nothing that can be closed by accident.
start "" wscript.exe //nologo "%~dp0run_hidden.vbs"
exit

:nochars
echo.
echo The "characters" folder is missing or incomplete in:
echo   %cd%
echo Download the project again and keep the "characters" folder next to this file.
echo.
pause
exit /b 1

:nopython
echo.
echo Python could not be set up. Make sure Python 3.11 or newer is installed
echo (tick "Add Python to PATH" in its installer), delete the "venv" folder, and try again.
echo.
pause
exit /b 1
