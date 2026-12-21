"""Keep contextual help and text commands inside the workspace."""

from PySide6.QtCore import QEvent, QObject, QStringListModel, Qt
from PySide6.QtGui import QTextDocumentFragment
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractScrollArea,
    QApplication,
    QLineEdit,
    QPlainTextEdit,
    QWidget,
)

from .choices import ChoiceList


class Interaction(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.host = window
        QApplication.instance().installEventFilter(self)

    def eventFilter(self, widget, event):
        kind = event.type()
        if kind not in (QEvent.ContextMenu, QEvent.ToolTip, QEvent.Wheel, QEvent.Show):
            return False
        if not isinstance(widget, QWidget) or widget.window() != self.host:
            return False
        if kind == QEvent.Show:
            if isinstance(widget, QAbstractItemView):
                widget.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
                widget.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
            return False
        if kind == QEvent.Wheel:
            parent = widget.parentWidget()
            return (
                isinstance(parent, QAbstractScrollArea)
                and parent.viewport() == widget
                and smooth(parent, event)
            )
        if kind == QEvent.ToolTip:
            if self.host.job and self.host.job.isRunning():
                return True
            tip = widget.toolTip()
            view = widget.parentWidget()
            if isinstance(view, QAbstractItemView):
                tip = view.indexAt(event.pos()).data(Qt.ToolTipRole) or view.toolTip()
            if tip:
                if tip.startswith("<qt>"):
                    tip = QTextDocumentFragment.fromHtml(tip).toPlainText()
                self.host.statusBar().showMessage(tip.replace("\n", "  ·  "), 5000)
            return True
        editor = widget
        while editor and not isinstance(editor, (QLineEdit, QPlainTextEdit)):
            editor = editor.parentWidget()
        if editor and editor.isEnabled() and not self.host.choice:
            commands = [
                ("Kopieren", editor.copy),
                ("Alles auswählen", editor.selectAll),
            ]
            if not editor.isReadOnly():
                commands.extend(
                    [
                        ("Ausschneiden", editor.cut),
                        ("Einfügen", editor.paste),
                        ("Rückgängig", editor.undo),
                        ("Wiederholen", editor.redo),
                    ]
                )
            model = QStringListModel([name for name, fn in commands])
            choices = ChoiceList(
                editor, model, -1, lambda i: commands[i][1](), event.globalPos()
            )
            model.setParent(choices)
        return True


def smooth(area, event):
    """Keep native trackpad momentum. Interpolate discrete mouse wheel steps."""
    from PySide6.QtCore import QEasingCurve, QPropertyAnimation
    from PySide6.QtWidgets import QPlainTextEdit

    if event.modifiers() & Qt.ControlModifier:
        return False
    horizontal = abs(event.angleDelta().x()) > abs(event.angleDelta().y())
    bar = area.horizontalScrollBar() if horizontal else area.verticalScrollBar()
    anim = getattr(bar, "_glide", None)
    if not event.pixelDelta().isNull():
        if anim:
            anim.stop()
        return False
    delta = event.angleDelta().x() if horizontal else event.angleDelta().y()
    if not delta or not bar.maximum():
        return False
    if not anim:
        anim = bar._glide = QPropertyAnimation(bar, b"value", bar)
        anim.setDuration(155)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        bar.sliderPressed.connect(anim.stop)
    start = bar.value()
    end = anim.endValue() if anim.state() == QPropertyAnimation.State.Running else start
    unit = 1 if isinstance(area, QPlainTextEdit) and not horizontal else 20
    target = max(
        0,
        min(
            bar.maximum(),
            end - round(delta * unit * QApplication.wheelScrollLines() / 120),
        ),
    )
    anim.stop()
    if target == start:
        return False
    anim.setStartValue(start)
    anim.setEndValue(target)
    anim.start()
    event.accept()
    return True
