"""Review and adjust the module structure before committing any change."""

from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QTableView,
)

from course_plan import normalize
from dialogs import Notice, actions, label, panel


class Review(QAbstractTableModel):
    titles = ("PDF", "Ziel in Kambium", "Bisher", "Grundlage")

    def __init__(self, plan):
        super().__init__()
        self.plan = plan
        self.selected = sum(p.checked for p in plan)
        self.recommended = {p.key for p in plan if p.checked}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.plan)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.titles)

    def headerData(self, i, orientation, role):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.titles[i]

    def flags(self, index):
        flags = super().flags(index)
        if index.column() == 0 and self.plan[index.row()].target:
            flags |= Qt.ItemIsUserCheckable
        return flags

    def data(self, index, role):
        if not index.isValid():
            return
        p = self.plan[index.row()]
        col = index.column()
        if role == Qt.CheckStateRole and col == 0 and p.target:
            return Qt.Checked if p.checked else Qt.Unchecked
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return (
                p.name if role == Qt.ToolTipRole else Path(p.name).name,
                p.target or "Modul wählen …",
                p.old or "Oberste Ebene",
                p.reason,
            )[col]

    def setData(self, index, value, role):
        if role != Qt.CheckStateRole or index.column() != 0 or not index.isValid():
            return False
        p = self.plan[index.row()]
        if not p.target:
            return False
        self.check(p, value in (Qt.Checked, Qt.Checked.value))
        self.dataChanged.emit(index, index)
        return True

    def check(self, p, state):
        self.selected += int(state) - int(p.checked)
        p.checked = state

    def refresh(self):
        self.dataChanged.emit(self.index(0, 0), self.index(len(self.plan) - 1, 3))

    def edit(self, rows, text):
        target = normalize(text)
        for row in rows:
            p = self.plan[row]
            p.target = target
            p.edited = True
            p.reason = "Angepasst"
            self.recommended.discard(p.key)
            self.check(p, p.old != target)
        self.refresh()


def review(parent, plan):
    dlg, layout = panel(parent, "Unterlagen nach Kursmodulen ordnen", 840)
    dlg.resize(1050, 660)
    layout.addWidget(
        label(
            "Gesamte Bibliothek · Nur angehakte PDFs werden in Kambium verschoben. Normen, manuelle Zuordnungen und Originaldateien bleiben unverändert."
        )
    )
    model = Review(plan)
    proxy = QSortFilterProxyModel(dlg)
    proxy.setSourceModel(model)
    proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
    proxy.setFilterKeyColumn(-1)
    table = QTableView()
    table.setModel(proxy)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.ExtendedSelection)
    table.setSortingEnabled(True)
    table.sortByColumn(1, Qt.AscendingOrder)
    table.verticalHeader().hide()
    table.setShowGrid(False)
    table.setAlternatingRowColors(True)
    table.setStyleSheet(
        "QTableView {background:#fffefa;alternate-background-color:#f2f6ef;border:1px solid #d8ddd4} QHeaderView::section {background:#e4eee5;color:#104b32;padding:7px;border:0;font-weight:600}"
    )
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    for col, width in enumerate((220, 155, 205), 1):
        table.setColumnWidth(col, width)
    search = QLineEdit()
    search.setPlaceholderText("Nach Modul, Thema, Dateiname oder Grundlage filtern …")
    search.setClearButtonEnabled(True)
    search.textChanged.connect(proxy.setFilterFixedString)
    layout.addWidget(search)
    layout.addWidget(table, 1)
    layout.addWidget(
        label(
            "Zeilen markieren und gemeinsames Ziel setzen. Das Häkchen entscheidet über die Übernahme, auch bei ausgeblendeten Zeilen."
        )
    )
    edit = QHBoxLayout()
    layout.addLayout(edit)
    target = QLineEdit()
    target.setPlaceholderText("Modul/Thema, z. B. Q08/Qualitätssicherung")
    edit.addWidget(target, 1)
    change = QPushButton("Ziel setzen")
    change.setAutoDefault(False)
    edit.addWidget(change)
    clear = QPushButton("Alle abwählen")
    edit.addWidget(clear)
    suggest = QPushButton("Empfohlene auswählen")
    edit.addWidget(suggest)
    state = label("")
    layout.addWidget(state)
    ok = actions(dlg, layout, "Übernehmen")

    def selection():
        return [
            proxy.mapToSource(i).row() for i in table.selectionModel().selectedRows()
        ]

    def pick():
        rows = selection()
        target.setText(plan[rows[0]].target if len(rows) == 1 else "")
        change.setEnabled(bool(rows))

    def apply_edit():
        try:
            model.edit(selection(), target.text())
        except ValueError as e:
            Notice.warning(dlg, "Ziel prüfen", str(e))

    def reset(recommend):
        for p in plan:
            model.check(p, recommend and p.key in model.recommended)
        model.refresh()

    def update():
        state.setText(
            f"{model.selected} von {len(plan)} PDFs ausgewählt · {proxy.rowCount()} sichtbar"
        )
        ok.setEnabled(bool(model.selected))

    table.selectionModel().selectionChanged.connect(pick)
    search.textChanged.connect(update)
    model.dataChanged.connect(update)
    change.clicked.connect(apply_edit)
    target.returnPressed.connect(apply_edit)
    clear.clicked.connect(lambda: reset(False))
    suggest.clicked.connect(lambda: reset(True))
    update()
    pick()
    try:
        return dlg.exec() and ok.isEnabled()
    finally:
        dlg.deleteLater()
