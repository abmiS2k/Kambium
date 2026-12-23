"""Integer slider with extra space for small batches and magnetic stops."""

from bisect import bisect_right

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSlider

from .theme import DEFAULT


class SnapSlider(QSlider):
    def __init__(self, stops, unit):
        super().__init__(Qt.Horizontal)
        self.stops = stops
        self.unit = unit
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedHeight(70)
        self.setMinimumWidth(260)
        self.setRange(1, 1)
        self.setTotal(1)
        self.valueChanged.connect(self.describe)

    def setTotal(self, total):
        total = max(1, total)
        if getattr(self, "points", None) and total == self.maximum():
            return
        self.points = sorted({1, total, *(x for x in self.stops if 1 < x < total)})
        self.setMaximum(total)
        self.describe()
        self.update()

    def describe(self):
        self.setAccessibleDescription(self.summary())

    def summary(self):
        if self.maximum() == 1:
            return "1 von 1"
        return f"{self.value():,} von {self.maximum():,} {self.unit}".replace(",", "’")

    def limit(self):
        return 0 if self.value() == self.maximum() else self.value()

    def stepWidth(self):
        return (self.width() - 48) / max(1, len(self.points) - 1)

    def pick(self, x):
        step = self.stepWidth()
        pos = min(len(self.points) - 1, max(0, (x - 24) / step))
        if abs(pos - round(pos)) * step <= min(8, step / 5):
            return self.points[round(pos)]
        i = int(pos)
        a, b = self.points[i : i + 2]
        return round(a + (b - a) * (pos - i))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.setSliderDown(True)
            self.setValue(self.pick(e.position().x()))

    def mouseMoveEvent(self, e):
        if self.isSliderDown():
            self.setValue(self.pick(e.position().x()))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.setSliderDown(False)

    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        theme = getattr(self.window(), "kambium_theme", DEFAULT)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(theme.ink))
        p.drawText(QRectF(0, 0, self.width(), 20), Qt.AlignCenter, self.summary())
        step = self.stepWidth()
        v = self.value()
        i = bisect_right(self.points, v) - 1
        fraction = (
            0
            if v == self.maximum()
            else (v - self.points[i]) / (self.points[i + 1] - self.points[i])
        )
        x = 24 + step * (i + fraction)
        for end, color in [(self.width() - 24, theme.line), (x, theme.accent)]:
            p.setPen(QPen(QColor(color), 4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(24, 34), QPointF(end, 34))
        for j, n in enumerate(self.points):
            center = 24 + j * step
            p.setPen(
                QPen(
                    QColor(theme.accent if n <= v else theme.muted),
                    6,
                    Qt.SolidLine,
                    Qt.RoundCap,
                )
            )
            p.drawPoint(QPointF(center, 34))
            if step >= 50 or j in (0, len(self.points) - 1):
                p.drawText(
                    QRectF(center - 24, 47, 48, 20),
                    Qt.AlignCenter,
                    "Alle" if n == self.maximum() else str(n),
                )
        p.setPen(
            QPen(
                QColor(theme.focus if self.hasFocus() else theme.accent),
                4 if self.hasFocus() else 2,
            )
        )
        p.setBrush(QColor(theme.paper))
        p.drawEllipse(QPointF(x, 34), 8, 8)
        p.end()
