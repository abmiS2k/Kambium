"""Keep contextual help and text commands inside the workspace."""

from PySide6.QtCore import QEvent, QObject, QStringListModel, Qt
from PySide6.QtGui import QTextDocumentFragment
from PySide6.QtWidgets import (
    QAbstractItemView,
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
        if kind not in (QEvent.ContextMenu, QEvent.ToolTip):
            return False
        if not isinstance(widget, QWidget) or widget.window() != self.host:
            return False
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
