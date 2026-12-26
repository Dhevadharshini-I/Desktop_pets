"""Animation data and playback timing. Pure Python (no Qt), so it is easy to test."""
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Step:
    frame: str          # frame name, e.g. "idle"
    ms: int             # how long to show it
    dy: int = 0         # vertical offset in sprite pixels (negative = up)
    dx: int = 0         # sideways offset in sprite pixels
    rot: float = 0.0    # tilt in degrees around the feet (positive = clockwise)
    sx: float = 1.0     # horizontal stretch (1.0 = normal)
    sy: float = 1.0     # vertical stretch (squash / stretch)
    emote: str = ""     # little picture floating above the head (see engine/emotes.py)


@dataclass
class Animation:
    name: str
    steps: list
    loop: bool = True
    mirror: bool = False    # flip the picture when facing left

    @property
    def total_ms(self):
        return sum(s.ms for s in self.steps)


class Player:
    """Keeps track of which step of an animation is showing right now."""

    def __init__(self):
        self.anim = None
        self.t = 0.0
        self.finished = False

    def play(self, anim, restart=False):
        if anim is self.anim and not restart:
            return
        self.anim, self.t, self.finished = anim, 0.0, False

    def advance(self, dt_ms, speed=1.0):
        if self.anim is None or self.finished:
            return
        self.t += dt_ms * speed
        total = self.anim.total_ms
        if self.anim.loop:
            self.t %= total
        elif self.t >= total:
            self.t = total - 1
            self.finished = True

    def current(self):
        t = self.t
        for step in self.anim.steps:
            if t < step.ms:
                return step
            t -= step.ms
        return self.anim.steps[-1]


@dataclass
class CharacterData:
    name: str
    folder: Path
    frames: dict        # name -> {"file", "anchor", "size"}
    animations: dict    # name -> Animation
    movement: dict


# Walking/running holds ONE pose; the Character class adds a smooth hop and lean.
LOCOMOTION = ("walk", "run")


def load_character_data(folder):
    """Read characters/<name>/manifest.json. Raises a clear error if broken."""
    from engine.expressions import add_expressions      # local import: avoids a cycle

    folder = Path(folder)
    manifest_path = folder / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing {manifest_path}")
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))

    frames = {}
    for fname, info in raw["frames"].items():
        if (folder / info["file"]).exists():
            frames[fname] = info
        else:
            print(f"[WARNING] frame file missing: {folder / info['file']}")

    animations = {}
    for aname, a in raw["animations"].items():
        steps = [Step(f, int(ms), int(dy)) for f, ms, dy in a["steps"]]
        if not steps or not all(s.frame in frames for s in steps):
            print(f"[WARNING] animation '{aname}' skipped (missing frames)")
            continue
        if aname in LOCOMOTION:
            steps = [Step(steps[0].frame, 400, 0)]      # one steady pose
        # walk/run are mirrored when facing left (Character decides which way is "native")
        animations[aname] = Animation(aname, steps, a["loop"], a["mirror"] or aname in LOCOMOTION)

    if "idle" not in animations:
        raise ValueError(f"{folder}: no usable 'idle' animation")
    add_expressions(folder.name, frames, animations)    # extra expressions built from the frames
    return CharacterData(raw["name"], folder, frames, animations, raw.get("movement", {}))
