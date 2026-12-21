"""Nested forms replace the content of the active workspace, never the OS window."""

from PySide6.QtCore import QEvent, QEventLoop, Qt
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .primitives import btn, label, named
from .theme import DEFAULT


class FormCard(QFrame):
    """Reserve wrapped text at the actual card width before the page scrolls."""

    def event(self, event):
        result = super().event(event)
        if (
            event.type() in (QEvent.LayoutRequest, QEvent.Resize, QEvent.Show)
            and self.layout()
        ):
            target = self.layout().totalHeightForWidth(self.width())
            if target > 0 and target != self.minimumHeight():
                self.setMinimumHeight(target)
        return result


class Form(QScrollArea):
    def __init__(self, parent, title, width=560, *, guide=False):
        super().__init__(parent)
        self.host = parent.window()
        self.setObjectName("route")
        self.setWidgetResizable(True)
        self.setAccessibleName(title)
        sheet = QWidget()
        outer = QVBoxLayout(sheet)
        outer.setContentsMargins(DEFAULT.gutter, 16, DEFAULT.gutter, 16)
        card = named(
            FormCard() if width < 800 else QFrame(), "guide" if guide else "form"
        )
        card.setMaximumWidth(max(640, width + 80) if width < 800 else 1600)
        self.body = QVBoxLayout(card)
        self.body.setContentsMargins(*((0, 0, 0, 0) if guide else (DEFAULT.inset,) * 4))
        self.body.setSpacing(DEFAULT.section_gap)
        if not guide:
            self.body.addWidget(named(label(title), "subTitle"))
        outer.addWidget(card, 1 if width >= 800 else 0)
        if width < 800:
            outer.setAlignment(card, Qt.AlignHCenter)
            outer.addStretch()
        card.setMinimumWidth(min(690, width + 80))
        self.setWidget(sheet)
        self.loop = QEventLoop(self)
        self.result_code = 0
        self.hide()

    def push(self):
        w = self.host
        self.previous = w.stack.currentWidget()
        self.previous_focus = QApplication.focusWidget()
        if self.previous_focus and self.previous_focus.window() != w:
            self.previous_focus = None
        if w.choice:
            w.choice.dismiss()
        w.forms.append(self)
        w.stack.addWidget(self)
        w.stack.setCurrentWidget(self)
        w.rail.setEnabled(False)
        w.report_button.setEnabled(False)
        self.show()
        self.setFocus()
        self.verticalScrollBar().setValue(0)

    def exec(self):
        self.push()
        self.loop.exec()
        return self.result_code

    def done(self, result):
        w = self.host
        if not getattr(w, "forms", None) or w.forms[-1] is not self:
            return
        if w.choice:
            w.choice.dismiss()
        self.result_code = result
        w.forms.pop()
        w.stack.setCurrentWidget(self.previous)
        w.stack.removeWidget(self)
        w.rail.setEnabled(not w.forms)
        w.report_button.setEnabled(not w.forms)
        if self.previous_focus and self.previous_focus.isVisible():
            self.previous_focus.setFocus()
        self.loop.quit()
        self.deleteLater()

    def accept(self):
        self.done(1)

    def reject(self):
        self.done(0)


def panel(parent, title, width=510):
    form = Form(parent, title, width)
    return form, form.body


def actions(dialog, layout, text, destructive=False, cancel=True, *, submit=None):
    row = QHBoxLayout()
    row.setSpacing(10)
    row.addStretch()
    if cancel:
        back = btn("Abbrechen", dialog.reject, style="action")
        back.setProperty("footer", True)
        row.addWidget(back)
    ok = btn(
        text, submit or dialog.accept, style="danger" if destructive else "primary"
    )
    ok.setProperty("footer", True)
    row.addWidget(ok)
    layout.addLayout(row)
    return ok
