@echo off
cd /d "%~dp0"
venv\Scripts\python.exe -m tests.test_behaviour
echo.
venv\Scripts\python.exe -m tests.test_character
echo.
pause
