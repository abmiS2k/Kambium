from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from brand import symbol

from .theme import DEFAULT


def named(widget, name):
    widget.setObjectName(name)
    return widget


def caption(text=""):
    box = QLabel(text)
    box.setTextFormat(Qt.PlainText)
    return box


def label(text):
    box = QLabel()
    box.setTextFormat(Qt.PlainText)
    box.setText(text)
    box.setWordWrap(True)
    return box


def btn(text, fn=None, ic=None, style="plain"):
    b = named(QPushButton(text), style)
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    if ic:
        b.setIcon(
            symbol(
                ic,
                DEFAULT.paper
                if style == "primary"
                else DEFAULT.rail_icon
                if style == "railButton"
                else DEFAULT.ink,
            )
        )
        b.setIconSize(QSize(18, 18))
    if fn is not None:
        b.clicked.connect(lambda: fn())
    return b


def page(title):
    widget = named(QWidget(), "desk")
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(DEFAULT.gutter, 30, DEFAULT.gutter, 22)
    layout.setSpacing(16)
    head = QHBoxLayout()
    head.addWidget(named(QLabel(title), "pageTitle"))
    head.addStretch()
    layout.addLayout(head)
    return widget, layout, head


def task(layout, ic, title, description, action, fn):
    frame = named(QFrame(), "card")
    line = QHBoxLayout(frame)
    line.setContentsMargins(21, 16, 21, 16)
    line.setSpacing(18)
    tile = named(QLabel(), "tile")
    tile.setFixedSize(48, 48)
    tile.setAlignment(Qt.AlignCenter)
    tile.setPixmap(symbol(ic, size=26).pixmap(26, 26))
    line.addWidget(tile)
    text = QVBoxLayout()
    text.addWidget(named(QLabel(title), "subtitle"))
    frame.description = named(label(description), "muted")
    text.addWidget(frame.description)
    line.addLayout(text, 1)
    frame.action = btn(action, fn, style="action")
    line.addWidget(frame.action)
    layout.addWidget(frame)
    return frame


class ImagePane(QWidget):
    """Scrollable, width-fitted image with independent zoom for side-by-side review."""

    def __init__(self, image):
        super().__init__()
        self.image = image
        self.factor = 1.0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        toolbar = QHBoxLayout()
        toolbar.addWidget(named(QLabel("Original"), "subtitle"))
        toolbar.addStretch()
        for name, icon, scale in [
            ("Verkleinern", "minus", 0.8),
            ("Breite einpassen", "fold-horizontal", 0),
            ("Vergrössern", "plus", 1.25),
        ]:
            button = btn("", lambda n=scale: self.zoom(n), icon)
            button.setToolTip(name)
            button.setAccessibleName(name)
            toolbar.addWidget(button)
        layout.addLayout(toolbar)
        self.viewport = named(QScrollArea(), "canvas")
        self.viewport.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.display = PageImage()
        self.viewport.setWidget(self.display)
        layout.addWidget(self.viewport, 1)

    def zoom(self, n):
        self.factor = min(5, max(0.5, self.factor * n)) if n else 1
        width = min(4000, int(max(100, self.viewport.width() - 16) * self.factor))
        scaled = self.image.scaledToWidth(
            min(width * 2, self.image.width()), Qt.SmoothTransformation
        )
        scaled.setDevicePixelRatio(scaled.width() / width)
        self.display.setPixmap(scaled)
        self.display.resize(scaled.deviceIndependentSize().toSize())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.zoom(1)


class PageImage(QLabel):
    """Keep the actual render, even on a display with a different pixel ratio."""

    def __init__(self):
        super().__init__()
        self.source_image = None

    def clear(self):
        self.source_image = None
        super().clear()

    def setPixmap(self, pixmap):
        super().clear()
        self.source_image = pixmap
        self.update()

    def pixmap(self):
        return self.source_image if self.source_image is not None else super().pixmap()

    def paintEvent(self, event):
        if self.source_image is None:
            return super().paintEvent(event)
        from PySide6.QtGui import QPainter

        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(self.rect(), self.source_image)
        painter.end()
