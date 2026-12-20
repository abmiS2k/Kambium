from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QWidget,
)

from brand import draw, icon

STYLE = """
QWidget { color:#213c31; font-size:13px; selection-background-color:#175437; selection-color:white }
QMainWindow,QDialog,QWidget#left,QWidget#reader,QStatusBar {background:#fffefa}
QWidget#top {background:#faf4e6; border-bottom:1px solid #dedacc}
QLabel#word {font-family:"Georgia","Times New Roman","Liberation Serif"; font-size:34px; font-weight:500; color:#093820}
QLabel#heading {font-family:"Georgia","Times New Roman","Liberation Serif"; font-size:26px; color:#123f2b}
QLabel#meta,QLabel#source {color:#5d7066; font-size:12px}
QLabel#filename {font-size:15px; font-weight:600}
QPushButton,QLineEdit,QComboBox,QSpinBox,QPlainTextEdit {background:#fffefa; border:1px solid #d8ddd4; border-radius:7px; padding:7px 10px}
QPushButton {font-weight:500; min-height:16px}
QPushButton:hover,QPushButton#flat:hover {background:#edf3eb;border-color:#9fb9a6}
QPushButton:pressed {background:#d6e7da}
QPushButton#flat {background:transparent;border:1px solid transparent}
QPushButton#primary,QPushButton:checked {background:#104b32;color:white;border-color:#104b32}
QPushButton#primary:hover,QPushButton:checked:hover {background:#206342}
QPushButton:disabled {color:#8d978f}
QPushButton:focus,QLineEdit:focus,QComboBox:focus,QSpinBox:focus {border-color:#589472}
QPushButton::menu-indicator {image:none;width:0}
QPushButton#primary,QPushButton#search,QLineEdit#query {padding:10px 15px; font-size:14px}
QLineEdit#query {background:white; padding-left:9px}
QComboBox::drop-down {border:0; width:21px}
QScrollBar:vertical {width:10px;background:#edf0ea}
QScrollBar::handle:vertical {background:#b3c3b6;border-radius:4px;min-height:28px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QMenu,QComboBox QAbstractItemView {background:#fffefa;color:#213c31; padding:5px;border:1px solid #d6dbd3}
QMenu::item {padding:7px 24px 7px 12px}
QMenu::item:selected {background:#e5f0e7;color:#123e2a}
QMenu::separator {background:#e2e6de;height:1px;margin:4px}
QListWidget#files {background:transparent; outline:0; border:none}
QSplitter::handle {background:#dfe2d9}
QScrollArea#canvas {border:none;border-top:1px solid #d7dcd4;background:#e8ebe5}
QScrollArea#canvas > QWidget > QWidget {background:#e8ebe5}
QStatusBar {border-top:1px solid #e1e4db;color:#50675b}
QStatusBar::item {border:0}
QCheckBox {spacing:6px}
QProgressBar {border:0;background:#e4ebe3;max-height:7px;border-radius:3px}
QProgressBar::chunk {background:#157047;border-radius:3px}
QDialog {background:#fffefa}
QDialog QListWidget,QFileDialog QListView,QFileDialog QTreeView {border:1px solid #d8ddd4;background:white;border-radius:7px;padding:5px}
QDialog QListWidget::item {padding:8px}
QDialog QListWidget::item:selected,QFileDialog QTreeView::item:selected {background:#deede2;color:#153e2b}
QDialog QPushButton#primary:disabled {background:#dee6df;color:#53695a;border-color:#d2dbd0}
QDialog QPushButton#danger {background:#963d2c;color:white;border:1px solid #963d2c}
QDialog QPushButton#danger:disabled {background:#efece6;color:#867b72;border-color:#ded9d0}
QDialog QDialogButtonBox QPushButton {min-width:85px}
QToolTip {background:#153e2b;color:white;padding:4px}
"""


def named(widget, name):
    widget.setObjectName(name)
    return widget


def menu_button(title, items, symbol, primary=False):
    b = named(QPushButton(title + "  ▾"), "primary" if primary else "flat")
    b.setIcon(icon(symbol, "#ffffff" if primary else "#195339"))
    menu = QMenu(b)
    for item in items:
        if item:
            label, fn = item
            menu.addAction(label).triggered.connect(
                lambda checked=False, callback=fn: callback()
            )
        else:
            menu.addSeparator()
    b.setMenu(menu)
    return b


def masthead(w, layout, button):
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    top = named(QWidget(), "top")
    top.setFixedHeight(76)
    layout.addWidget(top)
    row = QHBoxLayout(top)
    row.setContentsMargins(22, 15, 22, 15)
    row.setSpacing(10)
    tree = draw(size=132)
    w.setWindowIcon(QIcon(tree))
    tree.setDevicePixelRatio(3)
    mark = QLabel()
    mark.setPixmap(tree)
    row.addWidget(mark)
    row.addWidget(named(QLabel("Kambium"), "word"))
    row.addSpacing(32)
    w.query.setObjectName("query")
    w.query.setClearButtonEnabled(True)
    w.query.setPlaceholderText("Bibliothek durchsuchen …")
    w.query.addAction(icon("search"), QLineEdit.LeadingPosition)
    row.addWidget(w.query, 1)
    row.addWidget(named(button("Suchen", w.refresh), "search"))
    row.addSpacing(16)
    row.addWidget(
        menu_button(
            "Importieren",
            [("Ordner importieren …", w.folder), ("PDFs importieren …", w.load)],
            "in",
            True,
        )
    )
    row.addWidget(
        menu_button(
            "Werkzeuge",
            [
                ("Nach Kursmodulen ordnen …", w.course_folders),
                ("Ordner erstellen …", lambda: w.edit_folder(False)),
                ("Ordner umbenennen …", lambda: w.edit_folder(True)),
                ("PDF verschieben …", w.move_pdf),
                ("PDFs entfernen …", w.discard),
                ("Ordner entfernen …", lambda: w.discard(True)),
                None,
                ("Quellen verwalten …", w.sources_dialog),
                ("Quellen jetzt prüfen", lambda: w.sync(False)),
                ("Bestand prüfen", w.check_library),
                ("Stapelverarbeitung …", w.bulk),
                None,
                ("Lokale Modelle …", w.choose_models),
                ("Codex einrichten …", w.setup_codex),
                ("Cloud-Analyse …", w.cloud),
                ("Bibliothek exportieren …", w.save),
                ("Updates …", w.check_updates),
            ],
            "settings",
        )
    )

    def focus():
        w.query.setFocus()
        w.query.selectAll()

    QShortcut(QKeySequence.StandardKey.Find, w).activated.connect(focus)
    QShortcut(QKeySequence("Escape"), w).activated.connect(
        lambda: w.expand() if w.left.isHidden() else None
    )


class DocumentRow(QStyledItemDelegate):
    def __init__(self, parent):
        super().__init__(parent)
        self.symbol = draw("doc", 60)

    def sizeHint(self, opt, index):
        return QSize(100, 66)

    def paint(self, p, opt, index):
        p.save()
        rect = opt.rect.adjusted(0, 2, -2, -2)
        selected = bool(opt.state & QStyle.State_Selected)
        if selected or opt.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#dfede2" if selected else "#f2f5ef"))
            p.drawRoundedRect(rect, 8, 8)
        x, y = rect.x(), rect.y()
        p.drawPixmap(QRect(x + 11, y + 19, 22, 22), self.symbol)
        title, _, detail = index.data().partition("\n")
        font = QFont(opt.font)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(QColor("#123f2b"))
        width = max(10, rect.width() - 56)
        p.drawText(
            x + 43, y + 24, p.fontMetrics().elidedText(title, Qt.ElideMiddle, width)
        )
        font.setWeight(QFont.Normal)
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor("#567064"))
        p.drawText(
            x + 43, y + 44, p.fontMetrics().elidedText(detail, Qt.ElideRight, width)
        )
        p.restore()


class Picker(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        x = self.width() - 15
        y = self.height() // 2
        painter.setPen(QColor("#48705b"))
        painter.drawLine(x - 4, y - 2, x, y + 2)
        painter.drawLine(x, y + 2, x + 4, y - 2)
        painter.end()
