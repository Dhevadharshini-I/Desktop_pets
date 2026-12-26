# MaoMao & Jinshi Desktop Pets

Two cats that live on your Windows desktop. They walk, climb, nap, react to your mouse and visit each other.

## Requirements
Windows 10/11 and Python 3.11 or newer. Internet is needed only for the first run.

## Start and stop
- Double-click `run_pets.bat`. The first run creates `venv` and installs PySide6 and Pillow.
- After that, you can also open `main.py` in IDLE and press F5.
- Stop from the tray icon near the clock ("Exit (both cats)"), or double-click `stop_pets.bat`.

## Controls
- Click a cat to get a reaction. Drag it to pick it up.
- Right-click a cat to move it, make it sleep, change size or speed, or play an animation.
- The tray menu can pause both cats.
- The cats never start with Windows. They run only when you start them.

## If your laptop feels slow
Choose "Pause both cats" from the tray menu, or make them smaller (right-click > Size).

## Tests
Double-click `run_tests.bat`. The tests use a fake screen, so they check logic only.

Errors are written to `pets_log.txt`. If you move the folder, delete `venv` and run `run_pets.bat` again.
