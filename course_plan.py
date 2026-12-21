"""Plan complete PDF moves from stored evidence without calling an AI or reading files."""

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from structure import ensure_folder
from topics import THEMES, infer

CODE = re.compile(r"(?<![^\W_])([A-Z][0-9]{2})(?![^\W_])", re.I | re.ASCII)
HEADER = re.compile(r"(?im)^\s*(?:Modul\s+|Kurs\s+)?([A-Z][0-9]{2})(?![^\W_])")
TARGET = re.compile(r"[A-Z][0-9]{2}")


@dataclass
class Proposal:
    key: str
    name: str
    old: str
    target: str = ""
    reason: str = ""
    checked: bool = False
    votes: Counter = field(default_factory=Counter)
    headers: set = field(default_factory=set)
    analyzed: int = 0
    tagged: int = 0
    placement: int = 0
    edited: bool = False

    locations: set = field(default_factory=set)
    terms: set = field(default_factory=set)

    def finish(self, guide):
        title = Path(self.name).stem
        file_codes = set(CODE.findall(title.upper()))
        folder_codes = set(
            CODE.findall((self.old + "/" + str(Path(self.name).parent)).upper())
        )
        codes = file_codes | folder_codes | self.headers
        path_codes = set(CODE.findall(" ".join(self.locations).upper()))
        source = (
            "Dateiname" if file_codes else "Ordner" if folder_codes else "Seitenkopf"
        )
        uncertain = False
        if len(codes) != 1:
            candidates = path_codes & codes if codes else path_codes
            if len(candidates) == 1:
                codes = candidates
                source = "Speicherort · prüfen"
                uncertain = True
            elif guide:
                words = keywords(title + " " + " ".join(self.locations)) | self.terms
                scores = Counter(
                    {
                        k: len(v & words)
                        for k, v in guide.items()
                        if not codes or k in codes
                    }
                )
                best = scores.most_common(2)
                if best and best[0][1] and (len(best) == 1 or best[0][1] > best[1][1]):
                    codes = {best[0][0]}
                    source = "Modulübersicht · Titel prüfen"
                    uncertain = True
        if len(codes) != 1:
            self.reason = (
                "Modul fehlt"
                if not codes
                else "Widerspruch · " + ", ".join(sorted(codes))
            )
            return
        module = codes.pop()
        self.target = module
        if guide and module not in guide:
            source += " · fehlt in Leitlinie"
            uncertain = True
        if path_codes and module not in path_codes:
            source += " · Speicherort abweichend"
            uncertain = True
        self.reason = source
        if self.votes:
            topic, weight = self.votes.most_common(1)[0]
            if weight * 2 > self.analyzed:
                self.target += "/" + topic
                kind = "KI-Themen" if self.tagged else "KI-Texte"
                self.reason += f" · {kind} ({self.analyzed} S.)"
            else:
                self.reason += " · mehrere Themen"
                return
        else:
            found = infer(title)
            if len(found) == 1:
                self.target += "/" + found.pop()
                self.reason += " · Titel"
            else:
                self.reason += " · nur Modul"
        self.checked = not uncertain and bool(file_codes) and self.target != self.old


def propose(db, stop=lambda: False):
    items = {
        key: Proposal(key, name, folder, placement=manual)
        for key, name, folder, manual in db.execute("""
        select id,name,folder,manual from documents join placement on id=doc
        where standard=0 and manual in (0,2)""")
    }
    if not items:
        return []
    reference = selected_guide(db)
    guide = guide_map(db, reference)
    items.pop(reference, None)
    for key, path in db.execute("select doc,path from originals"):
        if key in items:
            items[key].locations.add(str(Path(path).parent))
    tagged = db.execute(
        "select 1 from sqlite_master where type='table' and name='page_topics'"
    ).fetchone()
    query = "select p.doc,p.number,case when p.number<=2 then substr(p.body,1,200) end,p.notes,"
    query += (
        "t.topic from pages p left join page_topics t on t.doc=p.doc and t.number=p.number"
        if tagged
        else "null from pages p"
    )
    for key, n, head, notes, topic in db.execute(query):
        if stop():
            return None
        item = items.get(key)
        if not item:
            continue
        if head:
            if guide:
                item.terms.update(keywords(head))
            item.headers.update(code.upper() for code in HEADER.findall(head))
        if notes:
            item.analyzed += 1
            if topic in THEMES:
                item.votes[topic] += 1
                item.tagged += 1
            else:
                found = infer(notes)
                if len(found) == 1:
                    item.votes[found.pop()] += 1
    for item in items.values():
        item.finish(guide)
    return sorted(
        (p for p in items.values() if not p.target or p.target != p.old),
        key=lambda p: (p.target or "~", p.name.casefold()),
    )


def normalize(value):
    parts = [p.strip() for p in value.split("/")]
    parts[0] = parts[0].upper()
    if (
        not TARGET.fullmatch(parts[0])
        or len(parts) > 3
        or any(
            not p or len(p) > 80 or p in (".", "..") or not p.isprintable() or "\\" in p
            for p in parts
        )
    ):
        raise ValueError(
            "Ziel mit Modul und optional bis zu zwei Unterordnern angeben, z. B. L01/Klebstoffe."
        )
    return "/".join(parts)


def apply_plan(db, plan):
    count = 0
    with db:
        for p in plan:
            if not p.checked:
                continue
            target = normalize(p.target)
            if target == p.old:
                continue
            # 2 pins a module-only assignment across sync but allows later topic refinement.
            pin = 2 if "/" not in target and not p.edited else 1
            changed = db.execute(
                """update placement set folder=?,manual=? where doc=? and manual=? and folder=?
                and exists(select 1 from documents where id=? and standard=0)""",
                (target, pin, p.key, p.placement, p.old, p.key),
            )
            if not changed.rowcount:
                raise ValueError(
                    "Bibliothek geändert. Bitte Vorschläge erneut laden. Keine Änderung übernommen."
                )
            ensure_folder(db, target)
            count += 1
    return count


def guide_map(db, key):
    """Read one module code and its title per line from an indexed overview."""
    result = {}
    if key:
        for (body,) in db.execute(
            "select body from pages where doc=? order by number", (key,)
        ):
            for line in body.splitlines():
                codes = set(CODE.findall(line.upper()))
                if len(codes) == 1:
                    code = codes.pop()
                    result.setdefault(code, set()).update(keywords(CODE.sub(" ", line)))
    return result


def keywords(text):
    return set(re.findall(r"[^\W\d_]{5,}", text.casefold())) - {
        "modul",
        "modulübersicht",
        "unterlagen",
        "skript",
        "kursmodul",
        "seiten",
        "modulnummer",
    }


def selected_guide(db):
    if db.execute("select 1 from sqlite_master where name='module_guide'").fetchone():
        row = db.execute(
            "select id from documents join module_guide on id=doc"
        ).fetchone()
        if row:
            return row[0]


def set_guide(db, key):
    with db:
        db.execute("create table if not exists module_guide(doc text primary key)")
        db.execute("delete from module_guide")
        if key:
            db.execute("insert into module_guide values(?)", (key,))


def choose_guide(w):
    from kambium_ui import Picker, actions, label, named, panel

    dlg, box = panel(w, "Modulübersicht")
    box.addWidget(
        label(
            "Importiere die Übersicht als PDF in die Bibliothek und wähle sie hier aus. Pro Zeile ein Kurscode mit Titel, etwa «L01 Klebstoffe»."
        )
    )
    picker = Picker()
    picker.addItem("Ohne Leitlinie", None)
    for key, name in w.db.execute(
        "select id,name from documents order by name collate nocase"
    ):
        picker.addItem(name, key)
    picker.setCurrentIndex(max(0, picker.findData(selected_guide(w))))
    box.addWidget(picker)
    preview = named(label(""), "muted")
    box.addWidget(preview)
    ok = actions(dlg, box, "Leitlinie speichern")

    def show():
        guide = guide_map(w.db, picker.currentData())
        ok.setEnabled(bool(guide) or not picker.currentData())
        preview.setText(
            (
                f"{len(guide)} Module erkannt · " + ", ".join(sorted(guide)[:25])
                if guide
                else "Keine Modulcodes erkannt."
            )
            if picker.currentData()
            else "Vorschläge anhand der Dokumente und Speicherorte."
        )

    picker.currentIndexChanged.connect(show)
    show()
    if dlg.exec():
        set_guide(w.db, picker.currentData())
        w.statusBar().showMessage(
            "Leitlinie gespeichert · Ordner → Kursmodule vorschlagen", 5000
        )
