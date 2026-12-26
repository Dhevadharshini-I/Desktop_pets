"""A fake PySide6 so the Character class can be exercised without a screen.

It only checks LOGIC (movement, reactions, state changes, no crashes). It cannot check how
things really look on screen. Importing this module installs the fake PySide6.
"""
import sys
import types


class _Sig:
    def __init__(self):
        self.slots = []

    def connect(self, fn):
        self.slots.append(fn)

    def emit(self, *a):
        for fn in self.slots:
            fn(*a)


class _Any:
    """Accepts any call / attribute and returns another _Any."""
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        return _Any()

    def __call__(self, *a, **k):
        return _Any()

    def __or__(self, other):
        return self

    __ror__ = __or__


class QWidget:
    def __init__(self, *a, **k):
        self.updates = 0
        self.moved = None

    def update(self):
        self.updates += 1

    def move(self, x, y=None):
        self.moved = (x, y)

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *a, **k: _Any()


class QTimer:
    def __init__(self, *a):
        self.timeout = _Sig()
        self._ms = 0

    def start(self, ms=0):
        self._ms = ms

    def interval(self):
        return self._ms

    def setInterval(self, ms):
        self._ms = ms


class QElapsedTimer:
    def start(self):
        pass

    def restart(self):
        return 33


class QPoint:
    def __init__(self, x=0, y=0):
        self._x, self._y = x, y

    def x(self):
        return self._x

    def y(self):
        return self._y


class _Rect:
    def __init__(self, l, t, r, b):
        self.l, self.t, self.r, self.b = l, t, r, b

    def left(self): return self.l
    def top(self): return self.t
    def right(self): return self.r
    def bottom(self): return self.b
    def center(self): return QPoint((self.l + self.r) // 2, (self.t + self.b) // 2)


SCREEN = _Rect(0, 0, 1919, 1039)       # a 1920x1080 screen with a 40 px taskbar


class _Screen:
    def availableGeometry(self):
        return SCREEN


class QGuiApplication:
    @staticmethod
    def screenAt(p):
        return _Screen()

    @staticmethod
    def primaryScreen():
        return _Screen()


class QCursor:
    where = QPoint(-1000, -1000)       # tests move this

    @staticmethod
    def pos():
        return QCursor.where


class _Pixmap:
    def __init__(self, *a):
        pass

    def isNull(self): return False
    def transformed(self, *a): return self
    def scaled(self, *a): return self
    def width(self): return 10
    def height(self): return 10

    @staticmethod
    def fromImage(img):
        return _Pixmap()


class _Qt:
    def __getattr__(self, name):
        return abs(hash(name)) % 1000 + 2        # any flag is just a number


class _Menu(_Any):
    pass


def install():
    core, gui, widgets = (types.ModuleType(n) for n in ("PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"))
    qt = _Qt()
    qt.LeftButton = 1
    core.QElapsedTimer, core.QPoint, core.QTimer, core.Qt = QElapsedTimer, QPoint, QTimer, qt
    core.QDir = core.QLockFile = core.QRect = core.Signal = _Any
    gui.QColor = gui.QImage = gui.QPainter = gui.QTransform = gui.QIcon = gui.QFont = _Any
    gui.QImage = type("QImage", (_Any,), {"Format_ARGB32": 1})
    gui.QPixmap, gui.QGuiApplication, gui.QCursor = _Pixmap, QGuiApplication, QCursor
    widgets.QWidget, widgets.QMenu, widgets.QApplication = QWidget, _Menu, _Any
    widgets.QMessageBox = widgets.QSystemTrayIcon = _Any
    pkg = types.ModuleType("PySide6")
    for name, mod in (("PySide6", pkg), ("PySide6.QtCore", core), ("PySide6.QtGui", gui),
                      ("PySide6.QtWidgets", widgets)):
        sys.modules[name] = mod
    pkg.QtCore, pkg.QtGui, pkg.QtWidgets = core, gui, widgets


install()
