"""The 'brain' of one pet. Pure Python (no Qt), so it can be tested headlessly.

v3 - pets with MOODS instead of random faces
---------------------------------------------
Each brain keeps four moods (0..1): happy, energy, annoyed, lonely.
* Everyday life is calm: idle, walking (sometimes followed by sitting or looking around),
  sitting, stretching, playing with the tail.
* An expression only shows up when the mood fits AND it has been a while since the last one
  (1.5-4 min), so a cat shows only a few per few minutes.
    - giggle / laugh / love  -> only when happy (after being petted or meeting the other cat)
    - grumble / angry / yell -> only when annoyed (clicked too often, dragged, poked awake)
    - yawn / sleepy -> only when tired, and a tired cat takes a proper NAP:
      yawn -> sleepy -> sleep -> wake up -> stretch (on the floor)
    - sad / sulk -> only when ignored for a very long time
* Things that happen (click, drag, drop, landing, mouse resting on the cat, the other cat
  coming close, being woken up) make the cat REACT with a fitting short scene.

Each pet owns its own Brain and random generator, so the cats are never synchronised.
The brain only DECIDES (it returns Action objects); engine/character.py carries them out.
"""
import random
from dataclasses import dataclass

# ---- everyday activities: name -> weight. Missing animations are ignored automatically.
# "climb" = walk to a screen edge, climb it, maybe crawl along the top, then let go and fall.
BASE = {
    "maomao": {"idle": 16, "walk": 24, "run": 3, "sit": 12, "look_around": 6, "stretch": 3,
               "tail_play": 3, "climb": 3},
    "jinshi": {"idle": 14, "walk": 26, "run": 5, "sit": 9, "look_around": 6, "stretch": 3,
               "tail_play": 4, "climb": 4},
}
DEFAULT_BASE = {"idle": 14, "walk": 24, "sit": 10, "look_around": 5, "stretch": 3,
                "tail_play": 3}

# ---- expressions that need a fitting mood: name -> (weight, mood, lowest, highest)
EMOTIVE = {
    "maomao": {  # grumpy, dramatic, a bit of a loner
        "grumble": (8, "annoyed", 0.35, 1.0), "angry": (6, "annoyed", 0.60, 1.0),
        "yell": (3, "annoyed", 0.85, 1.0), "sulk": (5, "annoyed", 0.30, 1.0),
        "sad_cry": (3, "lonely", 0.85, 1.0), "sigh": (3, "happy", 0.0, 1.0),
        "think": (3, "happy", 0.0, 1.0), "curious": (2, "happy", 0.0, 1.0),
        "proud": (3, "happy", 0.55, 1.0), "shy": (3, "happy", 0.60, 1.0),
        "happy": (2, "happy", 0.75, 1.0), "hum": (2, "happy", 0.65, 1.0),
        "yawn": (6, "energy", 0.0, 0.50), "sleepy": (5, "energy", 0.0, 0.40),
    },
    "jinshi": {  # sweet, friendly, curious
        "giggle": (8, "happy", 0.65, 1.0), "laugh": (4, "happy", 0.80, 1.0),
        "love": (5, "happy", 0.72, 1.0), "happy": (4, "happy", 0.65, 1.0),
        "hum": (6, "happy", 0.45, 1.0), "think": (3, "happy", 0.0, 1.0),
        "curious": (3, "happy", 0.0, 1.0), "confused": (1, "happy", 0.0, 1.0),
        "sad_cry": (6, "lonely", 0.75, 1.0), "sulk": (4, "lonely", 0.50, 1.0),
        "yawn": (6, "energy", 0.0, 0.50), "sleepy": (5, "energy", 0.0, 0.40),
    },
}

START_MOOD = {"maomao": dict(happy=0.35), "jinshi": dict(happy=0.55)}

# What things that happen do to the moods (lonely: -1 = reset)
EFFECTS = {
    "maomao": {"click": dict(annoyed=0.25, happy=0.05, lonely=-1), "drag": dict(annoyed=0.4, lonely=-1),
               "hover": dict(annoyed=0.1, lonely=-0.3), "woken": dict(annoyed=0.4),
               "greet": dict(happy=0.2, annoyed=-0.1, lonely=-1)},
    "jinshi": {"click": dict(happy=0.2, lonely=-1), "drag": dict(lonely=-1),
               "hover": dict(happy=0.1, lonely=-0.3), "woken": dict(lonely=-1),
               "greet": dict(happy=0.25, lonely=-1)},
}

REACT_COOLDOWN = {"hover": 45000, "land": 3000}        # ms before the same reaction again
EMOTE_CHANCE = 0.30                                    # per decision, once the cooldown is over
EMOTE_COOLDOWN = (90000, 240000)                       # ms between random expressions
NAP_LEVEL = 0.25                                       # energy below this -> time for a nap
MOVING = ("walk", "run", "walk_up", "run_up", "climb_pose", "hang")
RANGES = {                               # (min_ms, max_ms)
    "idle": (2000, 6000), "walk": (3000, 9000), "run": (1500, 3500),
    "sit": (5000, 14000), "sleep": (20000, 40000), "emote": (2500, 4500),
    "climb": (3000, 6500), "ceiling": (4000, 8000),
}

# Walking directions (dx, dy) and how likely each is. dy = -1 is UP the screen.
DIRECTIONS = {(1, 0): 4, (-1, 0): 4, (0, -1): 2, (0, 1): 2,
              (1, -1): 3, (-1, -1): 3, (1, 1): 3, (-1, 1): 3}


@dataclass
class Action:
    anim: str
    duration_ms: int
    move: int = 0           # -1 left, 0 none, 1 right
    vmove: int = 0          # -1 up, 0 none, 1 down
    run: bool = False
    goto_wall: int = 0      # -1/1: walk to the left/right screen edge first
    wall: int = 0           # -1/1: cling to that wall and climb (vmove says up/down)
    ceiling: bool = False   # hang from the top of the screen and crawl sideways
    drop: bool = False      # let go and fall to the floor


class Mood:
    """Four numbers between 0 and 1 that slowly change by themselves."""

    def __init__(self, happy=0.45):
        self.base_happy = happy
        self.happy, self.energy, self.annoyed, self.lonely = happy, 0.9, 0.0, 0.0

    def step(self, dt_s, moving, sleeping):
        if sleeping:
            self.energy += 0.012 * dt_s                 # a nap refills the energy
        else:
            self.energy -= (0.0004 + (0.0004 if moving else 0.0)) * dt_s
        self.annoyed -= 0.015 * dt_s                    # calms down by itself
        self.lonely += 0.0004 * dt_s                    # slowly misses attention (~30 min)
        drift = max(-0.01 * dt_s, min(0.01 * dt_s, self.base_happy - self.happy))
        self.happy += drift
        self._clamp()

    def add(self, **deltas):
        for key, delta in deltas.items():
            setattr(self, key, getattr(self, key) + delta)
        self._clamp()

    def _clamp(self):
        for key in ("happy", "energy", "annoyed", "lonely"):
            setattr(self, key, min(1.0, max(0.0, getattr(self, key))))


class Brain:
    def __init__(self, name, anims, rng=None, roam_free=True):
        """anims: dict  animation name -> (total_ms, loops)"""
        self.name = name.lower()
        self.rng = rng or random.Random()
        self.anims = dict(anims)
        self.roam_free = roam_free       # False = floor only (left/right)
        self.mood = Mood(**START_MOOD.get(self.name, {}))
        self.base = dict(BASE.get(self.name, DEFAULT_BASE))
        self.emotive = EMOTIVE.get(self.name, EMOTIVE["jinshi"])
        self.persona = "maomao" if self.name == "maomao" else "jinshi"
        self.remaining = 0.0
        self.queue = []
        self.last = None
        self.cur = "idle"                # animation of the action being carried out
        self.sleeping = False            # set by the Character for button-sleep
        self.clock = 0.0                 # ms since start
        self.emote_cd = float(self.rng.randint(*EMOTE_COOLDOWN)) / 2   # first one after a while
        self.nap_after = 0.0
        self.clicks = []
        self.react_until = {}

    # ---- control ----
    def busy(self, ms):
        """Something else (menu, drag...) took over: wait this long."""
        self.queue.clear()
        self.remaining = float(ms)

    def interrupt(self):
        """Choose something new on the next tick."""
        self.queue.clear()
        self.remaining = 0.0

    def skip(self):
        """The current action is finished early; move on to the next (queued or new)."""
        self.remaining = 0.0

    def set_sleeping(self, flag):
        self.sleeping = bool(flag)

    def tick(self, dt_ms, edge=0, pos=None):
        """edge: (ex, ey) - ex -1/1 near the left/right screen edge, ey -1 near the top,
        1 at the floor, 0 elsewhere. A plain int means ex only.
        pos: (x, y) fractions 0..1 of the walkable area (optional).
        Returns a new Action when it is time to change activity, else None."""
        self.clock += dt_ms
        self.mood.step(dt_ms / 1000.0, self.cur in MOVING, self.sleeping or self.cur == "sleep")
        self.emote_cd -= dt_ms
        self.remaining -= dt_ms
        if self.remaining > 0:
            return None
        if isinstance(edge, int):
            edge = (edge, 0)
        if self.queue:
            action = self.queue.pop(0)
            self.last = action.anim                  # so the next choice never repeats it
        else:
            action = self._choose(edge, pos)
        self.cur = action.anim
        self.remaining = float(action.duration_ms)
        return action

    # ---- reactions to things that happen ----
    def react(self, kind, together=False):
        """kind: click | drag | drop | hover | woken | land | greet.
        Updates the moods and returns a list of Actions (may be empty)."""
        if self.clock < self.react_until.get(kind, 0):
            return []
        self.react_until[kind] = self.clock + REACT_COOLDOWN.get(kind, 0)
        self.mood.add(**EFFECTS.get(self.persona, {}).get(kind, {}))
        if kind == "click":
            self.clicks = [t for t in self.clicks if self.clock - t < 6000] + [self.clock]
        acts = []
        for cands, ms in self._plan(kind, together):
            name = next((c for c in cands if c in self.anims), None)
            if name:
                acts.append(Action(name, ms))
        if acts:
            self.emote_cd = max(self.emote_cd, 20000.0)      # calm down after a reaction
            self.last = acts[-1].anim
            self.cur = acts[0].anim
        return acts

    def _plan(self, kind, together):
        n = len(self.clicks)
        if self.persona == "maomao":
            if kind == "click":
                if n <= 1:
                    return [(("surprised",), 600), (("shy",), 2600)]    # flustered
                if n == 2:
                    return [(("grumble", "angry"), 2200)]
                if n == 3:
                    return [(("angry",), 2600)]
                return [(("yell", "angry"), 2200), (("sulk", "sigh"), 3500)]
            if kind == "woken":
                return [(("angry", "grumble"), 2400)]
            if kind == "drop":
                return [(("grumble", "angry"), 2400)]
            if kind == "hover":
                return [(("grumble",), 2200)]
            if kind == "land":
                return [(("startled", "surprised"), 1000)]
            if kind == "greet":
                plan = [(("shy",), 3000)]
                return plan + [(("sit",), 8000)] if together else plan
        else:
            if kind == "click":
                if n <= 1:
                    return [(("giggle", "happy"), 2200)]
                if n == 2:
                    return [(("laugh", "giggle"), 2200)]
                if n == 3:
                    return [(("love", "affection"), 2800)]
                if n == 4:
                    return [(("giggle", "happy"), 2200)]
                return [(("dizzy", "surprised"), 2200)]
            if kind == "woken":
                return [(("yawn", "sleepy"), 2400), (("giggle", "happy"), 1800)]
            if kind == "drop":
                return [(("dizzy", "surprised"), 1800)]
            if kind == "hover":
                return [(("wave", "happy"), 2800)]
            if kind == "land":
                return [(("startled", "surprised"), 1000), (("dizzy",), 1200)]
            if kind == "greet":
                first = [(("wave", "happy"), 3000)]
                return first + [(("sit",), 8000)] if together else first + [(("giggle", "happy"), 1800)]
        return []

    # ---- decisions ----
    def _choose(self, edge, pos):
        m = self.mood
        on_floor = pos is None or pos[1] > 0.93 or not self.roam_free
        if m.energy < NAP_LEVEL and self.clock >= self.nap_after and "sleep" in self.anims:
            if on_floor:
                return self._nap()
            if "walk" in self.anims:                       # go down to the floor first
                return Action("walk", 6000, move=0, vmove=1)
        # a fitting expression (rarely)
        if self.emote_cd <= 0 and self.rng.random() < EMOTE_CHANCE:
            cand = {n: wt for n, (wt, attr, lo, hi) in self.emotive.items()
                    if n in self.anims and n != self.last and lo <= getattr(m, attr) <= hi}
            if cand:
                names = list(cand)
                pick = self.rng.choices(names, [cand[n] for n in names])[0]
                self.emote_cd = float(self.rng.randint(*EMOTE_COOLDOWN))
                self.last = pick
                total, loops = self.anims[pick]
                ms = max(int(total), self._ms("emote")) if loops else int(total) + 100
                return Action(pick, ms)
        # everyday life
        w = {k: v for k, v in self.base.items() if k in self.anims or k == "climb"}
        if "climb_pose" not in self.anims or "walk" not in self.anims or not self.roam_free:
            w.pop("climb", None)
        if edge[0] or edge[1] < 0:
            for k in ("walk", "run"):
                if k in w:
                    w[k] *= 2.5                            # get away from the wall / ceiling
        if self.last in w and len(w) > 1:
            w[self.last] = 0                               # no repeating the same thing
        names = [n for n in w if w[n] > 0]
        if not names:
            return self._make("idle", edge, pos)
        pick = self.rng.choices(names, [w[n] for n in names])[0]
        return self._make(pick, edge, pos)

    def _ms(self, kind):
        lo, hi = RANGES[kind]
        return self.rng.randint(lo, hi)

    def direction(self, edge, pos):
        """Pick a walking direction (dx, dy) that never walks INTO a screen edge."""
        ex, ey = edge
        cand = {}
        for (dx, dy), wt in DIRECTIONS.items():
            if dy and not self.roam_free:
                continue
            if (ex and dx == ex) or (ey and dy == ey):
                continue
            if ex and dx == -ex:
                wt *= 3                                    # prefer leaving the wall
            if pos and dy < 0 and pos[1] > 0.85:
                wt *= 2                                    # on the floor: often go up
            if pos and dy > 0 and pos[1] < 0.15:
                wt *= 2
            cand[(dx, dy)] = wt
        if not cand:
            return (-ex or 1, 0)
        keys = list(cand)
        return self.rng.choices(keys, [cand[k] for k in keys])[0]

    def climb_actions(self, side):
        """The planned sequence for climbing the wall on `side` (-1 left, 1 right)."""
        plan = [Action("walk", 9000, move=side, goto_wall=side),
                Action("climb_pose", self._ms("climb"), vmove=-1, wall=side)]
        if "hang" in self.anims:
            plan.append(Action("hang", self._ms("ceiling"), move=self.rng.choice((-1, 1)),
                               ceiling=True))
        plan.append(Action("fall", 400, drop=True))
        return plan

    def _nap(self):
        """A tired cat: yawn -> sleepy -> sleep -> wake up -> stretch."""
        plan = []
        if "yawn" in self.anims:
            plan.append(Action("yawn", 2800))
        if "sleepy" in self.anims:
            plan.append(Action("sleepy", 2500))
        plan.append(Action("sleep", self._ms("sleep")))
        if "wake_up" in self.anims:
            plan.append(Action("wake_up", int(self.anims["wake_up"][0]) + 100))
        if "stretch" in self.anims:
            plan.append(Action("stretch", 3000))
        self.nap_after = self.clock + 240000.0
        self.last = "sleep"
        self.queue = plan[1:]
        return plan[0]

    def _make(self, pick, edge, pos):
        self.last = pick
        if pick == "climb":
            side = (-1 if pos[0] < 0.5 else 1) if pos else self.rng.choice((-1, 1))
            first, *rest = self.climb_actions(side)
            self.queue = rest
            return first
        if pick in ("walk", "run"):
            dx, dy = self.direction(edge, pos)
            act = Action(pick, self._ms(pick), move=dx, vmove=dy, run=(pick == "run"))
            roll = self.rng.random()                       # after a walk: rest or look around
            if roll < 0.30 and "sit" in self.anims:
                self.queue.append(Action("sit", self._ms("sit")))
            elif roll < 0.50 and "look_around" in self.anims:
                self.queue.append(Action("look_around", 2800))
            return act
        if pick in ("idle", "sit"):
            return Action(pick, self._ms(pick))
        total, loops = self.anims[pick]
        if loops:
            return Action(pick, max(int(total), self._ms("emote")))
        return Action(pick, int(total) + 100)
