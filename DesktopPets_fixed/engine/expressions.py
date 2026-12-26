"""Extra expressions, built from the frames that already exist (no new art needed).

Each expression re-uses existing frames and adds tilt, hops, squash/stretch and little
floating pictures (hearts, sweat drops, ...). Pure Python, so it is testable.

A step is written  S(frames, ms, ...)  where `frames` is a list of frame names to try in
order: the first one the character really has is used (so one table works for both cats).
Animations whose frames are missing are skipped. Animations a character already has in its
manifest are kept, EXCEPT the ones listed in OVERRIDES (calmer replacements).

v3: no more shaking/jittering expressions (tantrum, nervous and the shaking grumble are
gone) - they looked annoying. When a cat shows an expression is decided in
engine/behaviour.py (only when it makes sense), not here.
"""
from engine.animation import Animation, Step


def S(frames, ms, dy=0, dx=0, rot=0.0, sx=1.0, sy=1.0, emote=""):
    frames = (frames,) if isinstance(frames, str) else tuple(frames)
    return frames, ms, dict(dy=dy, dx=dx, rot=rot, sx=sx, sy=sy, emote=emote)


# name: (loops, [steps])      -- shared by both cats (frame choices adapt automatically)
SHARED = {
    # happy things: clear open-mouth frame + hops + sparkles
    "giggle": (True, [S(("excited", "idle"), 170, dy=-3, emote="sparkle"),
                      S("idle", 170, emote="sparkle")]),
    "laugh": (True, [S(("excited", "idle"), 140, dy=-5, emote="sparkle"),
                     S(("excited", "idle"), 140, dy=-1, emote="sparkle")]),
    "love": (True, [S(("affection", "closed", "idle"), 600, emote="heart"),
                    S(("affection", "closed", "idle"), 600, dy=-2, emote="heart")]),
    "hum": (True, [S("idle", 600, rot=-3, emote="note"),
                   S(("swish", "idle"), 600, dy=-1, rot=3, emote="note")]),
    "proud": (True, [S("idle", 600, sy=1.05, emote="sparkle"), S("idle", 600, emote="sparkle")]),
    # calm / thinking things
    "think": (True, [S(("idle2", "idle"), 800, rot=-3, emote="dots"),
                     S(("idle2", "idle"), 800, rot=3, emote="dots")]),
    "sigh": (True, [S(("closed", "sleepy"), 700, emote="puff"),
                    S(("rest", "sit", "closed"), 800, sx=1.03, sy=0.96, emote="puff")]),
    "look_around": (True, [S("idle", 600, rot=-6), S(("idle2", "idle"), 500),
                           S("idle", 600, rot=6), S(("idle2", "idle"), 500)]),
    "tail_play": (True, [S(("swish", "idle"), 250, rot=-2), S(("idle2", "idle"), 250, rot=2)]),
    # sleepy things
    "stretch": (True, [S("idle", 500), S("idle", 600, sx=0.96, sy=1.09),
                       S("idle", 500, sx=0.96, sy=1.09),
                       S(("closed", "idle"), 500, sx=1.04, sy=0.95)]),
    "yawn": (True, [S(("closed", "sleepy"), 500, sx=0.97, sy=1.04),
                    S(("closed", "sleepy"), 900, sx=0.96, sy=1.06),
                    S(("rest", "sit", "closed"), 500, sx=1.03, sy=0.96, emote="zz")]),
    # upset / mild (no shaking)
    "grumble": (True, [S(("idle2", "idle"), 800, emote="puff"),
                       S(("sulk", "idle2", "idle"), 700, rot=-2, emote="puff")]),
    "sulk": (True, [S(("sulk", "rest", "idle2"), 900, rot=-3),
                    S(("sulk", "rest", "idle2"), 900, rot=-3, sy=0.98, emote="puff")]),
    "sob": (True, [S("cry", 500), S("cry", 500, dy=1)]),
    # surprise / dizzy (reactions to things that happen)
    "startled": (False, [S("surprised", 120, dy=-10), S("surprised", 160, dy=-6),
                         S("surprised", 700)]),
    "dizzy": (True, [S(("closed", "idle"), 450, rot=-7, emote="stars"),
                     S(("closed", "idle"), 450, rot=7, emote="stars")]),
}

# only for one character (used when that character lacks the animation)
PER_CHARACTER = {
    "maomao": {
        "confused": (True, [S("idle2", 700, rot=-5, emote="question"),
                            S("idle2", 700, rot=5, emote="question")]),
        "curious": (True, [S("idle", 600, dy=-1, rot=8, emote="question"),
                           S("idle", 600, emote="question")]),
        "happy": (True, [S("excited", 300, dy=-3, emote="sparkle"),
                         S("idle", 300, emote="sparkle")]),
    },
    "jinshi": {
        "walk_up": (True, [S("back", 400)]),       # walking away from the viewer (up the screen)
        "run_up": (True, [S("back", 400)]),
    },
}

# Calmer replacements that REPLACE the manifest version of the same name
OVERRIDES = {
    "maomao": {
        # no more fast flicker between two angry pictures: slow, with a little anger mark
        "angry": (True, [S("angry", 700, emote="anger"), S("angry2", 700, dy=-1, emote="anger")]),
        "yell": (True, [S("yell", 500, dy=-2, emote="anger"), S("angry2", 500, emote="anger")]),
        # flustered / embarrassed (used when Jinshi comes close)
        "shy": (True, [S("affection", 800, emote="sweat"),
                       S(("closed", "affection"), 600, emote="sweat")]),
    },
    "jinshi": {
        "angry": (True, [S("angry", 800, emote="anger"), S("angry", 800, dy=-1, emote="anger")]),
    },
}

# Pictures for the "Play animation" menu
CATEGORIES = {
    "Moods": ("angry", "yell", "grumble", "sad_cry", "sob", "sulk", "sigh", "surprised",
              "startled", "confused", "curious", "dizzy", "shy", "think"),
    "Happy & cute": ("happy", "excited", "giggle", "laugh", "love", "affection", "proud", "hum",
                     "wave"),
    "Body & rest": ("sit", "sleep", "sleepy", "yawn", "stretch", "look_around", "tail_play",
                    "peek", "wake_up"),
}


def category(name):
    for cat, names in CATEGORIES.items():
        if name in names:
            return cat
    return "Other"


def _resolve(frames, spec):
    names, ms, fx = spec
    for n in names:
        if n in frames:
            return Step(n, ms, **fx)
    return None


def _build(frames, loop, specs, name):
    steps = [_resolve(frames, s) for s in specs]
    if not steps or any(s is None for s in steps):
        return None
    return Animation(name, steps, loop, False)


def add_expressions(char_name, frames, animations):
    """Add the extra expressions to `animations` (a dict) in place; returns the added names."""
    key = char_name.lower()
    table = dict(SHARED)
    table.update(PER_CHARACTER.get(key, {}))
    added = []
    for name, (loop, specs) in table.items():
        if name in animations:
            continue
        anim = _build(frames, loop, specs, name)
        if anim:
            animations[name] = anim
            added.append(name)
    for name, (loop, specs) in OVERRIDES.get(key, {}).items():
        anim = _build(frames, loop, specs, name)
        if anim:
            animations[name] = anim
    if "climb_pose" in animations:          # the climb picture is drawn for the LEFT wall;
        animations["climb_pose"].mirror = True   # it is mirrored on the right wall
    return added
