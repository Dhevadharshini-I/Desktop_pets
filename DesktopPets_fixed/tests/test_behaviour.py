"""Headless tests for the behaviour brain and the expressions. Run: python -m tests.test_behaviour"""
import random
from pathlib import Path

from engine.animation import load_character_data
from engine.behaviour import Brain

ROOT = Path(__file__).resolve().parent.parent
EVERYDAY = {"idle", "walk", "run", "sit", "look_around", "stretch", "tail_play"}
SEQUENCE_PARTS = {"yawn", "sleepy", "sleep", "wake_up", "stretch", "fall", "climb_pose", "hang"}


def anims_of(name):
    data = load_character_data(ROOT / "characters" / name)
    return {n: (a.total_ms, a.loop) for n, a in data.animations.items()}


def simulate(name, anims, seed, minutes=30, edge=0, pos=None, roam=True):
    brain = Brain(name, anims, random.Random(seed), roam_free=roam)
    log, t, dt = [], 0, 33
    while t < minutes * 60000:
        act = brain.tick(dt, edge, pos)
        if act:
            log.append((t, act))
        t += dt
    return log


def test_calm_without_context():
    """Left alone, a cat lives calmly: few expressions, none that need a reason."""
    forbidden = {"maomao": {"angry", "yell", "grumble", "tantrum", "giggle", "laugh", "love"},
                 "jinshi": {"giggle", "laugh", "love", "angry", "yell", "grumble", "tantrum"}}
    for name in ("maomao", "jinshi"):
        anims = anims_of(name)
        log = simulate(name, anims, seed=1, minutes=25)
        used = {a.anim for _, a in log}
        assert {"idle", "walk", "sit"} <= used, used
        assert not used & forbidden[name], (name, used & forbidden[name])
        assert not used & {"turn", "walk_up", "run_up", "nervous"}, used
        extra = [(t, a.anim) for t, a in log if a.anim not in EVERYDAY | SEQUENCE_PARTS]
        for (t1, _), (t2, _) in zip(extra, extra[1:]):             # spaced out
            assert t2 - t1 >= 55000, (name, extra)
        assert len(extra) <= 25 * 60 / 55, extra
        for a, b in zip(log, log[1:]):                              # no immediate repeats
            if a[1].anim not in ("walk", "sleep") and not b[1].drop and not a[1].drop:
                assert a[1].anim != b[1].anim or a[1].anim in ("wake_up",), (a, b)
        print(f"ok: calm life ({name}: {len(extra)} expressions in 25 min, {len(log)} actions)")


def test_moods_unlock_expressions():
    """Expressions show up when the mood fits."""
    anims = anims_of("jinshi")
    brain = Brain("jinshi", anims, random.Random(3))
    brain.mood.happy = 0.95
    brain.emote_cd = 0
    seen = set()
    for _ in range(300):
        brain.emote_cd = 0
        brain.last = None
        brain.queue.clear()
        a = brain._choose((0, 0), None)
        seen.add(a.anim)
    assert {"giggle", "love", "laugh"} & seen, seen
    anims = anims_of("maomao")
    brain = Brain("maomao", anims, random.Random(3))
    brain.mood.annoyed = 0.95
    seen = set()
    for _ in range(300):
        brain.emote_cd = 0
        brain.last = None
        seen.add(brain._choose((0, 0), None).anim)
    assert {"grumble", "angry", "yell", "sulk"} & seen, seen
    print("ok: moods unlock fitting expressions")


def test_reactions():
    mao = Brain("maomao", anims_of("maomao"), random.Random(1))
    names = [a.anim for a in mao.react("click")]
    assert names == ["surprised", "shy"], names                       # flustered first
    for _ in range(3):
        mao.clock += 500
        last = [a.anim for a in mao.react("click")]
    assert last[0] in ("yell", "angry"), last                          # poked too often
    assert mao.mood.annoyed > 0.6
    assert [a.anim for a in mao.react("greet")] == ["shy"]
    assert [a.anim for a in mao.react("greet", together=True)] == ["shy", "sit"]
    jin = Brain("jinshi", anims_of("jinshi"), random.Random(1))
    assert [a.anim for a in jin.react("click")] == ["giggle"]
    assert jin.mood.happy > 0.7
    jin.clock += 500
    assert [a.anim for a in jin.react("click")] == ["laugh"]
    jin.clock += 500
    assert [a.anim for a in jin.react("click")] == ["love"]
    assert [a.anim for a in jin.react("hover")] == ["wave"]
    assert jin.react("hover") == [], "hover has a cooldown"
    assert [a.anim for a in jin.react("greet")][0] == "wave"
    assert [a.anim for a in jin.react("woken")][0] == "yawn"
    assert jin.react("drag") == []
    print("ok: reactions to click / hover / greet / woken")


def test_moves_in_all_directions():
    anims = anims_of("jinshi")
    dirs = {(a.move, a.vmove) for _, a in simulate("jinshi", anims, seed=2) if a.anim in ("walk", "run") and not a.goto_wall}
    assert len(dirs) >= 7, dirs                                           # (nearly) all 8 directions
    floor_only = {(a.move, a.vmove) for _, a in simulate("jinshi", anims, 2, roam=False) if a.anim in ("walk", "run")}
    assert all(v == 0 for _, v in floor_only), floor_only                 # floor only = sideways only
    print("ok: all directions; floor-only mode stays sideways")


def test_climb_sequence():
    anims = anims_of("jinshi")
    log = simulate("jinshi", anims, seed=4, minutes=90)
    names = [a for _, a in log]
    starts = [i for i, a in enumerate(names) if a.goto_wall]
    assert starts, "should climb sometimes"
    i = starts[0]
    assert names[i + 1].wall == names[i].goto_wall and names[i + 1].anim == "climb_pose"
    assert names[i + 2].ceiling and names[i + 2].anim == "hang"           # Jinshi has a hang pose
    assert names[i + 3].drop
    mao = [a for _, a in simulate("maomao", anims_of("maomao"), seed=4, minutes=90)]
    j = [i for i, a in enumerate(mao) if a.goto_wall][0]
    assert mao[j + 1].wall and mao[j + 2].drop                            # no hang pose: just let go
    print("ok: climb sequences")


def test_nap_when_tired():
    for name in ("maomao", "jinshi"):
        anims = anims_of(name)
        log = simulate(name, anims, seed=3, minutes=120, pos=(0.5, 1.0))
        names = [a.anim for _, a in log]
        sleeps = [i for i, n in enumerate(names) if n == "sleep"]
        assert sleeps, f"{name} should nap when tired"
        assert log[sleeps[0]][0] >= 8 * 60000, "no napping in the first 8 minutes"
        for i in sleeps:
            assert names[i - 2:i] == ["yawn", "sleepy"], names[i - 3:i + 3]   # yawns first
            assert names[i + 1] == "wake_up" and names[i + 2] == "stretch", names[i:i + 4]
        times = [log[i][0] for i in sleeps]
        for t1, t2 in zip(times, times[1:]):
            assert t2 - t1 > 240000
        print(f"ok: {name} naps like a pet ({len(sleeps)} naps in 2 hours)")
    # a tired cat that is NOT on the floor walks down first
    brain = Brain("jinshi", anims_of("jinshi"), random.Random(1))
    brain.mood.energy = 0.1
    act = brain._choose((0, 0), (0.5, 0.3))
    assert act.anim == "walk" and act.vmove == 1, act


def test_edges():
    anims = anims_of("jinshi")
    for edge in (-1, 1):
        log = simulate("jinshi", anims, seed=5, edge=edge)
        walks = [a for _, a in log if a.anim in ("walk", "run") and a.move and not a.goto_wall]
        assert walks and all(a.move != edge for a in walks), "never walk into the side wall"
    for ey in (-1, 1):
        log = simulate("jinshi", anims, seed=5, edge=(0, ey))
        assert all(a.vmove != ey for _, a in log if a.anim in ("walk", "run") and not a.goto_wall)
    print("ok: edge avoidance")


def test_independent():
    a = [x.anim for _, x in simulate("maomao", anims_of("maomao"), seed=1)[:25]]
    b = [x.anim for _, x in simulate("jinshi", anims_of("jinshi"), seed=2)[:25]]
    assert a != b
    print("ok: independent")


def test_missing_animations():
    brain = Brain("jinshi", {"idle": (1000, True)}, random.Random(0))
    for _ in range(50):
        act = brain.tick(10000)
        assert act.anim == "idle"
    assert brain.react("click") == []
    print("ok: only idle available")


def test_busy_interrupt():
    brain = Brain("maomao", anims_of("maomao"), random.Random(0))
    brain.tick(33)
    brain.busy(5000)
    assert brain.tick(4000) is None
    assert brain.tick(2000) is not None
    brain.interrupt()
    assert brain.tick(1) is not None
    print("ok: busy/interrupt")


def test_expressions_exist():
    for name in ("maomao", "jinshi"):
        data = load_character_data(ROOT / "characters" / name)
        for need in ("giggle", "love", "sigh", "grumble", "yawn", "stretch", "confused", "curious",
                     "dizzy", "think", "startled", "angry"):
            assert need in data.animations, (name, need)
        if name == "maomao":
            assert "shy" in data.animations
        for gone in ("tantrum", "nervous"):
            assert gone not in data.animations, (name, gone)
        assert data.animations["climb_pose"].mirror
        assert data.animations["walk"].mirror and data.animations["run"].mirror
        for a in data.animations.values():
            assert a.steps and all(s.frame in data.frames for s in a.steps)
            assert all(not (s.dx and s.ms < 300) for s in a.steps), f"{name}/{a.name} shakes"
    print("ok: expressions built from existing frames (calm, no shaking)")


if __name__ == "__main__":
    test_expressions_exist()
    test_calm_without_context()
    test_moods_unlock_expressions()
    test_reactions()
    test_moves_in_all_directions()
    test_climb_sequence()
    test_nap_when_tired()
    test_edges()
    test_independent()
    test_missing_animations()
    test_busy_interrupt()
    print("ALL BEHAVIOUR TESTS PASSED")
