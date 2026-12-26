# MaoMao & Jinshi Desktop Pets

Two animated cats that live on your Windows desktop. They walk, climb, nap, react to your mouse and visit each other.

Built with Python, PySide6 and Pillow, with the help of [Claude](https://claude.ai).

## Features
- **Two personalities:** MaoMao is grumpy, Jinshi is sweet.
- **Moods:** the cats get happy, tired, annoyed or lonely and behave to match.
- **Reactions:** click, hover over or drag a cat and see what it does.
- **Social life:** the cats walk over to greet each other and sometimes sit together.
- **Controls:** sleep button, tray menu and right-click menu for size, speed and animations.
- **Works offline** after the first setup.

## Requirements
Windows 10 or 11 and Python 3.11 or newer.

## How to run
1. Download the project (Code > Download ZIP) and extract it.
2. Double-click `run_pets.bat`. The first run needs internet to install PySide6 and Pillow.
3. To stop, right-click the tray icon near the clock and choose **Exit (both cats)**, or double-click `stop_pets.bat`.

The cats run only when you start them. They never start with Windows.

## Project structure
```
characters/   cat images and animation settings
engine/       moods, behaviour and animation
ui/           tray menu, sleep button and cat interactions
utils/        settings and image tools
tests/        logic tests
main.py       starts the app
```
