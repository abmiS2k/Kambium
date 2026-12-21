"""Reusable Kambium controls. Feature code owns models, callbacks and data."""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStyle,
    QStyleOptionButton,
    QTableView,
    QTreeWidget,
    QVBoxLayout,
)

from brand import symbol

from .primitives import named
from .theme import DEFAULT


def text_input(text="", *, hint=""):
    edit = QLineEdit(text)
    if hint:
        edit.setAccessibleName(hint.rstrip(" …"))
        edit.setPlaceholderText(hint)
    return edit


def search_input(hint, *, compact=False):
    edit = named(text_input(hint=hint), "filterQuery" if compact else "query")
    edit.setClearButtonEnabled(True)
    edit.addAction(symbol("search"), QLineEdit.LeadingPosition)
    edit.setMinimumHeight(DEFAULT.control_height if compact else DEFAULT.row)
    return edit


def editor(text=""):
    edit = QPlainTextEdit()
    edit.setPlainText(text)
    edit.setTabChangesFocus(True)
    return edit


def number_input(title):
    box = QSpinBox()
    box.setAccessibleName(title)
    box.setKeyboardTracking(False)
    return box


class Option(QCheckBox):
    """Keep Qt keyboard, accessibility and hit testing, draw a scalable tick."""

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.isChecked():
            return
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        rect = self.style().subElementRect(QStyle.SE_CheckBoxIndicator, opt, self)
        pen = QPen(QColor(DEFAULT.paper), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(pen)
        painter.translate(rect.center())
        painter.drawPolyline([QPointF(-4, 0), QPointF(-1, 3), QPointF(4, -3)])
        painter.end()


def option(text):
    check = Option(text)
    check.setMinimumHeight(DEFAULT.option_height)
    check.setCursor(Qt.PointingHandCursor)
    return check


def progress():
    bar = QProgressBar()
    bar.setAccessibleName("Fortschritt")
    bar.setTextVisible(False)
    return bar


def records(role="records"):
    view = named(QListWidget(), role)
    view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    view.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
    return view


def folders_tree():
    tree = named(QTreeWidget(), "folders")
    tree.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    tree.setUniformRowHeights(True)
    return tree


def data_table(model):
    table = QTableView()
    table.setModel(model)
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.setTextElideMode(Qt.ElideMiddle)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(DEFAULT.row)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
    return table


def split_view():
    split = QSplitter()
    split.setChildrenCollapsible(False)
    split.setHandleWidth(DEFAULT.field_gap)
    return split


class ScrollPage(QScrollArea):
    def __init__(self, role="desk"):
        super().__init__()
        self.setObjectName(role)
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(role != "canvas")


def surface(role="card"):
    return named(QFrame(), role)


def card_body(*, compact=False):
    card = surface()
    body = QVBoxLayout(card)
    x, y = (
        (DEFAULT.field_gap, DEFAULT.field_gap)
        if compact
        else (DEFAULT.inset, DEFAULT.section_gap + 4)
    )
    body.setContentsMargins(x, y, x, y)
    body.setSpacing(DEFAULT.section_gap)
    return card, body
