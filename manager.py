"""Virtualised document management. The selection belongs to document IDs."""

import html
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from unicodedata import normalize

from PySide6.QtCore import QAbstractTableModel, Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QHeaderView,
    QTableView,
    QTreeWidgetItem,
)

import categories
from brand import symbol
from dialogs import confirm_removal, edit_value
from kambium_ui import (
    DEFAULT,
    Picker,
    btn,
    data_table,
    folders_tree,
    label,
    named,
    option,
    panel,
    search_input,
    split_view,
)
from structure import folders, under


def fmt(n):
    return f"{n:,}".replace(",", "’")


def fold(text):
    return normalize("NFC", text).casefold()


@dataclass(slots=True)
class Document:
    key: str
    folder: str
    sources: set
    paths: list
    fields: tuple
    terms: str


def catalog(db):
    roots = {
        Path(r[0]) for r in db.execute("select path from sources where directory=1")
    }
    paths = defaultdict(list)
    for path, key in db.execute("select path,doc from originals order by path"):
        paths[key].append(path)
    for key, name, category, total, folder in db.execute(
        "select d.id,d.name,c.name,d.total,coalesce(folder,'') from documents d join classification k on k.doc=d.id join categories c on c.id=k.category left join placement p on p.doc=d.id"
    ):
        sources = set()
        for path in paths[key]:
            p = Path(path)
            sources.update(roots.intersection(p.parents) or {p.parent})
        names = ", ".join(p.name or str(p) for p in sorted(sources))
        fields = (
            Path(name).name,
            folder or "Oberste Ebene",
            names or "Ohne Quelle",
            total,
            category,
        )
        yield Document(
            key,
            folder,
            sources,
            paths[key],
            fields,
            fold("\n".join([name, folder, *paths[key]])),
        )


class Documents(QAbstractTableModel):
    titles = ("PDF", "Ordner", "Quelle", "Seiten", "Kategorie")

    def __init__(self, parent):
        super().__init__(parent)
        self.rows = []
        self.selected = set()
        self.order = (0, Qt.AscendingOrder)
        self.anchor = None

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.rows)

    def columnCount(self, parent=None):
        return len(self.titles)

    def headerData(self, i, orientation, role):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.titles[i]

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return
        doc = self.rows[index.row()]
        col = index.column()
        if role == Qt.DisplayRole:
            return fmt(doc.fields[col]) if col == 3 else doc.fields[col]
        if role == Qt.ToolTipRole:
            return (
                "<qt>"
                + html.escape(
                    "\n".join([doc.fields[0], doc.fields[1], *doc.paths])
                ).replace("\n", "<br>")
                + "</qt>"
            )
        if role == Qt.CheckStateRole and col == 0:
            return Qt.Checked if doc.key in self.selected else Qt.Unchecked
        if role == Qt.BackgroundRole and doc.key in self.selected:
            return QColor(DEFAULT.tint)

    def sort(self, column, order, rows=None):
        if column < 0:
            return
        self.beginResetModel()
        self.anchor = None
        self.order = column, order
        if rows is not None:
            self.rows = rows
        self.rows.sort(
            key=lambda d: d.fields[column] if column == 3 else fold(d.fields[column]),
            reverse=order == Qt.DescendingOrder,
        )
        self.endResetModel()


class Manager:
    def __init__(self, parent, embedded=False):
        self.db = parent.db
        self.result = None
        self.owner = parent if embedded else None
        if embedded:
            from PySide6.QtWidgets import QVBoxLayout, QWidget

            self.dialog = QWidget()
            layout = QVBoxLayout(self.dialog)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(13)
        else:
            self.dialog, layout = panel(parent, "Bibliothek verwalten", 870)
            self.dialog.resize(1110, 680)
        self.docs = {d.key: d for d in catalog(self.db)}
        self.model = Documents(self.dialog)
        self.pages = 0
        self.filters = QHBoxLayout()
        layout.addLayout(self.filters)
        self.query = search_input("Datei oder Pfad suchen …", compact=True)
        self.filters.addWidget(self.query, 2)
        self.source = Picker()
        self.source.setMinimumContentsLength(15)
        self.source.setSizeAdjustPolicy(Picker.AdjustToMinimumContentsLengthWithIcon)
        self.source.addItem("Alle Quellen")
        sources = Counter(p for d in self.docs.values() for p in d.sources)
        for p in sorted(sources):
            self.source.addItem(f"{p.name} · {p.parent} ({fmt(sources[p])})", p)
            self.source.setItemData(self.source.count() - 1, str(p), Qt.ToolTipRole)
        if any(not d.sources for d in self.docs.values()):
            self.source.addItem("Ohne Quelle", "missing")
        self.filters.addWidget(self.source, 2)
        self.only = option("Nur Auswahl")
        self.filters.addWidget(self.only)

        split = split_view()
        split.setChildrenCollapsible(False)
        layout.addWidget(split, 1)
        sidebar = split_view()
        sidebar.setOrientation(Qt.Vertical)
        split.addWidget(sidebar)

        def section(title):
            tree = folders_tree()
            tree.setColumnCount(2)
            tree.setHeaderLabels([title, "PDFs"])
            tree.header().setStretchLastSection(False)
            tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
            tree.header().setSectionResizeMode(1, QHeaderView.Fixed)
            tree.setColumnWidth(1, 52)
            tree.setMinimumWidth(218)
            tree.setTextElideMode(Qt.ElideRight)
            tree.setIndentation(14)
            sidebar.addWidget(tree)
            return tree

        self.kind = section("Kategorien")
        self.kind.setRootIsDecorated(False)
        totals = Counter(d.fields[4] for d in self.docs.values())
        for name in (None, *categories.choices(self.db).values()):
            count = totals[name] if name else len(self.docs)
            item = QTreeWidgetItem(self.kind, [name or "Alle Kategorien", fmt(count)])
            item.setTextAlignment(1, Qt.AlignCenter)
            item.setForeground(1, QColor(DEFAULT.muted))
            item.setData(0, Qt.UserRole, name)
            item.setToolTip(0, item.text(0))
        self.kind.setCurrentItem(self.kind.topLevelItem(0))
        self.tree = section("Ordner")
        sidebar.setSizes([248, 180])
        sidebar.setStretchFactor(1, 1)
        counts = Counter()
        for d in self.docs.values():
            f = d.folder
            while f:
                counts[f] += 1
                f = f.rpartition("/")[0]
        self.nodes = {}

        def node(path, title, count, parent):
            item = QTreeWidgetItem(parent, [title, fmt(count)])
            item.setIcon(
                0,
                symbol(
                    "folder" if path is not None else "file-text", DEFAULT.muted, 16
                ),
            )
            item.setTextAlignment(1, Qt.AlignCenter)
            item.setForeground(1, QColor(DEFAULT.muted))
            item.setData(0, Qt.UserRole, path)
            item.setToolTip(0, path or title)
            self.nodes[path] = item
            return item

        root = node("", "Alle PDFs", len(self.docs), self.tree)
        node(None, "Ohne Ordner", sum(not d.folder for d in self.docs.values()), root)

        def natural(path):
            return [
                int(part) if part.isdecimal() else part
                for part in re.split(r"(\d+)", fold(path))
            ]

        for path in sorted(folders(self.db), key=natural):
            prefix, _, part = path.rpartition("/")
            node(path, part, counts[path], self.nodes.get(prefix, root))
        root.setExpanded(True)
        self.tree.setCurrentItem(
            self.nodes.get(parent.directory.currentData() or "", root)
        )
        self.tree.scrollToItem(self.tree.currentItem())
        self.table = data_table(self.model)
        self.table.setSelectionMode(QTableView.NoSelection)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setMinimumSectionSize(68)
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for i, width in enumerate([118, 112, 78, 101], 1):
            self.table.setColumnWidth(i, width)
        self.table.sortByColumn(0, Qt.AscendingOrder)
        self.table.setSortingEnabled(True)
        split.addWidget(self.table)
        split.setSizes([236, 830])

        def button(line, text, callback):
            b = btn(text, callback, style="action")
            line.addWidget(b)
            return b

        line = QHBoxLayout()
        layout.addLayout(line)
        self.summary = label("")
        line.addWidget(self.summary, 1)
        self.all = button(line, "Alle Treffer auswählen", self.select_all)
        self.inspect = button(
            line, "Auswahl prüfen", lambda: self.only.setChecked(True)
        )
        self.clear = button(line, "Auswahl aufheben", self.reset)
        line = QHBoxLayout()
        layout.addLayout(line)
        self.status = label("")
        line.addWidget(self.status, 1)
        if embedded:
            self.type_button = button(line, "Kategorie ändern", self.switch_type)
            self.open_button = button(
                line,
                "Öffnen",
                lambda: self.owner.open_entry(
                    self.docs[next(iter(self.model.selected))]
                ),
            )
        else:
            button(line, "Schliessen", self.dialog.reject)
        self.move = button(line, "Verschieben …", self.relocate)
        self.remove = named(button(line, "Entfernen …", self.discard), "danger")
        self.tree.currentItemChanged.connect(self.refresh)
        self.query.textChanged.connect(self.refresh)
        self.source.currentIndexChanged.connect(self.refresh)
        self.kind.currentItemChanged.connect(self.refresh)
        self.only.toggled.connect(self.refresh)
        self.table.clicked.connect(self.toggle)
        self.table.setToolTip("Klick zum Auswählen · Umschalttaste für einen Bereich")
        for key, callback in [
            (QKeySequence.StandardKey.SelectAll, self.select_all),
            (QKeySequence("Space"), lambda: self.toggle(self.table.currentIndex())),
        ]:
            shortcut = QShortcut(key, self.table)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(callback)
        self.refresh()

    def refresh(self):
        only = self.only.isChecked()
        for w in (self.tree, self.query, self.kind, self.source):
            w.setEnabled(not only)
        folder = self.tree.currentItem().data(0, Qt.UserRole)
        src = self.source.currentData()
        kind = self.kind.currentItem().data(0, Qt.UserRole)
        words = fold(self.query.text()).split()
        rows = [
            d
            for d in self.docs.values()
            if (
                d.key in self.model.selected
                if only
                else (under(d.folder, folder) if folder is not None else not d.folder)
                and (
                    not src or src in d.sources or (src == "missing" and not d.sources)
                )
                and (not kind or d.fields[4] == kind)
                and all(w in d.terms for w in words)
            )
        ]
        self.model.sort(*self.model.order, rows)
        self.visible = {d.key for d in rows}
        self.marked_here = len(self.visible.intersection(self.model.selected))
        self.summary.setText(
            f"{fmt(len(rows))} {'PDF' if len(rows) == 1 else 'PDFs'} · {fmt(sum(d.fields[3] for d in rows))} Seiten"
        )
        self.update_status()

    def update_status(self):
        count = len(self.model.selected)
        self.detail = f"{fmt(count)} PDFs · {fmt(self.pages)} Seiten"
        hidden = count - self.marked_here
        self.inspect.setVisible(bool(hidden))
        if hidden:
            self.detail += f" · davon {fmt(hidden)} ausgeblendet"
        self.status.setText(
            "Ausgewählt   " + self.detail
            if count
            else "Klick für einzelne PDFs · ⇧ + Klick für einen Bereich"
        )
        for b in (self.move, self.remove, self.clear):
            b.setEnabled(bool(count))
        if self.owner:
            self.type_button.setEnabled(bool(count))
            self.open_button.setEnabled(count == 1)
        self.all.setEnabled(len(self.visible) > self.marked_here)

    def change(self, keys, add):
        selected = self.model.selected
        for key in keys:
            if add != (key in selected):
                if key in self.visible:
                    self.marked_here += 1 if add else -1
                self.pages += (1 if add else -1) * self.docs[key].fields[3]
                (selected.add if add else selected.remove)(key)
        if self.only.isChecked():
            if not selected:
                self.only.setChecked(False)
            else:
                self.refresh()
        else:
            if self.model.rows:
                self.model.dataChanged.emit(
                    self.model.index(0, 0),
                    self.model.index(len(self.model.rows) - 1, 4),
                )
            self.update_status()

    def toggle(self, index):
        if not index.isValid():
            return
        i = index.row()
        m = self.model
        if m.anchor and QApplication.keyboardModifiers() & Qt.ShiftModifier:
            start, add = m.anchor
            self.change([d.key for d in m.rows[min(start, i) : max(start, i) + 1]], add)
        else:
            key = m.rows[i].key
            m.anchor = (i, key not in m.selected)
            self.change([key], m.anchor[1])

    def select_all(self):
        self.model.anchor = None
        self.change(self.visible, True)

    def reset(self):
        self.model.anchor = None
        self.change(self.model.selected.copy(), False)

    def relocate(self):
        target, ok = edit_value(
            self.dialog,
            "PDFs verschieben",
            self.detail + "\nZielordner in Kambium",
            choices=["/"] + folders(self.db),
        )
        if ok:
            self.finish("" if target == "/" else target)

    def discard(self):
        if confirm_removal(self.dialog, self.detail):
            self.finish(None)

    def switch_type(self):
        if not self.model.selected:
            return
        names = categories.choices(self.db)
        name, ok = edit_value(
            self.owner,
            "Kategorie ändern",
            self.detail + " · auch ausgeblendete Auswahl",
            choices=list(names.values()),
        )
        if ok:
            with self.db:
                categories.assign(
                    self.db,
                    self.model.selected,
                    next(k for k, v in names.items() if v == name),
                )
            self.owner.reload()

    def finish(self, target):
        self.result = (self.model.selected.copy(), target)
        if self.owner:
            self.owner.discard(choice=self.result)
        else:
            self.dialog.accept()

    def run(self):
        try:
            if self.dialog.exec():
                return self.result
        finally:
            self.dialog.deleteLater()
