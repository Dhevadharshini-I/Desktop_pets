"""System tray icon (near the clock): the cats can always be controlled from here."""
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon


class Tray:
    def __init__(self, controller, pixmap, button, root):
        self.controller = controller
        self.button = button
        self.root = root
        self.icon = QSystemTrayIcon(QIcon(pixmap))
        self.icon.setToolTip("MaoMao & Jinshi")
        self.menu = QMenu()                                   # keep a reference!
        self.sleep_action = self.menu.addAction("Put both cats to sleep")
        self.sleep_action.triggered.connect(controller.toggle_sleep)
        self.pause_action = self.menu.addAction("Pause both cats")
        self.pause_action.triggered.connect(controller.toggle_pause)
        self.menu.addAction("Bring both cats to the centre").triggered.connect(controller.centre_all)
        self.menu.addSeparator()
        self.button_action = self.menu.addAction("Show the sleep button")
        self.button_action.setCheckable(True)
        self.button_action.triggered.connect(lambda on: button.set_visible(on))
        self.menu.addSeparator()
        self.menu.addAction("Exit (both cats)").triggered.connect(controller.quit)
        self.menu.aboutToShow.connect(self.refresh)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._activated)
        self.icon.show()

    def refresh(self):
        c = self.controller
        self.sleep_action.setText("Wake both cats" if c.all_asleep() else "Put both cats to sleep")
        self.pause_action.setText("Resume both cats" if c.paused else "Pause both cats")
        self.button_action.setChecked(self.button.isVisible())

    def _activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.controller.toggle_sleep()

    def hide(self):
        self.icon.hide()
