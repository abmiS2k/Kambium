"""All lists are child views, including action menus and large filtered pickers."""

from PySide6.QtCore import QEvent, QPoint, QSortFilterProxyModel, QStringListModel, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListView,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from brand import icon

from .primitives import btn, named
from .theme import DEFAULT


class ChoiceList(QFrame):
    def __init__(self, anchor, model, index, choose, point=None):
        w = anchor.window()
        if getattr(w, "choice", None):
            w.choice.dismiss()
        super().__init__(w)
        w.choice = self
        self.anchor = anchor
        self.choose = choose
        self.setObjectName("selection")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(7, 7, 7, 7)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Auswahl filtern …")
        self.search.setClearButtonEnabled(True)
        layout.addWidget(self.search)
        self.search.setVisible(model.rowCount() > 8)
        self.list = named(QListView(), "options")
        self.list.setMouseTracking(True)
        self.list.setUniformItemSizes(True)
        self.list.setTextElideMode(Qt.ElideMiddle)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(model)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.list.setModel(self.proxy)
        if index >= 0:
            self.list.setCurrentIndex(self.proxy.index(index, 0))
        layout.addWidget(self.list)
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(lambda: self.select(self.list.currentIndex()))
        self.list.clicked.connect(self.select)
        self.list.activated.connect(self.select)
        origin = anchor.mapTo(w, QPoint())
        width = min(
            w.width() - 24,
            max(
                anchor.width(),
                260,
                min(
                    480,
                    max(
                        (
                            self.list.fontMetrics().horizontalAdvance(
                                str(model.index(i, 0).data())
                            )
                            for i in range(min(40, model.rowCount()))
                        ),
                        default=0,
                    )
                    + 55,
                ),
            ),
        )
        top = origin.y() - 12
        bottom = w.height() - origin.y() - anchor.height() - 12
        height = min(
            18 + min(9, model.rowCount()) * 37 + (46 if model.rowCount() > 8 else 0),
            max(top, bottom) - 6,
        )
        x = max(12, min(origin.x(), w.width() - width - 12))
        y = (
            origin.y() + anchor.height() + 5
            if height <= bottom - 5
            else origin.y() - height - 5
        )
        if point is not None:
            pos = w.mapFromGlobal(point)
            height = min(18 + model.rowCount() * 37, w.height() - 24)
            x = max(12, min(pos.x(), w.width() - width - 12))
            y = max(12, min(pos.y(), w.height() - height - 12))
        self.setGeometry(x, y, width, height)
        self.show()
        self.raise_()
        self.list.scrollTo(self.list.currentIndex())
        (self.search if self.search.isVisible() else self.list).setFocus()
        QApplication.instance().installEventFilter(self)

    def filter(self, text):
        self.proxy.setFilterFixedString(text)
        self.list.setCurrentIndex(self.proxy.index(0, 0))

    def select(self, index):
        if index.isValid() and self.isVisible():
            i = self.proxy.mapToSource(index).row()
            self.dismiss()
            self.choose(i)

    def dismiss(self):
        if self.window().choice is not self:
            return
        QApplication.instance().removeEventFilter(self)
        self.window().choice = None
        self.hide()
        self.anchor.setFocus()
        self.deleteLater()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.KeyPress:
            if event.key() in (Qt.Key_Escape, Qt.Key_Tab, Qt.Key_Backtab):
                self.dismiss()
                return True
            if obj == self.search and event.key() == Qt.Key_Down:
                self.list.setFocus()
                return True
        if (
            kind == QEvent.Wheel
            and isinstance(obj, QWidget)
            and not self.isAncestorOf(obj)
        ):
            self.dismiss()
            return True
        if (
            kind == QEvent.MouseButtonPress
            and isinstance(obj, QWidget)
            and obj != self
            and not self.isAncestorOf(obj)
        ):
            self.dismiss()
            return True
        if (
            obj == self.window() and kind in (QEvent.Resize, QEvent.WindowDeactivate)
        ) or (obj == self.anchor and kind == QEvent.Hide):
            self.dismiss()
        return False


class Picker(QComboBox):
    def showPopup(self):
        if self.count():
            ChoiceList(self, self.model(), self.currentIndex(), self.commit)

    def setEditable(self, on):
        super().setEditable(on)
        if on:
            self.setCompleter(None)

    def commit(self, index):
        self.setCurrentIndex(index)
        self.activated.emit(index)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.showPopup()
            e.accept()
        else:
            super().mousePressEvent(e)

    def wheelEvent(self, e):
        e.ignore()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_F4) or (
            not self.isEditable() and e.key() == Qt.Key_Space
        ):
            self.showPopup()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        x, y = self.width() - 15, self.height() // 2
        painter.setPen(QColor(DEFAULT.muted))
        painter.drawLine(x - 4, y - 2, x, y + 2)
        painter.drawLine(x, y + 2, x + 4, y - 2)
        painter.end()


def menu_button(title, items, symbol, primary=False):
    b = named(QPushButton(title + "   ⌄"), "primary" if primary else "flat")
    b.setIcon(icon(symbol, DEFAULT.paper if primary else DEFAULT.accent))
    actions = [item for item in items if item]
    b.entries = QStringListModel([item[0] for item in actions], b)
    b.clicked.connect(lambda: ChoiceList(b, b.entries, -1, lambda n: actions[n][1]()))
    return b


def segments(picker):
    """Inline mutually exclusive options, backed by an existing picker."""
    widget = QWidget()
    widget.setMinimumHeight(42)
    row = QHBoxLayout(widget)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(4)
    picker.setParent(widget)
    picker.hide()
    group = QButtonGroup(widget)
    for i in range(picker.count()):
        b = btn(
            picker.itemText(i), lambda i=i: picker.setCurrentIndex(i), style="segment"
        )
        b.setCheckable(True)
        group.addButton(b, i)
        row.addWidget(b)

    def sync(i):
        if group.button(i):
            group.button(i).setChecked(True)

    picker.currentIndexChanged.connect(sync)
    sync(picker.currentIndex())
    return widget
