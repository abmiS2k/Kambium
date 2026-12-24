"""In-window walkthrough. The highlighted control stays visible but read-only."""

from PySide6.QtCore import QEvent, QEventLoop, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from .primitives import btn, label, named
from .theme import DEFAULT


class Spotlight(QWidget):
    def __init__(self, host, steps, activate):
        super().__init__(host)
        self.host = host
        self.steps = steps
        self.activate = activate
        self.loop = QEventLoop(self)
        self.index = 0
        self.done = False
        self.hole = QRect()
        self.setAccessibleName("Schnellstart")
        self.card = named(QFrame(self), "guide")
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(10)
        self.count = named(label(""), "kicker")
        self.title = named(label(""), "subTitle")
        self.detail = named(label(""), "body")
        for widget in (self.count, self.title, self.detail):
            layout.addWidget(widget)
        row = QHBoxLayout()
        self.skip = btn("Beenden", self.reject, style="flat")
        self.back = btn("Zurück", self.previous)
        self.go = btn("Weiter", self.advance, style="primary")
        row.addWidget(self.skip)
        row.addStretch()
        row.addWidget(self.back)
        row.addWidget(self.go)
        layout.addSpacing(6)
        layout.addLayout(row)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.position)
        self.timer.setInterval(120)

    def start(self):
        self.setGeometry(self.host.rect())
        self.host.forms.append(self)
        app = QApplication.instance()
        app.installEventFilter(self)
        try:
            self.show()
            self.raise_()
            self.visit(0)
            self.timer.start()
            self.loop.exec()
        finally:
            self.timer.stop()
            app.removeEventFilter(self)
            self.host.forms.remove(self)
            self.hide()
            self.deleteLater()
        return self.done

    def reject(self):
        self.loop.quit()

    def previous(self):
        if self.index:
            self.visit(self.index - 1)

    def advance(self):
        if self.index + 1 < len(self.steps):
            self.visit(self.index + 1)
        else:
            self.done = True
            self.loop.quit()

    def visit(self, index):
        self.index = index
        section, target, title, detail = self.steps[index]
        self.activate(section)
        self.target = target
        self.count.setText(f"SCHNELLSTART    {index + 1:02} / {len(self.steps):02}")
        self.title.setText(title)
        self.detail.setText(detail)
        self.back.setEnabled(index > 0)
        self.go.setText("Zur Bibliothek" if index == len(self.steps) - 1 else "Weiter")
        self.go.setFocus()
        self.position()
        QTimer.singleShot(0, self, self.position)

    def position(self):
        if not self.isVisible():
            return
        self.setGeometry(self.host.rect())
        target = self.target()
        if not isValid(target) or not target.isVisible():
            target = self.host.links[self.steps[self.index][0]]
        parent = target.parentWidget()
        while parent and parent != self.host:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(target, 12, 18)
            parent = parent.parentWidget()
        hole = target.rect().translated(target.mapTo(self.host, QPoint()))
        hole = hole.adjusted(-5, -5, 5, 5).intersected(self.rect())
        if self.hole != hole:
            self.hole = hole
            self.update()
        width = min(self.width() - 24, max(396, self.card.minimumSizeHint().width()))
        height = self.card.layout().totalHeightForWidth(width)
        height = max(height, self.card.minimumSizeHint().height())
        cx = hole.center().x() - width // 2
        cy = hole.center().y() - height // 2
        x = max(12, min(cx, self.width() - width - 12))
        y = max(12, min(cy, self.height() - height - 12))
        options = [
            (x, hole.bottom() + 18),
            (x, hole.top() - height - 18),
            (hole.right() + 18, y),
            (hole.left() - width - 18, y),
        ]
        for left, top in options:
            if (
                10 <= left <= self.width() - width - 10
                and 10 <= top <= self.height() - height - 10
            ):
                break
        else:
            left = x
            top = (
                12
                if hole.center().y() > self.height() / 2
                else self.height() - height - 12
            )
        self.card.setGeometry(left, top, width, height)

    def paintEvent(self, event):
        theme = getattr(self.host, "kambium_theme", DEFAULT)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        mask = QPainterPath()
        mask.addRect(QRectF(self.rect()))
        cut = QPainterPath()
        cut.addRoundedRect(QRectF(self.hole), theme.radius, theme.radius)
        tint = QColor(theme.rail_end)
        tint.setAlpha(181)
        p.fillPath(mask.subtracted(cut), tint)
        p.setPen(QPen(QColor(theme.ivory), 2))
        p.drawPath(cut)
        p.end()

    def eventFilter(self, obj, event):
        kind = event.type()
        if obj == self.host and kind == QEvent.Resize:
            self.position()
        if kind not in (
            QEvent.ShortcutOverride,
            QEvent.KeyPress,
            QEvent.Wheel,
            QEvent.DragEnter,
            QEvent.Drop,
        ):
            return False
        if not isinstance(obj, QWidget) or obj.window() != self.host:
            return False
        if kind == QEvent.ShortcutOverride:
            event.accept()
            return True
        if kind != QEvent.KeyPress:
            return True
        key = event.key()
        if key == Qt.Key_Escape:
            self.reject()
        elif key == Qt.Key_Left:
            self.previous()
        elif key == Qt.Key_Right:
            self.advance()
        elif key in (Qt.Key_Tab, Qt.Key_Backtab):
            buttons = [b for b in (self.skip, self.back, self.go) if b.isEnabled()]
            i = buttons.index(obj) if obj in buttons else 0
            buttons[
                (
                    i
                    + (
                        -1
                        if key == Qt.Key_Backtab or event.modifiers() & Qt.ShiftModifier
                        else 1
                    )
                )
                % len(buttons)
            ].setFocus()
        elif key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and obj in (
            self.skip,
            self.back,
            self.go,
        ):
            obj.click()
        return True
