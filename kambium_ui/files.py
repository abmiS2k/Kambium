"""Local paths, including macOS volumes, without a native open/save window."""

from pathlib import Path

from PySide6.QtCore import QDir, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileSystemModel,
    QHBoxLayout,
    QHeaderView,
    QTreeView,
)

from pdf_backend import IMAGE_SUFFIXES

from .controls import text_input
from .fields import Field, Fields
from .forms import Form, actions
from .primitives import btn, label, named


def dropped_paths(mime):
    urls = mime.urls()
    if not urls or any(not url.isLocalFile() for url in urls):
        return
    paths = [Path(url.toLocalFile()) for url in urls]
    if len(paths) == 1 and paths[0].is_dir():
        return paths[0]
    if all(
        p.is_file() and p.suffix.lower() in (".pdf", *IMAGE_SUFFIXES) for p in paths
    ):
        return paths


class FilePage(Form):
    def __init__(self, parent, mode):
        titles = {
            "folder": "Hauptordner auswählen",
            "open": "PDFs oder Bilder auswählen",
            "save": "Bibliothek exportieren",
            "codex": "Codex auswählen",
        }
        super().__init__(parent, titles[mode], 940)
        self.mode = mode
        self.paths = []
        self.model = QFileSystemModel(self)
        self.model.setReadOnly(True)
        flags = QDir.AllDirs | QDir.NoDotAndDotDot | QDir.Drives
        if mode != "folder":
            flags |= QDir.Files
        self.model.setFilter(flags)
        if mode in ("open", "save"):
            self.model.setNameFilters(
                [
                    "*.pdf",
                    "*.PDF",
                    *[f"*{x}" for ext in IMAGE_SUFFIXES for x in (ext, ext.upper())],
                ]
                if mode == "open"
                else ["*.kambium"]
            )
            self.model.setNameFilterDisables(False)
        nav = QHBoxLayout()
        self.body.addLayout(nav)
        home = Path.home()
        for name, path in (
            ("Persönlich", home),
            ("Dokumente", home / "Documents"),
            ("Downloads", home / "Downloads"),
            ("Programme", Path("/Applications")),
            ("Volumes", Path("/Volumes")),
        ):
            if path.is_dir():
                nav.addWidget(btn(name, lambda p=path: self.visit(p)))
        nav.addStretch()
        pathbar = QHBoxLayout()
        self.body.addLayout(pathbar)
        pathbar.addWidget(
            btn("Höher", lambda: self.visit(self.folder.parent), "chevron-up")
        )
        self.location = text_input()
        self.location.setAccessibleName("Ordnerpfad")
        self.location.returnPressed.connect(
            lambda: self.visit(Path(self.location.text()).expanduser())
        )
        pathbar.addWidget(self.location)
        self.tree = named(QTreeView(), "places")
        self.tree.setModel(self.model)
        self.tree.setRootIsDecorated(False)
        self.tree.setItemsExpandable(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        if mode == "open":
            self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.AscendingOrder)
        self.tree.hideColumn(2)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.setColumnWidth(3, 180)
        self.tree.setMinimumHeight(210)
        self.tree.activated.connect(self.open_item)
        self.body.addWidget(self.tree, 1)
        self.filename = text_input("Bibliothek.kambium")
        filename_field = Field("Dateiname", self.filename)
        self.body.addLayout(Fields(filename_field))
        filename_field.setVisible(mode == "save")
        self.info = named(label(""), "muted")
        self.body.addWidget(self.info)
        self.go = actions(
            self,
            self.body,
            {
                "save": "Speichern",
                "codex": "Auswählen",
                "folder": "Ordner übernehmen",
                "open": "Dateien übernehmen",
            }[mode],
            submit=self.submit,
        )
        self.tree.selectionModel().selectionChanged.connect(self.update_selection)
        initial = (
            Path("/Applications")
            if mode == "codex"
            else getattr(self.host, "last_folder", home)
        )
        self.visit(initial if initial.is_dir() else home)

    def visit(self, path):
        if not path.is_dir():
            self.info.setText("Ordner nicht verfügbar.")
            return
        self.folder = path.resolve()
        self.location.setText(str(self.folder))
        self.tree.selectionModel().clear()
        index = self.model.setRootPath(str(self.folder))
        self.tree.setRootIndex(index)
        self.tree.setEnabled(index.isValid())
        self.update_selection()

    def open_item(self, index):
        p = Path(self.model.filePath(index))
        if p.is_dir() and not (self.mode == "codex" and p.suffix.lower() == ".app"):
            self.visit(p)
        elif self.mode == "save":
            self.filename.setText(p.name)
        elif self.go.isEnabled():
            self.submit()

    def selection(self):
        return [
            Path(self.model.filePath(i))
            for i in self.tree.selectionModel().selectedRows(0)
        ]

    def update_selection(self):
        selected = self.selection()
        ok = True
        if self.mode == "folder":
            p = selected[0] if selected else self.folder
            ok = p.is_dir()
            text = (
                f"Mit Unterordnern   ·   {p}" if ok else "Bitte einen Ordner auswählen."
            )
        elif self.mode == "open":
            ok = bool(selected) and all(
                p.suffix.lower() in (".pdf", *IMAGE_SUFFIXES) and p.is_file()
                for p in selected
            )
            text = (
                f"{len(selected)} Dateien ausgewählt"
                if ok
                else "Mit ⌘ oder Umschalt mehrere Dateien markieren."
            )
        elif self.mode == "codex":
            ok = bool(selected) and (
                selected[0].name.lower() in ("codex.app", "chatgpt.app", "codex")
            )
            text = "ChatGPT.app, Codex.app oder das Programm codex auswählen."
        else:
            text = "PDFs und Suchindex als lokales Archiv speichern."
        self.go.setEnabled(ok)
        self.info.setText(text)

    def submit(self):
        if self.location.text() != str(self.folder):
            self.visit(Path(self.location.text()).expanduser())
            return
        if not self.go.isEnabled():
            return
        paths = self.selection()
        if self.mode == "save":
            name = self.filename.text().strip()
            if not name or Path(name).name != name or name in (".", ".."):
                self.info.setText("Bitte einen gültigen Dateinamen eingeben.")
                return
            target = self.folder / (
                name if name.endswith(".kambium") else name + ".kambium"
            )
            if target.exists() or target.is_symlink():
                self.info.setText(
                    "Dieser Name ist bereits vergeben. Wähle einen anderen Namen."
                )
                return
            paths = [target]
        if self.mode == "folder" and not paths:
            paths = [self.folder]
        if self.mode != "codex":
            self.host.last_folder = self.folder
        self.paths = [str(p) for p in paths]
        self.accept()


def files(parent, mode):
    import sys

    if sys.platform == "darwin" and mode in ("open", "folder"):
        from PySide6.QtWidgets import QFileDialog

        start = str(getattr(parent, "last_folder", None) or Path.home())
        if mode == "folder":
            folder = QFileDialog.getExistingDirectory(
                parent, "Hauptordner auswählen", start
            )
            paths = [folder] if folder else []
        else:
            patterns = " ".join("*" + ext for ext in (".pdf", *IMAGE_SUFFIXES))
            paths, _ = QFileDialog.getOpenFileNames(
                parent, "PDFs oder Bilder auswählen", start, f"Unterlagen ({patterns})"
            )
        if paths:
            parent.last_folder = Path(paths[0]).parent
        return paths
    page = FilePage(parent, mode)
    return page.paths if page.exec() else []
