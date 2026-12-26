"""Actions that affect BOTH cats (sleep button, tray menu, right-click menu) and the little
social life between them: every minute or two one cat walks over to the other, they greet
each other (Jinshi waves, MaoMao gets flustered) and sometimes sit together for a while."""
import random
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

MEET_DIST = 180.0                 # screen pixels: closer than this counts as "next to each other"
FIRST_MEET_S = (40, 90)           # first get-together after start
NEXT_MEET_S = (90, 220)           # seconds between get-togethers


class PetController:
    def __init__(self, pets):
        self.pets = pets
        self.paused = False
        self.tray = None                 # set by main.py
        self.rng = random.Random()
        self.next_social = time.monotonic() + self.rng.uniform(*FIRST_MEET_S)
        self._timer = QTimer()
        self._timer.timeout.connect(self._social)
        self._timer.start(1500)

    def all_asleep(self):
        return bool(self.pets) and all(p.is_sleeping for p in self.pets)

    def sleep_all(self):
        for p in self.pets:
            p.sleep_now()

    def wake_all(self):
        for p in self.pets:
            p.wake_now()

    def toggle_sleep(self):
        if self.all_asleep():
            self.wake_all()
        else:
            self.sleep_all()

    def toggle_pause(self):
        self.paused = not self.paused
        for p in self.pets:
            p.paused = self.paused

    def centre_all(self):
        for p in self.pets:
            p.go_to_centre()

    # ---- the cats meet ----
    def _social(self):
        if self.paused or len(self.pets) < 2:
            return
        a, b = self.pets[0], self.pets[1]
        if not (a.is_free() and b.is_free()) or time.monotonic() < self.next_social:
            return
        if a.distance_to(b) < MEET_DIST:
            self.meet(a, b)
            return
        # the friendly one (the last in the list: Jinshi) usually walks over; sometimes the other
        mover, other = (b, a) if self.rng.random() < 0.75 else (a, b)
        mover.approach(other, stop=MEET_DIST * 0.7, on_arrive=lambda: self.meet(mover, other))

    def meet(self, a, b):
        if not (a.is_free() and b.is_free()):
            return                              # one is climbing etc.: try again later
        self.next_social = time.monotonic() + self.rng.uniform(*NEXT_MEET_S)
        together = self.rng.random() < 0.4              # sometimes they sit down side by side
        a.react("greet", face=b._cx, together=together)
        b.react("greet", face=a._cx, together=together)

    def quit(self):
        if self.tray is not None:
            self.tray.hide()
        QApplication.quit()
