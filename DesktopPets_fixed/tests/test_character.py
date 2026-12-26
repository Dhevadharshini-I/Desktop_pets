"""Smoke test of the Character class with a FAKE PySide6 (see qt_stub.py).
Run: python -m tests.test_character

Checks the logic only (no crashes, reactions, following, sleeping, falling, walking
directions). It does NOT check how the cats look on a real screen.
"""
from tests import qt_stub                      # installs the fake PySide6 (must come first)
from pathlib import Path

from engine.character import Character
from ui.controller import PetController

ROOT = Path(__file__).resolve().parent.parent


class Ev:
    def __init__(self, x, y, button=1):
        self._p, self._b = qt_stub.QPoint(x, y), button

    def button(self): return self._b
    def buttons(self): return self._b
    def globalPosition(self): return self._p
    def globalPos(self): return self._p


def make(name, offset):
    return Character(ROOT / "characters" / name, home_offset=offset)


def run(pets, seconds, hook=None):
    for i in range(int(seconds * 1000 / 33)):
        for p in pets:
            p._tick()
            p.paintEvent(None)
        if hook:
            hook(i)


def click(pet):
    pet.mousePressEvent(Ev(pet._cx, pet._fy - 10))
    pet.mouseReleaseEvent(Ev(pet._cx, pet._fy - 10))


def test_run_ten_minutes():
    qt_stub.QCursor.where = qt_stub.QPoint(-1000, -1000)
    mao, jin = make("maomao", -110), make("jinshi", 110)
    ctl = PetController([mao, jin])
    for p in (mao, jin):
        p.controller = ctl
    seen = {mao: set(), jin: set()}
    r = qt_stub.SCREEN

    def hook(i):
        for p in (mao, jin):
            seen[p].add(p.player.anim.name)
            assert r.left() <= p._cx <= r.right() + 1, (p.folder_name, p._cx)
            assert r.top() <= p._fy <= r.bottom() + 1, (p.folder_name, p._fy)
        if i % 45 == 0:
            ctl._social()
    run([mao, jin], 600, hook)
    for p in (mao, jin):
        assert len(seen[p]) >= 5, (p.folder_name, seen[p])
    print("ok: 10 virtual minutes, both cats stay on screen;", {p.folder_name: len(s) for p, s in seen.items()})


def test_walk_direction_flip():
    jin = make("jinshi", 0)
    jin.walk(1)
    jin._tick()
    assert jin.player.anim.name == "walk" and jin.facing == 1
    assert jin.flip and jin._is_flipped(), "flip=True: pictures face left, so moving right mirrors them"
    jin.set_flip(False)
    assert not jin._is_flipped()
    jin.walk(-1)
    jin._tick()
    assert jin.facing == -1 and jin._is_flipped()
    jin.set_flip(True)
    assert not jin._is_flipped()
    jin.play("idle")
    assert not jin._is_flipped()
    print("ok: walking pictures mirror the right way round (and the flip switch works)")


def test_click_drag_hover():
    qt_stub.QCursor.where = qt_stub.QPoint(-1000, -1000)
    mao, jin = make("maomao", -110), make("jinshi", 110)
    run([mao, jin], 1)
    click(mao)                                              # a simple click = reaction, no drag
    assert mao.mode == "roam" and mao.player.anim.name == "surprised", mao.player.anim.name
    run([mao], 1)
    assert mao.player.anim.name == "shy", mao.player.anim.name
    run([mao], 6)
    for _ in range(4):
        click(mao)
        run([mao], 0.3)
    assert mao.player.anim.name in ("yell", "angry", "sulk"), mao.player.anim.name
    click(jin)
    assert jin.player.anim.name == "giggle", jin.player.anim.name
    # drag and drop
    jin.mousePressEvent(Ev(jin._cx, jin._fy - 10))
    jin.mouseMoveEvent(Ev(jin._cx + 80, jin._fy - 300))
    assert jin.mode == "drag" and jin._dragging
    jin.mouseReleaseEvent(Ev(0, 0))
    assert jin.mode == "roam" and jin.player.anim.name in ("dizzy", "surprised"), jin.player.anim.name
    y_dropped = jin._fy
    run([jin], 1)
    assert abs(jin._fy - y_dropped) < 150, "roam mode: stays where it was dropped"
    # floor-only mode: falls and is startled by the landing
    jin.set_roam(False)
    run([jin], 3)
    assert jin._fy >= qt_stub.SCREEN.bottom(), jin._fy
    # mouse resting on the cat
    jin.set_roam(True)
    jin.stand()
    jin.brain.clock += 100000
    qt_stub.QCursor.where = qt_stub.QPoint(jin._cx, jin._fy - 30)
    run([jin], 2.5)
    qt_stub.QCursor.where = qt_stub.QPoint(-1000, -1000)
    assert jin.brain.mood.happy > 0.55, jin.brain.mood.happy
    print("ok: click / drag / drop / landing / hover reactions")


def test_sleep_and_wake():
    jin = make("jinshi", 0)
    jin.sleep_now()
    run([jin], 1)
    assert jin.is_sleeping and jin.player.anim.name == "sleep"
    click(jin)                                              # a click wakes her
    assert not jin.is_sleeping and jin.player.anim.name in ("yawn", "sleepy")
    jin.go_to_centre()
    jin.sleep_now()                                         # from mid-screen: goes to the floor first
    run([jin], 3)
    assert jin.is_sleeping and jin._fy >= qt_stub.SCREEN.bottom()
    jin.wake_now()
    assert not jin.is_sleeping
    print("ok: sleep / wake / click-to-wake")


def test_tired_cat_naps():
    jin = make("jinshi", 0)
    jin.brain.mood.energy = 0.1
    names = set()
    energy = []

    def watch(i):
        names.add(jin.player.anim.name)
        energy.append(jin.brain.mood.energy)

    run([jin], 150, watch)
    assert {"yawn", "sleep", "wake_up"} <= names, names
    assert max(energy) > 0.3, max(energy)      # the nap refilled it
    print("ok: a tired cat goes to the floor, yawns, sleeps, wakes up and stretches")


def test_cats_meet():
    qt_stub.QCursor.where = qt_stub.QPoint(-1000, -1000)
    mao, jin = make("maomao", -700), make("jinshi", 700)
    ctl = PetController([mao, jin])
    for p in (mao, jin):
        p.controller = ctl
    ctl.next_social = 0
    names = {mao: set(), jin: set()}
    mind = [10 ** 6]

    def hook(i):
        for p in (mao, jin):
            names[p].add(p.player.anim.name)
        mind[0] = min(mind[0], mao.distance_to(jin))
        if i % 45 == 0:
            ctl._social()
    run([mao, jin], 90, hook)
    assert mind[0] < 200, f"one cat should walk over to the other (closest {mind[0]:.0f}px)"
    assert "wave" in names[jin] or "giggle" in names[jin], names[jin]
    assert "shy" in names[mao], names[mao]
    print(f"ok: cats meet (closest {mind[0]:.0f}px): Jinshi {sorted(names[jin] & {'wave','giggle','sit'})}, MaoMao {sorted(names[mao] & {'shy','sit'})}")


def test_climb_and_fall():
    jin = make("jinshi", 0)
    jin.climb_wall()
    modes = set()
    run([jin], 120, lambda i: modes.add(jin.mode))
    assert {"wall", "ceiling", "fall"} <= modes, modes
    print("ok: climb -> ceiling -> fall")


if __name__ == "__main__":
    test_walk_direction_flip()
    test_click_drag_hover()
    test_sleep_and_wake()
    test_tired_cat_naps()
    test_cats_meet()
    test_climb_and_fall()
    test_run_ten_minutes()
    print("ALL CHARACTER TESTS PASSED (logic only, fake screen)")
