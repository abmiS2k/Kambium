"""Offline retrieval over a Kambium SQLite library. Only Python and SQLite FTS5."""

import re

SCOPES = ("all", "body", "notes")


# Search equivalents, not definitions. Keep phrases together and avoid broad category matches.
BASE_TERMS = (
    ("Schreiner", "Tischler", "joiner"),
    ("Schreinerei", "Tischlerei", "joinery workshop"),
    ("Schublade", "Schubkasten", "drawer", "Schubladen", "Schubkästen", "drawers"),
    ("Schubladenauszug", "Schubkastenauszug", "drawer slide"),
    ("Schubladenführung", "Schubkastenführung", "drawer runner"),
    ("Türklinke", "Türdrücker", "door lever"),
    ("Topfscharnier", "Topfband", "concealed cup hinge"),
    (
        "Tablar",
        "Fachboden",
        "Einlegeboden",
        "adjustable shelf",
        "Tablare",
        "Fachböden",
        "Einlegeböden",
    ),
    ("Sockelleiste", "Fussleiste", "skirting board", "baseboard"),
    ("Gehrung", "mitre joint", "miter joint"),
    ("Nut und Feder", "tongue and groove"),
    ("Schwalbenschwanzverbindung", "dovetail joint"),
    ("Flachdübel", "Formfeder", "biscuit dowel"),
    ("Holzdübel", "wooden dowel"),
    ("Schraubzwinge", "screw clamp"),
    ("Oberfräse", "handheld router"),
    ("Tischkreissäge", "table saw"),
    ("Stichsäge", "jigsaw"),
    ("Bandsäge", "band saw", "bandsaw"),
    ("Abrichthobelmaschine", "Abrichthobel", "jointer"),
    ("Dickenhobelmaschine", "Dickenhobel", "thickness planer"),
    ("Schleifpapier", "Schmirgelpapier", "sandpaper"),
    ("Sägeblatt", "saw blade"),
    ("Schnittgeschwindigkeit", "cutting speed"),
    ("Vorschubgeschwindigkeit", "feed rate"),
    ("Drehzahl", "rotational speed"),
    ("Holzfeuchte", "Holzfeuchtigkeit", "Holzfeuchtegehalt", "wood moisture content"),
    ("Fasersättigungspunkt", "fiber saturation point", "fibre saturation point"),
    ("Faserrichtung", "grain direction"),
    ("Hirnholz", "Stirnholz", "end grain"),
    ("Kernholz", "heartwood"),
    ("Splintholz", "sapwood"),
    ("Jahrring", "annual ring", "growth ring"),
    ("Vollholz", "Massivholz", "solid wood"),
    ("Furnier", "veneer"),
    ("Sperrholz", "plywood"),
    ("Spanplatte", "particleboard", "particle board", "chipboard"),
    (
        "Mitteldichte Faserplatte",
        "MDF",
        "medium density fibreboard",
        "medium density fiberboard",
    ),
    ("Grobspanplatte", "OSB", "oriented strand board"),
    ("Brettschichtholz", "BSH", "glulam", "glued laminated timber"),
    ("Brettsperrholz", "CLT", "cross laminated timber"),
    ("Holzleim", "wood glue"),
    ("Weissleim", "PVAc Leim", "PVAc Klebstoff"),
    ("Wärmeleitfähigkeit", "thermal conductivity"),
    ("Wärmedurchgangskoeffizient", "U Wert", "thermal transmittance"),
    ("Schallschutz", "sound insulation"),
    ("Brandschutz", "fire protection"),
    ("Persönliche Schutzausrüstung", "PSA", "personal protective equipment", "PPE"),
    ("Gesamtpuffer", "GP"),
    ("Frühester Anfangszeitpunkt", "FAZ"),
    ("Frühester Endzeitpunkt", "FEZ"),
    ("Spätester Anfangszeitpunkt", "SAZ"),
    ("Spätester Endzeitpunkt", "SEZ"),
    ("Schweizerischer Ingenieur- und Architektenverein", "SIA"),
    ("Verband Schweizerischer Schreinermeister und Möbelfabrikanten", "VSSM"),
    ("Staatssekretariat für Wirtschaft", "SECO"),
    ("Schweizerische Unfallversicherungsanstalt", "Suva"),
    ("Arbeitsgesetz", "ArG"),
    ("Verordnung zum Arbeitsgesetz", "ArGV"),
    ("Vereinigung Kantonaler Feuerversicherungen", "VKF"),
    ("Schweizerische Normen-Vereinigung", "SNV"),
    ("Deutsches Institut für Normung", "DIN"),
    ("International Organization for Standardization", "ISO"),
    ("Hochdichte Faserplatte", "HDF", "high density fibreboard"),
    ("Hochdrucklaminat", "HPL", "high pressure laminate"),
    ("Konstruktionsvollholz", "KVH"),
    ("Polyvinylacetat", "PVAc"),
    ("Polyurethan", "PUR"),
    ("Computer Numerical Control", "CNC"),
    ("Computer Aided Design", "CAD"),
    ("Computer Aided Manufacturing", "CAM"),
    ("Qualitätsmanagement", "QM"),
    ("Qualitätssicherung", "QS"),
    ("Mehrwertsteuer", "MWST"),
)
SHORT = r"[A-ZÄÖÜ][A-ZÄÖÜ0-9]{1,9}"
LONG = r"[A-Za-zÄÖÜäöüß]{2,40}(?:[ \t-]+[A-Za-zÄÖÜäöüß]{2,40}){0,6}"
DEFINITION = re.compile(rf"({SHORT})\s*(?:[=:–—]\s*({LONG})|\(\s*({LONG})\s*\))\.?")
PAREN = re.compile(rf"\(({SHORT})\)")


def short_code(word):
    return bool(re.fullmatch(SHORT, word)) or word in {"Suva", "ArG", "ArGV", "PVAc"}


def spells(full, code):
    letters = iter(full.upper())
    return all(c in letters for c in code)


def extract_abbreviations(text):
    """Only explicit definitions, never expand an isolated uppercase word."""
    found = set()
    if not any(c in text for c in "(:=–—"):
        return found
    for line in text.splitlines():
        line = line.strip()
        if not any(x in line for x in "(:=–—"):
            continue
        match = DEFINITION.fullmatch(line)
        if match:
            code, definition, bracket = match.groups()
            full = definition or bracket
            if (
                len(full) > len(code)
                and any(c.islower() for c in full)
                and full[0].upper() == code[0]
                and spells(full, code)
            ):
                found.add((full, code))
        for match in PAREN.finditer(line):
            code = match[1]
            words = line[max(0, match.start() - 120) : match.start()].split()[-7:]
            for start in range(len(words) - 1, -1, -1):
                full = " ".join(words[start:])
                if (
                    not re.fullmatch(LONG, full)
                    or len(full) <= len(code)
                    or not any(c.islower() for c in full)
                ):
                    continue
                parts = [
                    p
                    for p in re.split(r"[ -]+", full)
                    if p.lower() not in {"für", "und", "der", "des", "of", "and", "for"}
                ]
                if not parts or parts[0] != words[start].split("-")[0]:
                    continue
                if len(parts) == 1:
                    # Compound noun, e.g. Gesamtpuffer (GP).
                    if (
                        len(words[start:]) == 1
                        and full[0] == code[0]
                        and spells(full, code)
                    ):
                        found.add((full, code))
                        break
                elif "".join(p[0] for p in parts).upper() == code:
                    found.add((full, code))
                    break
    return found


def abbreviations(db):
    """Retain distinct meanings and prefer cited PDF entries."""
    entries = {}
    for i, group in enumerate(groups(db)):
        for code in group:
            if short_code(code):
                other = tuple(t for t in group if t != code)
                if not other or short_code(other[0]):
                    continue
                key = (code.casefold(), other[0].casefold())
                previous = entries.get(key)
                extra = previous[0][2:] if previous else ()
                entries[key] = ((code, *other, *extra), i < len(BASE_TERMS))
    return [entries[key] for key in sorted(entries)]


# Only take explicit, single-word equivalences. No inference from co-occurrence.
PAIR = re.compile(
    r"\b([^\W\d_]{4,48})[ \t]*\([ \t]*(?:auch:|auch(?=[ \t]+(?-i:[A-ZÄÖÜ]))|synonym:|engl\.?[:]?|englisch:)[ \t]+([^\W\d_]{3,48})[ \t]*\)",
    re.I,
)


def extract_pairs(text):
    if "(" not in text:
        return set()
    return {(a, b) for a, b in PAIR.findall(text) if a.casefold() != b.casefold()}


def update_pairs(db, doc, number, body, *, replace=False):
    if replace:
        db.execute("delete from term_pairs where doc=? and number=?", (doc, number))
    pairs = extract_pairs(body) | extract_abbreviations(body)
    if pairs:
        db.executemany(
            "insert or ignore into term_pairs values(?,?,?,?)",
            ((doc, number, a, b) for a, b in pairs),
        )


def install_terms(db):
    import analysis_inventory
    import terminology

    terminology.install(db)
    analysis_inventory.install(db)
    if db.execute(
        "select 1 from sqlite_master where type='index' and name='term_abbreviations'"
    ).fetchone():
        return
    with db:
        db.execute("begin immediate")
        db.execute("""create table if not exists term_pairs(
          doc text,number integer,term text,alias text,primary key(doc,number,term,alias)) without rowid""")
        db.execute(
            "create index if not exists term_pair_names on term_pairs(term,alias)"
        )
        db.execute("""create trigger if not exists clear_term_pairs after delete on documents
        begin delete from term_pairs where doc=old.id; end""")
        db.execute(
            "create index if not exists term_abbreviations on term_pairs(alias,term)"
        )
        for doc, n, text in db.execute(
            "select doc,number,body from pages where instr(body,'(') or instr(body,'=') or instr(body,':') or instr(body,'–') or instr(body,'—')"
        ):
            update_pairs(db, doc, n, text)


GIVEN = set(
    """anna andreas alex alexander barbara beat benjamin bruno christian christoph daniel david dominik emil eva fabian felix franz fritz georg hans heinz jakob jan jean johann john jonas josef klaus laura lea lisa lukas marco marcel maria markus martin max michael nicolas nico paul peter philipp reto robert rudolf sabine sandra sara silvio simon stefan susanne thomas urs walter werner""".split()
)
FAMILY = set(
    "müller mueller meier mayer maier mustermann muster schmid schmidt keller hunziker huber weber wagner zimmermann moser steiner schneider".split()
)
TECH = (
    "zeit",
    "stoff",
    "technik",
    "verfahren",
    "platte",
    "holz",
    "maschine",
    "bau",
    "schutz",
    "länge",
    "breite",
    "dicke",
    "verband",
    "norm",
    "werk",
    "qualität",
    "fläche",
    "system",
    "verbindung",
    "punkt",
    "festigkeit",
    "druck",
    "feuchte",
    "wert",
    "grad",
    "winkel",
    "schnitt",
    "kraft",
    "kosten",
    "puffer",
    "geschwindigkeit",
    "leistung",
    "prüfung",
    "ung",
    "keit",
    "heit",
    "tion",
    "board",
    "control",
    "management",
    "design",
)


def person(name):
    parts = name.replace("-", " ").split()
    if not parts:
        return True
    if parts[0].casefold() in GIVEN or (
        len(parts) > 1 and parts[-1].casefold() in FAMILY
    ):
        return True
    if len(parts) > 1 and (
        parts[0].rstrip(".").casefold() in {"prof", "dr", "herr", "frau"}
        or re.match(r"^[A-ZÄÖÜ]\.", name)
    ):
        return True
    if len(parts) > 1 and all(p.istitle() for p in parts):
        return not any(p.casefold().endswith(TECH) for p in parts)
    return False


# Keep technical terms with distinct vowels apart unless an inflection is known.
FORMS = {
    form.casefold(): singular
    for singular, forms in (
        ("Holz", "Holzes Hölzer Hölzern"),
        ("Brett", "Brettes Bretts Bretter Brettern"),
        ("Tür", "Türen"),
        ("Schraube", "Schrauben"),
        ("Platte", "Platten"),
        ("Balken", "Balkens"),
        ("Klebstoff", "Klebstoffs Klebstoffes Klebstoffe Klebstoffen"),
        ("Werkstoff", "Werkstoffs Werkstoffes Werkstoffe Werkstoffen"),
        ("Furnier", "Furniers Furniere Furnieren"),
        ("Säge", "Sägen"),
        ("Nagel", "Nagels Nägel Nägeln"),
        ("Baum", "Baumes Baums Bäume Bäumen"),
        ("Boden", "Bodens Böden"),
        ("Wand", "Wände Wänden"),
        ("Stuhl", "Stuhls Stuhles Stühle Stühlen"),
        ("Schrank", "Schranks Schrankes Schränke Schränken"),
    )
    for form in forms.split()
}


def key(word):
    return FORMS.get(word.casefold(), word).casefold()


def merge(base, pairs):
    groups = [list(g) for g in base]
    known = {key(w): i for i, g in enumerate(groups) for w in g}
    for term, alias in sorted(pairs, key=lambda p: (len(p[0]), p[0], p[1])):
        if person(term) or (alias and person(alias)):
            continue
        stem = key(term)
        i = known.get(stem)
        if i is None and len(stem) >= 4:
            for suffix in ("ern", "es", "er", "en", "em", "e", "s", "n"):
                if (
                    stem.endswith(suffix)
                    and len(stem) - len(suffix) >= 3
                    and stem[: -len(suffix)] in known
                ):
                    i = known[stem[: -len(suffix)]]
                    break
        if i is None:
            i = len(groups)
            groups.append([])
        known[stem] = i
        for word in (FORMS.get(term.casefold()), term, alias):
            if word and word not in groups[i]:
                groups[i].append(word)
    yield from map(tuple, groups)


def pairs(db):
    tables = {
        r[0]
        for r in db.execute(
            "select name from sqlite_master where name in ('term_pairs','analysis_terms')"
        )
    }
    for name in sorted(tables):
        yield from db.execute(f"select distinct term,alias from {name}")


def groups(db):

    yield from merge(BASE_TERMS, pairs(db))


def directory(db):
    """Live page counts, including saved analyses, with each page counted once."""
    for i, group in enumerate(groups(db)):
        expr = " OR ".join(phrase(tokens(t)) for t in group)
        n = db.execute(
            "select count(*) from pages where pages match ?", (expr,)
        ).fetchone()[0]
        yield group, n, ("Grundwortschatz" if i < len(BASE_TERMS) else "Aus PDF")


def phrase(words):
    return '"' + " ".join(words) + '"'


def literal(words):
    return " AND ".join('"' + w + '"*' for w in words)


class Terms(list):
    """Keep the original tokens available for display and literal ranking."""

    def __init__(self, db, words, expand):
        super().__init__(words)
        self.parts = []
        self.alternatives = []
        if not words or not expand:
            return
        mapping = {}
        for group in groups(db):
            if len(group) < 2:
                continue
            for name in group:
                key = tuple(tokens(name))
                mapping.setdefault(key, {}).update(
                    {tuple(tokens(other)): other for other in group if other != name}
                )
        i = 0
        while i < len(words):
            for size in range(min(5, len(words) - i), 0, -1):
                key = tuple(words[i : i + size])
                if key in mapping:
                    break
            options = list(mapping.get(key, {}).items())[:12]
            if options:
                self.alternatives.append((key, options))
                self.parts.append(
                    "("
                    + " OR ".join(
                        ["(" + literal(key) + ")"] + [phrase(t) for t, _ in options]
                    )
                    + ")"
                )
            else:
                self.parts.append(literal(key))
            i += size


def matching_aliases(db, pid, words, scope):
    """Report only alternatives responsible for the currently displayed hit."""

    def found(expr):
        if scope != "all":
            expr = f"{scope} : ({expr})"
        return db.execute(
            "select 1 from pages where rowid=? and pages match ?", (pid, expr)
        ).fetchone()

    result = []
    for key, options in getattr(words, "alternatives", ()):
        if not found(literal(key)):
            # FTS5 ignores umlauts. Read the actual spelling, e.g. Schubkästen,
            # rather than listing every matching spelling in the dictionary.
            expr = " OR ".join(phrase(t) for t, _ in options)
            if scope != "all":
                expr = f"{scope} : ({expr})"
            row = db.execute(
                """select highlight(pages,3,char(1),char(2)),
                    highlight(pages,4,char(1),char(2)) from pages
                    where rowid=? and pages match ?""",
                (pid, expr),
            ).fetchone()
            if row:
                for text in row:
                    for match in re.findall(r"\x01([^\x02]+)\x02", text or ""):
                        name = " ".join(match.split())
                        if name not in result and len(result) < 8:
                            result.append(name)
    return result


def match_query(words, scope):
    expr = (
        " AND ".join(words.parts)
        if getattr(words, "alternatives", None)
        else literal(words)
    )
    return expr if scope == "all" else f"{scope} : ({expr})"


def saved_page(db, pid):
    """Read the original index text separately from the unverified model output."""
    return db.execute(
        """select doc,number,name,method,body,notes,model,boxes
      from pages join documents on doc=id where pages.rowid=?""",
        (pid,),
    ).fetchone()


def needs_analysis(db, pid, words):
    """True for hits where the PDF index alone does not contain all search terms."""
    return (
        bool(words)
        and not db.execute(
            "select 1 from pages where rowid=? and pages match ?",
            (pid, match_query(words, "body")),
        ).fetchone()
    )


def tokens(s):
    return re.findall(r"[^\W_]+", s.casefold())


def page_index(db):
    """Connection-local lookup. FTS5 cannot index its doc metadata column."""
    db.execute("drop table if exists temp.page_lookup")
    db.execute(
        "create temp table page_lookup as select rowid pid,doc,number from pages"
    )
    db.execute("create index temp.by_document on page_lookup(doc,number,pid)")


def search(
    db,
    query="",
    doc=None,
    *,
    grouped=False,
    folder="",
    mode=0,
    scope="all",
    limit=None,
    synonyms=True,
):
    if scope not in SCOPES:
        raise ValueError("Unbekannter Suchbereich")
    preferred = bool(
        re.search(
            r"\b(?:norm(?:en)?|sia|din|iso)\b|\b\d+\.\d+\.\d+\b", query, re.IGNORECASE
        )
    )
    ref = re.search(
        r"\b(sia|din|iso)[ -]*(?:norm[ -]*)?(\d{2,6})(?::(\d{4}))?\b", query, re.I
    )
    if ref:
        query = query[: ref.start()] + " " + query[ref.end() :]
    if query.strip().casefold() not in {"sia", "din", "iso"}:
        query = re.sub(
            r"\b(?:norm(?:en)?|sia|din|iso)\b", " ", query, flags=re.IGNORECASE
        )
    if preferred:
        query = re.sub(
            r"\b(?:was|sagt|die|der|den|zu|laut|nach|gemäss|in|steht|zum)\b",
            " ",
            query,
            flags=re.IGNORECASE,
        )
    words = Terms(db, tokens(query), synonyms)
    where = []
    args = []
    if doc:
        where.append("doc=?")
        args.append(doc)
    if grouped and (doc or folder):
        # Unary + keeps SQLite from restarting the FTS scan once per candidate rowid.
        if doc:
            where.append("+pages.rowid in (select pid from page_lookup where doc=?)")
            args.append(doc)
        else:
            where.append("""+pages.rowid in (select pid from page_lookup where doc in
                (select doc from placement where folder=? or instr(folder,? || '/')=1))""")
            args.extend((folder, folder))
    if mode:
        condition = [
            "",
            "checked=0 and (warning<>'' or kind<>'')",
            "checked=0 and kind<>''",
            "1",
            "checked=1",
        ][mode]
        test = "not exists" if mode == 3 else "exists"
        where.append(
            f"{test} (select 1 from review r where r.doc=pages.doc and r.number=pages.number and {condition})"
        )
    if scope == "notes" and not words:
        where.append("notes<>''")
    if ref:
        # The identifier selects standards by filename. Keep course material for comparison.
        clause = "lower(name) like ?"
        args.append("%" + ref[1].lower() + "%" + ref[2] + "%" + (ref[3] or "") + "%")
        if words:
            where.append("(standard=0 or (" + clause + "))")
        else:
            where.append(
                "((standard=1 and "
                + clause
                + ") or (standard=0 and pages.rowid in (select rowid from pages where pages match ?)))"
            )
            args.append(match_query([ref[1], ref[2]], scope))
    if words:
        where.append("pages match ?")
        args.append(match_query(words, scope))
    # Direct source hits always precede hits that depend on generated text.
    priority = "0"
    if scope == "all" and words:
        priority = """case when notes='' then 0 when pages.rowid in
          (select rowid from pages where pages match ?) then 0 else 1 end"""
        args.insert(0, match_query(words, "body"))
    expanded = "0"
    if words.alternatives:
        expanded = "case when pages.rowid in (select rowid from pages where pages match ?) then 0 else 1 end"
        if scope == "all":
            # A literal note must not turn a PDF synonym into a literal PDF hit.
            expanded = """case
              when pages.rowid in (select rowid from pages where pages match ?) then 0
              when notes='' or pages.rowid in (select rowid from pages where pages match ?) then 1
              when pages.rowid in (select rowid from pages where pages match ?) then 0
              else 1 end"""
            args[1:1] = [
                match_query(list(words), "body"),
                match_query(words, "body"),
                match_query(list(words), "all"),
            ]
        else:
            args.insert(0, match_query(list(words), scope))
    if grouped:
        # Order within each PDF by relevance and page number. Return one row per PDF.
        score = "bm25(pages)" if words else "0"
        join = " join documents on doc=id" if ref else ""
        filters = " where " + " and ".join(where) if where else ""
        sql = f"""with hits as (
                select doc,number,{priority} as indirect,{expanded} as expanded,{score} as score from pages{join}{filters}
                order by indirect,expanded,score,number
            ), grouped as (
                select doc,min(2*indirect+expanded) tier,group_concat(number) numbers,coalesce(
                    min(case when indirect=0 and expanded=0 then score end),
                    min(case when indirect=0 then score end),
                    min(case when expanded=0 then score end),min(score)) best from hits group by doc
            )
            select doc,name,standard,total,numbers,tier/2 indirect,tier%2 expanded from grouped join documents on id=doc
            order by tier,best,name,doc"""
        return preferred, words, db.execute(sql, args)
    order = "indirect,expanded,rank," if words else ""
    sql = f"select pages.rowid as pid,doc,number,method,name,standard,model,total,{priority} as indirect,{expanded} as expanded from pages join documents on doc=id"
    if where:
        sql += " where " + " AND ".join(where)
    category = (
        ("standard desc," if preferred else "standard,") if limit is not None else ""
    )
    sql += " order by " + category + order + "name,number"
    if limit is not None:
        sql += " limit ?"
        args.append(limit)
    rows = db.execute(sql, args).fetchall()
    return preferred, words, rows


def stored_analyses(database, query="", limit=25):
    """Read saved answers and their corresponding PDF text from a local snapshot."""
    import sqlite3
    from contextlib import closing
    from pathlib import Path

    if limit < 1:
        raise ValueError("Mindestens einen Treffer anfordern.")
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("pragma query_only=on")
        db.execute("begin")
        _, words, rows = search(db, query, scope="notes", limit=limit)
        # Keep the snapshot open while resolving FTS row IDs.
        results = []
        for hit in rows:
            page = db.execute(
                "select body,notes from pages where rowid=?", (hit["pid"],)
            ).fetchone()
            results.append(
                {
                    key: hit[key]
                    for key in ("doc", "name", "standard", "number", "method", "model")
                }
                | dict(page)
                | {"synonyms": matching_aliases(db, hit["pid"], words, "notes")}
            )
        return results


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description="Gespeicherte Kambium-Analysen offline lesen"
    )
    parser.add_argument("database", help="Pfad zur library.sqlite")
    parser.add_argument("query", nargs="?", default="")
    parser.add_argument("--limit", type=int, default=25)
    args = parser.parse_args()
    print(json.dumps(stored_analyses(args.database, args.query, args.limit), indent=2))
