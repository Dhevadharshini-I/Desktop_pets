import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IN_IDLE = "idlelib" in sys.modules
VENV_PYW = ROOT / "venv" / "Scripts" / "pythonw.exe"


def relaunch_detached():
    """Started from a console (python.exe)? Start a private copy with pythonw instead and
    quit, so closing the console / command window can never close the cats."""
    if os.name != "nt" or getattr(sys, "frozen", False):
        return False
    if "--child" in sys.argv or "--here" in sys.argv:       # --here = stay in this console
        return False
    exe = Path(sys.executable)
    missing = importlib.util.find_spec("PySide6") is None
    if (IN_IDLE or missing) and VENV_PYW.exists():
        pyw = VENV_PYW                  # IDLE / system Python: use the project's own venv
    elif missing:
        print("PySide6 is not installed. Double-click run_pets.bat once, then try again.")
        sys.exit(1)
    else:
        pyw = exe.with_name("pythonw.exe")
        if IN_IDLE or "pythonw" in exe.name.lower() or not pyw.exists():
            return False
    flags = 0x00000008 | 0x00000200                          # DETACHED_PROCESS | NEW_PROCESS_GROUP
    for extra in (0x01000000, 0):                            # try to break away from the console's job
        try:
            subprocess.Popen([str(pyw), str(ROOT / "main.py"), "--child"], cwd=str(ROOT),
                             creationflags=flags | extra, close_fds=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            continue
    return False


if __name__ == "__main__" and relaunch_detached():
    print("The cats have started. Look for the tray icon near the clock.")
    sys.exit(0)

# With pythonw (no console window) print() has nowhere to go, so write messages and
# errors to pets_log.txt instead.
if not IN_IDLE and (sys.stdout is None or sys.stderr is None
                    or "pythonw" in Path(sys.executable).name.lower()):
    sys.stdout = sys.stderr = open(ROOT / "pets_log.txt", "w", encoding="utf-8", buffering=1)

from PySide6.QtCore import QDir, QLockFile
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox

from engine.character import Character
from ui.controller import PetController
from ui.sleep_button import SleepButton
from ui.tray import Tray
from utils.autostart import remove_old_autostart
from utils.settings import Settings

# folder name, pixels left (-) or right (+) of the screen centre at start
PETS = (("maomao", -110), ("jinshi", 110))


def tray_pixmap(pets):
    """The tray icon is the first cat's idle picture."""
    for pet in pets:
        info = pet.data.frames.get("idle")
        if info:
            pm = QPixmap(str(pet.data.folder / info["file"]))
            if not pm.isNull():
                return pm.scaledToHeight(32)
    return QPixmap(32, 32)


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)       # the cats live on until you choose Exit

    lock = QLockFile(QDir.tempPath() + "/maomao_jinshi_pets.lock")   # only one copy at a time
    if not lock.tryLock(200):
        QMessageBox.information(None, "MaoMao & Jinshi",
                                "The cats are already running.\n\nLook for the cat icon near the "
                                "clock (it may be behind the ^ arrow), or right-click a cat.")
        return 0

    remove_old_autostart()                     # the cats run only when you start them
    settings = Settings(ROOT / "settings.json")
    pets, problems = [], []
    for folder, offset in PETS:
        try:
            pet = Character(ROOT / "characters" / folder,
                            scale=settings.get(folder, "scale"),
                            speed=settings.get(folder, "speed"),
                            roam=settings.get(folder, "roam"),
                            flip=settings.get(folder, "flip"),
                            home_offset=offset,
                            on_change=settings.set)
        except Exception as error:               # keep going if one character is broken
            print(f"[ERROR] could not start {folder}: {error}")
            problems.append(f"{folder}: {error}")
            continue
        pet.show()
        pets.append(pet)

    if not pets:
        QMessageBox.critical(None, "MaoMao & Jinshi",
                             "No characters could be started.\n\n" + "\n".join(problems) +
                             "\n\nCheck the 'characters' folder. Details are in pets_log.txt.")
        return 1

    controller = PetController(pets)
    for pet in pets:
        pet.controller = controller
    button = SleepButton(controller, settings)
    if settings.get("ui", "show_button", True):
        button.show()
    tray = Tray(controller, tray_pixmap(pets), button, ROOT)
    controller.tray = tray
    keep_alive = (controller, button, tray, lock)       # references so nothing is cleaned up early
    code = app.exec()
    del keep_alive
    return code


if __name__ == "__main__":
    sys.exit(main())
