"""Tiny settings file (settings.json in the project folder)."""
import json
from pathlib import Path

DEFAULTS = {"scale": 1.0, "speed": 1.0, "roam": True, "flip": True}     # per pet


class Settings:
    def __init__(self, path):
        self.path = Path(path)
        self.data = {}
        try:
            if self.path.exists():
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            print(f"[WARNING] could not read settings ({error}); using defaults")
            self.data = {}

    def get(self, section, key, default=None):
        return self.data.get(section, {}).get(key, DEFAULTS.get(key, default))

    def set(self, section, key, value):
        self.data.setdefault(section, {})[key] = value
        try:
            self.path.write_text(json.dumps(self.data, indent=1), encoding="utf-8")
        except OSError as error:
            print(f"[WARNING] could not save settings: {error}")
