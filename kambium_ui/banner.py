from math import cos, sin

from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget

from brand import logo, symbol


def ring(p, x, y, color, scale=1):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(color))
    for i in range(1, 40):
        r = i * 6.6 * scale
        curve = QPainterPath()
        for j in range(161):
            a = j * 0.03927
            k = r * (
                1
                + 0.06 * sin(5 * a + r * 0.013)
                + 0.072 * cos(3 * a)
                + 0.025 * sin(9 * a + 0.6)
                + 0.02 * cos(7 * a + r * 0.019)
            )
            pos = QPointF(x + k * cos(a) * 1.08, y + k * sin(a))
            (curve.lineTo if j else curve.moveTo)(pos)
        p.drawPath(curve)
    p.restore()


class Banner(QWidget):
    def __init__(self, hero=False):
        super().__init__()
        self.hero = hero
        self.step = 0
        self.setFixedHeight(184 if hero else 112)

    def paintEvent(self, event):
        p = QPainter(self)
        w = self.width()
        if self.hero:
            p.fillRect(self.rect(), QColor("#f6f0e3"))
            ring(p, -35, 143, "#46a78d57")
            ring(p, w + 50, 38, "#46a78d57")
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QColor("#ded4bd"))
            p.setBrush(QColor("#fffcf4"))
            p.drawRoundedRect(w // 2 - 50, 42, 100, 100, 24, 24)
            if not self.step:
                p.drawPixmap(w // 2 - 34, 58, logo(68))
            else:
                symbol(["", "book-search", "folders"][self.step], size=62).paint(
                    p, w // 2 - 30, 62, 60, 60
                )
        else:
            ring(p, -23, 114, "#2589b695", 0.74)
        p.end()
