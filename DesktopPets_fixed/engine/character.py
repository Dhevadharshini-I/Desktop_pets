"""One desktop pet = one transparent, borderless, always-on-top window.

The pet is positioned by its FEET: (self._cx, self._fy) is the spot on screen where the
feet touch. Everything else (window corner, drawing offsets) is calculated from that.

Modes:  roam (walk anywhere on the screen) | wall (climbing a side edge)
        | ceiling (hanging from the top edge) | fall | drag

v3: click vs drag are told apart, the cat REACTS to clicks / drops / landings / the mouse
resting on it / being woken up / the other cat (see engine/behaviour.py), it can walk over
to the other cat (approach), and walking left/right is mirrored the right way round
(right-click > "Flip walking direction" if it still looks backwards).
"""
import math
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QPoint, QTimer, Qt
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QImage, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from engine import emotes
from engine.animation import Player, load_character_data
from engine.behaviour import Action, Brain
from engine.expressions import category

TICK_MS = 33                 # about 30 updates per second while moving
IDLE_TICK_MS = 100           # 10 per second while standing / sleeping (saves CPU)
GRAVITY = 2200.0             # screen pixels per second squared (when falling)
HOP_PX = 3                   # sprite pixels of hop while walking
EDGE_ZONE = 0.12             # fraction of the screen that counts as "near the edge"
CLIMB_SPEED = 45.0           # screen pixels per second on a wall
HOVER_MS = 1500              # mouse resting on a cat this long -> the cat notices
FOLLOW_MS = 25000            # give up walking to the other cat after this long
DRAG_START_PX = 6            # mouse must move this far before a click becomes a drag
LOCOMOTION_ANIMS = ("walk", "run", "walk_up", "run_up")
SIZES = (("Tiny (0.5x)", 0.5), ("Small (0.75x)", 0.75), ("Normal (1x)", 1.0),
         ("Large (1.5x)", 1.5), ("Huge (2x)", 2.0))
SPEEDS = (("Slow (0.5x)", 0.5), ("Normal (1x)", 1.0), ("Fast (2x)", 2.0))


def pretty(name):
    return name.replace("_", " ").title()


class Character(QWidget):
    def __init__(self, folder, scale=1.0, speed=1.0, home_offset=0, on_change=None, roam=True,
                 flip=True):
        super().__init__()
        self.folder_name = Path(folder).name
        self.data = load_character_data(folder)
        self.scale = float(scale)
        self.speed_factor = float(speed)
        self.home_offset = home_offset           # pixels left/right of screen centre
        self.on_change = on_change               # called as on_change(name, key, value)
        self.controller = None                   # set by main.py (tray / "both cats" actions)
        self.roam = bool(roam)                   # True = walk anywhere, False = floor only
        self.flip = bool(flip)                   # True = the walk pictures face LEFT by default
        self.facing = 1
        self.vx = 0.0                            # screen px per second, sideways
        self.vyv = 0.0                           # screen px per second, vertical (up = negative)
        self.auto = True                         # behave on their own
        self.paused = False
        self.forced_sleep = False                # "put to sleep" button / menu
        self.mode = "roam"
        self.target_wall = 0                     # -1/1 while walking to a wall to climb it
        self.wall_side = 0
        self._vy = 0.0                           # falling speed
        self._sleep_after_fall = None
        self._phase = 0.0                        # walking hop phase
        self._bob = 0                            # current hop height in screen px
        self._lean = 0.0                         # walking lean in degrees
        self._last_key = None
        self._last_pos = None
        self._last_ground = None
        self._press = None                       # mouse press position (click or drag?)
        self._press_off = (0.0, 0.0)
        self._dragging = False
        self._hover_ms = 0.0
        self._follow = None                      # another pet we are walking over to
        self._follow_stop = 100.0
        self._follow_cb = None
        self._follow_t = 0.0

        self.player = Player()
        anims = {n: (a.total_ms, a.loop) for n, a in self.data.animations.items()}
        self.brain = Brain(self.folder_name, anims, roam_free=self.roam)

        self.setWindowTitle(self.data.name)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self._build_geometry()
        self.resize(self.win_w, self.win_h)
        r = self._screen_rect()
        self._cx = float(r.center().x() + home_offset)
        self._fy = float(r.bottom() + 1)
        self._clamp_x(r)
        self.play("idle")
        self._place()

        self._elapsed = QElapsedTimer()
        self._elapsed.start()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(TICK_MS)

    # ------------------------------------------------------------ layout
    def _build_geometry(self):
        """Scaled size/anchor of every frame, and one window size that fits everything."""
        s = self.scale
        self._geo, self._pix, self._emote_pix = {}, {}, {}
        half = up = down = 0
        for name, info in self.data.frames.items():
            w, h = info["size"]
            ax, ay = info["anchor"]
            sw, sh = max(1, round(w * s)), max(1, round(h * s))
            sax, say = round(ax * s), round(ay * s)
            self._geo[name] = (sw, sh, sax, say)
            half = max(half, sax, sw - sax)
            up = max(up, say)
            down = max(down, sh - say)
        steps = [st for a in self.data.animations.values() for st in a.steps]
        dy_max = max((abs(st.dy) for st in steps), default=0)
        dx_max = max((abs(st.dx) for st in steps), default=0)
        rot_max = max([abs(st.rot) for st in steps] + [0.0]) + 5      # +5: walking lean
        sy_max = max((st.sy for st in steps), default=1.0)
        has_emote = any(st.emote for st in steps)
        self.emote_unit = max(1, round(3 * s))
        emote_room = (emotes.max_height() + 2) * self.emote_unit if has_emote else 0
        extra = round((dy_max + HOP_PX) * s)
        pad = max(4, round(6 * s))
        tilt = round(up * math.sin(math.radians(rot_max))) + round(dx_max * s) + 2
        self.half = half
        self.up_max = up
        pad_x = half + pad + tilt
        self.ox = pad_x                                   # feet position inside the window
        self.oy = up + pad + extra + emote_room + round(up * max(0.0, sy_max - 1.0))
        self.win_w = 2 * pad_x
        self.win_h = self.oy + down + pad + extra

    def _pixmap(self, frame, flipped):
        key = (frame, flipped)
        if key not in self._pix:
            info = self.data.frames[frame]
            pm = QPixmap(str(self.data.folder / info["file"]))
            if pm.isNull():
                print(f"[WARNING] could not load {info['file']}")
            else:
                if flipped:
                    pm = pm.transformed(QTransform().scale(-1, 1))
                sw, sh = self._geo[frame][:2]
                pm = pm.scaled(sw, sh, Qt.IgnoreAspectRatio, Qt.FastTransformation)  # crisp pixels
            self._pix[key] = pm
        return self._pix[key]

    def _emote_pixmap(self, name):
        if name not in self._emote_pix:
            w, h, pixels = emotes.build(name)
            u = self.emote_unit
            img = QImage(w * u, h * u, QImage.Format_ARGB32)
            img.fill(0)
            p = QPainter(img)
            for x, y, (r, g, b) in pixels:
                p.fillRect(x * u, y * u, u, u, QColor(r, g, b))
            p.end()
            self._emote_pix[name] = QPixmap.fromImage(img)
        return self._emote_pix[name]

    def _is_flipped(self):
        """Should the current picture be mirrored?"""
        anim = self.player.anim
        if anim is None:
            return False
        if anim.name in ("walk", "run"):
            return (self.facing < 0) != self.flip      # flip=True: pictures face left by default
        return anim.mirror and self.facing < 0         # e.g. the climbing picture on the right wall

    def set_flip(self, flip, notify=True):
        self.flip = bool(flip)
        self._last_key = None
        self.update()
        if notify and self.on_change:
            self.on_change(self.folder_name, "flip", self.flip)

    def set_scale(self, scale, notify=True):
        self.scale = float(scale)
        self._build_geometry()
        self.resize(self.win_w, self.win_h)
        self._last_key = self._last_pos = None
        self._place()
        self.update()
        if notify and self.on_change:
            self.on_change(self.folder_name, "scale", self.scale)

    def set_speed(self, speed):
        self.speed_factor = float(speed)
        if self.on_change:
            self.on_change(self.folder_name, "speed", self.speed_factor)

    def set_roam(self, roam, notify=True):
        self.roam = bool(roam)
        self.brain.roam_free = self.roam
        if not self.roam and self.mode in ("wall", "ceiling", "roam") and self._fy < self._ground() - 1:
            self.start_fall()
        if notify and self.on_change:
            self.on_change(self.folder_name, "roam", self.roam)

    # ------------------------------------------------------------ screen helpers
    def _screen_rect(self):
        screen = None
        if hasattr(self, "_cx"):
            screen = QGuiApplication.screenAt(QPoint(int(self._cx), int(self._fy) - 2))
        screen = screen or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _ground(self):
        return self._screen_rect().bottom() + 1

    def _bounds_x(self, r):
        return r.left() + self.half, r.right() + 1 - self.half

    def _clamp_x(self, r):
        lo, hi = self._bounds_x(r)
        self._cx = min(max(self._cx, lo), max(lo, hi))

    def _frame_of(self, anim_name):
        anim = self.data.animations.get(anim_name)
        return self._geo[anim.steps[0].frame] if anim else None

    def _wall_x(self, side, r):
        """Centre x that puts the climbing picture flush against the screen edge."""
        geo = self._frame_of("climb_pose")
        ax = geo[2] if geo else self.half
        return r.left() + ax if side < 0 else r.right() + 1 - ax

    def _place(self):
        pos = (round(self._cx) - self.ox, round(self._fy) - self.oy)
        if pos != self._last_pos:
            self._last_pos = pos
            self.move(*pos)

    def go_to_centre(self):
        r = self._screen_rect()
        self._cx = float(r.center().x() + self.home_offset)
        if self.roam:
            self._fy = float(r.center().y() + self.up_max // 2)
        else:
            self._fy = float(r.bottom() + 1)
        self._clamp_x(r)
        self.mode, self.vx, self.vyv, self.target_wall = "roam", 0.0, 0.0, 0
        self.stand()
        self._place()

    def distance_to(self, other):
        return math.hypot(other._cx - self._cx, other._fy - self._fy)

    # ------------------------------------------------------------ behaviour
    @property
    def is_sleeping(self):
        return self.forced_sleep or (self.player.anim is not None and self.player.anim.name == "sleep")

    def is_free(self):
        """True when nothing special is going on (used for cat-to-cat scenes)."""
        return (self.mode == "roam" and not self.paused and self.auto and not self.is_sleeping
                and self._follow is None and self._press is None)

    def play(self, name, restart=False):
        anim = self.data.animations.get(name)
        if anim is None:
            return False
        self.player.play(anim, restart)
        self._last_key = None
        return True

    def stand(self, name="idle", hold_ms=None):
        """Stop moving and play an animation. hold_ms stops the brain interrupting."""
        self.vx = self.vyv = 0.0
        self.target_wall = 0
        self._follow = self._follow_cb = None
        if self.mode in ("wall", "ceiling"):
            self.mode = "roam"
            self._clamp_x(self._screen_rect())
        self.play(name, restart=True)
        if hold_ms is not None:
            self.brain.busy(hold_ms)
        else:
            self.brain.interrupt()

    def face_toward(self, x):
        self.facing = 1 if x >= self._cx else -1

    def react(self, kind, face=None, together=False):
        """The cat reacts to something that happened (click, drop, land, hover, woken, greet).
        Returns True if it started a reaction."""
        if self.paused or self.mode != "roam" or self._dragging:
            return False
        if self.is_sleeping and kind != "woken":
            return False
        acts = self.brain.react(kind, together=together)
        if not acts:
            return False
        if face is not None:
            self.face_toward(face)
        first, *rest = acts
        self._follow = self._follow_cb = None
        self.apply(first)
        self.brain.queue = rest
        self.brain.remaining = float(first.duration_ms)
        return True

    def approach(self, other, stop=100.0, on_arrive=None):
        """Walk over to another pet; on_arrive() is called when we are close enough."""
        self.vx = self.vyv = 0.0
        self.target_wall = 0
        self._follow, self._follow_stop, self._follow_cb = other, float(stop), on_arrive
        self._follow_t = FOLLOW_MS

    def _fall_pose(self):
        for n in ("fall", "surprised", "idle"):
            if n in self.data.animations:
                return n

    def start_fall(self, sleep_ms=None):
        """Let go and fall to the floor (gravity)."""
        self.mode = "fall"
        self._vy = 0.0
        self.vx = self.vyv = 0.0
        self.target_wall = 0
        self._follow = self._follow_cb = None
        self._sleep_after_fall = sleep_ms
        self.play(self._fall_pose(), restart=True)
        self.brain.remaining = 600000.0              # wait for landing (queue is kept)

    def apply(self, action):
        """Carry out a decision of the brain."""
        mv = self.data.movement
        r = self._screen_rect()
        if action.drop:
            self.start_fall()
            return
        if action.anim == "sleep" and self._fy < self._ground() - 3:
            self.start_fall(sleep_ms=action.duration_ms)     # go down to the floor first
            return
        if self.mode in ("wall", "ceiling") and not (action.wall or action.ceiling):
            self.mode = "roam"
            self._clamp_x(r)
        speed = math.sqrt(self.scale)
        self.vx = self.vyv = 0.0
        self.target_wall = 0
        if action.wall:                                       # climb a wall
            self.mode, self.wall_side = "wall", action.wall
            self.facing = 1 if action.wall < 0 else -1
            self._cx = self._wall_x(action.wall, r)
            self.vyv = action.vmove * CLIMB_SPEED * speed
            self.play("climb_pose", restart=True)
            return
        if action.ceiling and "hang" in self.data.animations:   # crawl along the top edge
            self.mode = "ceiling"
            geo = self._frame_of("hang")
            self._fy = float(r.top() + geo[3])
            self.facing = action.move or 1
            self.vx = (action.move or 1) * mv.get("walk_speed", 60) * 0.6 * speed
            self.play("hang", restart=True)
            return
        base = mv.get("run_speed", 150) if action.run else mv.get("walk_speed", 60)
        name = action.anim
        if action.goto_wall:                                  # walk over to a wall
            self.target_wall = action.goto_wall
            self.facing = action.goto_wall
            self.vx = action.goto_wall * base * speed
            dist = abs(self._wall_x(action.goto_wall, r) - self._cx)
            self.brain.remaining = dist / max(1.0, abs(self.vx)) * 1000.0 + 600.0
        elif action.move or action.vmove:
            n = math.hypot(action.move, action.vmove)
            self.vx = action.move / n * base * speed
            self.vyv = action.vmove / n * base * speed
            if action.move:
                self.facing = action.move
            if action.move == 0 and action.vmove < 0 and f"{name}_up" in self.data.animations:
                name = f"{name}_up"                           # walking away from the viewer
        if not self.play(name, restart=True):
            self.play("idle", restart=True)

    def walk(self, dx, dy=0, run=False):
        """Manual command from the menu."""
        name = "run" if run and "run" in self.data.animations else "walk"
        self.apply(Action(name, 6000, move=dx, vmove=dy, run=run))
        self.brain.busy(6000)

    def climb_wall(self):
        """Manual command: walk to the nearest side wall and climb it."""
        r = self._screen_rect()
        side = -1 if self._cx < r.center().x() else 1
        first, *rest = self.brain.climb_actions(side)
        self.apply(first)
        self.brain.queue = rest

    def play_once(self, name):
        anim = self.data.animations[name]
        self.stand(name, hold_ms=max(anim.total_ms, 2500) + 300)

    # ---- sleeping ----
    def _begin_sleep(self):
        self.vx = self.vyv = 0.0
        self.mode = "roam"
        name = next((n for n in ("sleep", "sleepy", "sit", "idle") if n in self.data.animations), "idle")
        self.play(name, restart=True)
        self.brain.set_sleeping(True)
        self.brain.busy(10 ** 9)                              # sleep until woken

    def sleep_now(self):
        """The 'put to sleep' button: go to the floor if needed, then sleep until woken."""
        self.forced_sleep = True
        self.target_wall = 0
        self._follow = self._follow_cb = None
        self._sleep_after_fall = None
        if self.mode == "drag" or self.mode == "fall":
            return                                            # handled when it lands
        if self.mode in ("wall", "ceiling") or self._fy < self._ground() - 2:
            self.start_fall()
        else:
            self._begin_sleep()

    def wake_now(self):
        self.forced_sleep = False
        self.brain.set_sleeping(False)
        if self.mode == "roam":
            wake = self.data.animations.get("wake_up")
            if wake:
                self.stand("wake_up", hold_ms=wake.total_ms + 200)
            else:
                self.stand()

    # ------------------------------------------------------------ main loop
    def _tick(self):
        dt = min(self._elapsed.restart(), 100)
        if self.paused:
            self._set_rate(IDLE_TICK_MS)
            return
        r = self._screen_rect()
        ground = r.bottom() + 1
        ymin = r.top() + self.up_max
        sdt = dt * self.speed_factor
        self.player.advance(dt, self.speed_factor)
        moving = False

        if self.mode == "fall":
            self._vy += GRAVITY * dt / 1000.0
            self._fy += self._vy * dt / 1000.0
            self._clamp_x(r)
            if self._fy >= ground:
                self._fy, self._vy, self.mode = float(ground), 0.0, "roam"
                if self.forced_sleep:
                    self._begin_sleep()
                elif self._sleep_after_fall is not None:
                    self.play("sleep", restart=True)
                    self.brain.remaining = float(self._sleep_after_fall)
                    self._sleep_after_fall = None
                else:
                    self.stand()
                    self.react("land")                    # startled by the landing
        elif self.mode == "roam":
            moving = self._tick_roam(r, ground, ymin, sdt)
            self._check_hover(dt)
        elif self.mode == "wall":
            self._tick_wall(r, ground, sdt)
        elif self.mode == "ceiling":
            self._tick_ceiling(r, sdt)
        self._last_ground = ground

        walking = moving and self.mode == "roam" and self.player.anim.name in LOCOMOTION_ANIMS
        if walking:
            running = self.player.anim.name.startswith("run")
            self._phase += sdt / 1000.0 * (9.0 if running else 6.0)
            hop = 1.0 if running else 0.7
            self._bob = -round(abs(math.sin(self._phase)) * HOP_PX * hop * self.scale)
            sign = (self.vx > 0) - (self.vx < 0)
            self._lean = round((math.sin(self._phase) * 2.0 + 2.0 * sign) * 2) / 2
        else:
            self._bob, self._lean = 0, 0.0

        self._place()
        step = self.player.current()
        key = (step, self._is_flipped(), self._bob, self._lean,
               int(self.player.t // 150) if step.emote else 0)
        if key != self._last_key:
            self._last_key = key
            self.update()
        busy = moving or self.mode != "roam" or self._follow is not None or bool(step.emote)
        self._set_rate(TICK_MS if busy else IDLE_TICK_MS)

    def _set_rate(self, ms):
        if self._timer.interval() != ms:
            self._timer.setInterval(ms)

    def _check_hover(self, dt):
        """The mouse pointer rests on the cat for a moment: the cat notices it."""
        if (not self.auto or self._press is not None or self.is_sleeping
                or self._follow is not None):
            self._hover_ms = 0.0
            return
        c = QCursor.pos()
        inside = abs(c.x() - self._cx) <= self.half and self._fy - self.up_max <= c.y() <= self._fy
        self._hover_ms = self._hover_ms + dt if inside else 0.0
        if self._hover_ms > HOVER_MS:
            self._hover_ms = 0.0
            self.react("hover")

    def _tick_roam(self, r, ground, ymin, sdt):
        lo, hi = self._bounds_x(r)
        if self._last_ground is not None and abs(self._fy - self._last_ground) < 1.5:
            self._fy = float(ground)                  # standing on the floor: follow the taskbar
        self._fy = min(self._fy, float(ground))
        if not self.roam and self._fy < ground - 1:
            self.start_fall()
            return False
        if self._follow is not None:
            return self._tick_follow(lo, hi, ground, ymin, sdt)
        if self.auto:
            spanx, spany = max(1.0, hi - lo), max(1.0, ground - ymin)
            ex = -1 if self._cx - lo < EDGE_ZONE * spanx else (1 if hi - self._cx < EDGE_ZONE * spanx else 0)
            ey = -1 if self._fy - ymin < EDGE_ZONE * spany else (1 if ground - self._fy < 2 else 0)
            pos = ((self._cx - lo) / spanx, (self._fy - ymin) / spany)
            action = self.brain.tick(sdt, (ex, ey), pos)
            if action:
                self.apply(action)
                if self.mode != "roam":
                    return False
        if not (self.vx or self.vyv):
            return False
        self._cx += self.vx * sdt / 1000.0
        self._fy += self.vyv * sdt / 1000.0
        if self.target_wall:                          # walking over to a wall to climb it
            tx = self._wall_x(self.target_wall, r)
            if (self.vx > 0 and self._cx >= tx) or (self.vx < 0 and self._cx <= tx):
                self._cx = tx
                self.vx = 0.0
                self.target_wall = 0
                self.brain.skip()                     # next planned step: climb
            return True
        hit = False
        if self._cx < lo or self._cx > hi:
            self._cx = min(max(self._cx, lo), hi)
            hit = True
        if self._fy < ymin or self._fy > ground:
            self._fy = min(max(self._fy, float(ymin)), float(ground))
            hit = True
        if hit:                                       # reached an edge: stop, think again
            self.stand()
            return False
        return True

    def _tick_follow(self, lo, hi, ground, ymin, sdt):
        """Walk over to the other pet."""
        other = self._follow
        tx = min(max(other._cx, lo), hi)
        ty = other._fy if self.roam else float(ground)
        ty = min(max(ty, float(ymin)), float(ground))
        dx, dy = tx - self._cx, ty - self._fy
        dist = math.hypot(dx, dy)
        self._follow_t -= sdt
        if dist <= self._follow_stop or self._follow_t <= 0:
            cb = self._follow_cb
            self.face_toward(tx)
            self.stand()                              # also clears the follow target
            if cb and dist <= self._follow_stop + 60:
                cb()
            return False
        base = self.data.movement.get("walk_speed", 60) * math.sqrt(self.scale)
        self.vx, self.vyv = dx / dist * base, dy / dist * base
        if abs(dx) > 1:
            self.facing = 1 if dx > 0 else -1
        name = "walk_up" if (dy < 0 and abs(dy) > abs(dx) * 1.5
                             and "walk_up" in self.data.animations) else "walk"
        self.play(name)
        self._cx += self.vx * sdt / 1000.0
        self._fy += self.vyv * sdt / 1000.0
        return True

    def _tick_wall(self, r, ground, sdt):
        action = self.brain.tick(sdt, (0, 0))
        if action:
            self.apply(action)
            if self.mode != "wall":
                return
        self._cx = self._wall_x(self.wall_side, r)
        self._fy += self.vyv * sdt / 1000.0
        geo = self._frame_of("climb_pose")
        top = r.top() + (geo[3] if geo else self.up_max)
        if self._fy <= top:
            self._fy = float(top)
            self.vyv = 0.0
            self.brain.skip()                         # reached the top: next planned step
        elif self._fy >= ground:
            self._fy = float(ground)
            self.stand()

    def _tick_ceiling(self, r, sdt):
        action = self.brain.tick(sdt, (0, 0))
        if action:
            self.apply(action)
            if self.mode != "ceiling":
                return
        lo, hi = self._bounds_x(r)
        geo = self._frame_of("hang")
        self._fy = float(r.top() + (geo[3] if geo else self.up_max))
        self._cx += self.vx * sdt / 1000.0
        if self._cx <= lo or self._cx >= hi:
            self._cx = min(max(self._cx, lo), hi)
            self.vx = -self.vx
            self.facing = -self.facing

    # ------------------------------------------------------------ drawing
    def paintEvent(self, event):
        step = self.player.current()
        flipped = self._is_flipped()
        sw, sh, ax, ay = self._geo[step.frame]
        if flipped:
            ax = sw - ax
        s = self.scale
        painter = QPainter(self)
        painter.save()
        painter.translate(self.ox + round(step.dx * s), self.oy + round(step.dy * s) + self._bob)
        rot = step.rot + self._lean
        if rot:
            painter.rotate(rot)
        if step.sx != 1.0 or step.sy != 1.0:
            painter.scale(step.sx, step.sy)
        painter.drawPixmap(-ax, -ay, self._pixmap(step.frame, flipped))
        painter.restore()
        if step.emote:
            pm = self._emote_pixmap(step.emote)
            u = self.emote_unit
            bounce = round(math.sin(self.player.t / 220.0) * u)
            x = self.ox + round((sw - ax) * 0.45) - pm.width() // 2 + round(step.dx * s)
            y = self.oy + round(step.dy * s) - round(ay * step.sy) - pm.height() - u + bounce
            painter.drawPixmap(x, y, pm)

    # ------------------------------------------------------------ mouse
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            p = event.globalPosition()
            self._press = (p.x(), p.y())
            self._press_off = (p.x() - self._cx, p.y() - self._fy)
            self._dragging = False

    def _begin_drag(self):
        self._dragging = True
        self.forced_sleep = False                     # picking a cat up wakes it
        self.brain.set_sleeping(False)
        self._sleep_after_fall = None
        self.mode, self.vx, self.vyv, self.target_wall = "drag", 0.0, 0.0, 0
        pose = "hang" if "hang" in self.data.animations else (
            "surprised" if "surprised" in self.data.animations else "idle")
        self.stand(pose, hold_ms=600000)
        self.brain.react("drag")                      # being picked up annoys / does not annoy

    def mouseMoveEvent(self, event):
        if self._press is None or not (event.buttons() & Qt.LeftButton):
            return
        p = event.globalPosition()
        if not self._dragging:
            if abs(p.x() - self._press[0]) + abs(p.y() - self._press[1]) < DRAG_START_PX:
                return
            self._begin_drag()
        r = self._screen_rect()
        self._cx = p.x() - self._press_off[0]
        self._fy = min(p.y() - self._press_off[1], r.bottom() + 1)
        self._fy = max(self._fy, r.top() + self.up_max)
        self._clamp_x(r)
        self._place()

    def mouseReleaseEvent(self, event):
        if self._press is None:
            return
        was_drag = self._dragging
        self._press, self._dragging = None, False
        if was_drag:
            self._vy = 0.0
            self.mode = "roam"
            if self._fy < self._ground() - 1 and not self.roam:
                self.start_fall()                     # floor-only mode: gravity
            else:
                self.stand()                          # roam mode: stays where you put it
                self.react("drop")
        elif self.is_sleeping:                        # a click wakes a sleeping cat
            self.forced_sleep = False
            self.brain.set_sleeping(False)
            self.stand()
            self.react("woken")
        else:
            self.react("click")

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        a = menu.addAction("Behave on its own")
        a.setCheckable(True)
        a.setChecked(self.auto)
        a.triggered.connect(lambda checked: self._set_auto(checked))
        b = menu.addAction("Roam all over the screen")
        b.setCheckable(True)
        b.setChecked(self.roam)
        b.triggered.connect(lambda checked: self.set_roam(checked))
        menu.addSeparator()
        if self.is_sleeping:
            menu.addAction("Wake up").triggered.connect(self.wake_now)
        else:
            menu.addAction("Put to sleep").triggered.connect(self.sleep_now)
        if self.controller:
            label = "Wake both cats" if self.controller.all_asleep() else "Put both cats to sleep"
            menu.addAction(label).triggered.connect(self.controller.toggle_sleep)
        menu.addSeparator()
        menu.addAction("Go to centre of screen").triggered.connect(self.go_to_centre)
        menu.addAction("Stand still (idle)").triggered.connect(lambda: self.stand("idle", hold_ms=8000))
        moves = menu.addMenu("Move")
        for label, dx, dy, run in (("Walk left", -1, 0, False), ("Walk right", 1, 0, False),
                                   ("Walk up", 0, -1, False), ("Walk down", 0, 1, False),
                                   ("Run left", -1, 0, True), ("Run right", 1, 0, True)):
            moves.addAction(label).triggered.connect(
                lambda _=False, x=dx, y=dy, rn=run: self.walk(x, y, rn))
        if "climb_pose" in self.data.animations:
            moves.addAction("Climb a wall").triggered.connect(self.climb_wall)
        anims = menu.addMenu("Play animation")
        groups = {}
        for name in sorted(self.data.animations):
            if name in LOCOMOTION_ANIMS or name in ("idle", "climb_pose", "hang", "fall", "turn"):
                continue
            groups.setdefault(category(name), []).append(name)
        for cat in ("Moods", "Happy & cute", "Body & rest", "Other"):
            if cat in groups:
                sub = anims.addMenu(cat)
                for name in groups[cat]:
                    sub.addAction(pretty(name)).triggered.connect(lambda _=False, n=name: self.play_once(n))
        size = menu.addMenu("Size")
        for label, f in SIZES:
            size.addAction(label).triggered.connect(lambda _=False, v=f: self.set_scale(v))
        speed = menu.addMenu("Speed")
        for label, f in SPEEDS:
            speed.addAction(label).triggered.connect(lambda _=False, v=f: self.set_speed(v))
        fl = menu.addAction("Flip walking direction (if it walks backwards)")
        fl.setCheckable(True)
        fl.setChecked(self.flip)
        fl.triggered.connect(lambda checked: self.set_flip(checked))
        menu.addSeparator()
        quit_fn = self.controller.quit if self.controller else QApplication.quit
        menu.addAction("Exit (both cats)").triggered.connect(quit_fn)
        menu.exec(event.globalPos())

    def _set_auto(self, checked):
        self.auto = bool(checked)
        if self.auto:
            self.brain.interrupt()
        else:
            self.stand("idle", hold_ms=600000)
