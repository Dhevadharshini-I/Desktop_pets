"""A small always-on-top button: put both cats to sleep / wake them. Drag it to move it."""
from PySide6.QtCore import QPoint, QRect, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import QMenu, QWidget

W, H = 124, 30


class SleepButton(QWidget):
    clicked = Signal()

    def __init__(self, controller, settings):
        super().__init__()
        self.controller = controller
        self.settings = settings
        self._press = None
        self._moved = False
        self._hover = False
        self._asleep = False
        self.setWindowTitle("Sleep button")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(W, H)
        self.setToolTip("Put both cats to sleep / wake them (drag to move, right-click to hide)")
        self.clicked.connect(controller.toggle_sleep)
        r = QGuiApplication.primaryScreen().availableGeometry()
        x = settings.get("ui", "button_x", r.right() - W - 14)
        y = settings.get("ui", "button_y", r.bottom() - H - 14)
        self.move(self._on_screen(int(x), int(y)))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(400)

    def _on_screen(self, x, y):
        r = QGuiApplication.primaryScreen().availableGeometry()
        return QPoint(min(max(x, r.left()), r.right() - W), min(max(y, r.top()), r.bottom() - H))

    def _refresh(self):
        asleep = self.controller.all_asleep()
        if asleep != self._asleep:
            self._asleep = asleep
            self.update()

    def set_visible(self, visible, notify=True):
        self.setVisible(visible)
        if notify:
            self.settings.set("ui", "show_button", bool(visible))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        base = QColor(70, 62, 120) if self._asleep else QColor(40, 36, 78)
        if self._hover:
            base = base.lighter(130)
        p.setBrush(base)
        p.setPen(QColor(255, 255, 255, 200))
        p.drawRoundedRect(1, 1, W - 2, H - 2, 14, 14)
        p.setPen(QColor(255, 255, 255))
        p.setFont(QFont("Segoe UI", 9, QFont.Bold))
        p.drawText(QRect(0, 0, W, H), Qt.AlignCenter, "Wake both" if self._asleep else "Zz  Sleep both")

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._moved = False

    def mouseMoveEvent(self, event):
        if self._press is not None and event.buttons() & Qt.LeftButton:
            target = event.globalPosition().toPoint() - self._press
            if self._moved or (target - self.pos()).manhattanLength() > 4:
                self._moved = True
                self.move(self._on_screen(target.x(), target.y()))

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._press is not None:
            self._press = None
            if self._moved:
                self.settings.set("ui", "button_x", self.x())
                self.settings.set("ui", "button_y", self.y())
            else:
                self.clicked.emit()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction("Hide this button (bring it back from the tray icon)").triggered.connect(
            lambda: self.set_visible(False))
        menu.exec(event.globalPos())
