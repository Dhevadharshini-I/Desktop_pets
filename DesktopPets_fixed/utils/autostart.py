"""Removes the old 'Start with Windows' entry, so the cats run only when you start them."""
import os
from pathlib import Path

NAME = "MaoMao_Jinshi_pets.vbs"


def remove_old_autostart():
    appdata = os.environ.get("APPDATA")
    if os.name != "nt" or not appdata:
        return
    entry = Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / NAME
    try:
        entry.unlink(missing_ok=True)
    except OSError as error:
        print(f"[WARNING] could not remove the startup entry: {error}")
