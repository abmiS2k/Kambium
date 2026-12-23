"""Conservative, source-only checks. Never treat model output as an authoritative value."""

import re
from decimal import Decimal
from hashlib import sha256

SCALES = {
    "mm": ("mm", 1),
    "cm": ("mm", 10),
    "m": ("mm", 1000),
    "g": ("g", 1),
    "kg": ("g", 1000),
    "s": ("s", 1),
    "min": ("s", 60),
    "h": ("s", 3600),
    "%": ("%", 1),
    "°C": ("°C", 1),
    "kg/m³": ("kg/m³", 1),
    "N/mm²": ("MPa", 1),
    "MPa": ("MPa", 1),
}
VALUE = re.compile(
    r"([A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß -]{3,64}?)\s*(?:=|:| beträgt )\s*(-?\d{1,9}(?:[.,]\d{1,8})?)\s*("
    + "|".join(map(re.escape, SCALES))
    + r")\s*\.?"
)


def extract(text):
    for line in text.splitlines():
        match = VALUE.fullmatch(line.strip())
        if match:
            name, value, unit = match.groups()
            base, scale = SCALES[unit]
            amount = Decimal(value.replace(",", ".")) * scale
            yield (
                " ".join(name.casefold().split()),
                base,
                str(amount.normalize() if amount else 0),
                line.strip(),
            )


def install(db):
    db.executescript("""
    create table if not exists claims(doc text,number integer,attribute text,unit text,amount text,quote text,primary key(doc,number,quote)) without rowid;
    create index if not exists by_value on claims(attribute,unit,amount,doc,number,quote);
    create table if not exists decisions(key text primary key,doc text,target text,verdict text);
    create trigger if not exists clean_claims after delete on documents begin
    delete from claims where doc=old.id;
    delete from decisions where doc=old.id or target=old.id;
    end;
    """)


def record(db, doc, n, claims):
    db.execute("delete from claims where doc=? and number=?", (doc, n))
    db.executemany(
        "insert or ignore into claims values(?,?,?,?,?,?)",
        ((doc, n, *r) for r in claims),
    )


def cases(db, offset=0):
    rows = db.execute(
        """select a.doc,a.number,d.name,d.standard,a.quote,b.doc,b.number,e.name,e.standard,b.quote
    from claims a indexed by by_value cross join claims b indexed by by_value
    on a.attribute=b.attribute and a.unit=b.unit and a.amount<b.amount and a.doc<>b.doc
    join documents d on d.id=a.doc join documents e on e.id=b.doc
    order by a.attribute,a.unit,a.amount,a.doc,a.number,a.quote,b.amount,b.doc,b.number,b.quote limit 51 offset ?""",
        (offset,),
    )

    def side(r):
        return dict(zip(("doc", "number", "name", "standard", "quote"), r))

    result = []
    for row in rows:
        a, b = side(row[:5]), side(row[5:])
        key = sha256(repr(row[:2] + row[4:7] + row[9:]).encode()).hexdigest()
        saved = db.execute(
            "select verdict from decisions where key=?", (key,)
        ).fetchone()
        result.append((key, a, b, saved[0] if saved else "Offen"))
    return result


def decide(db, case, verdict):
    key, a, b, _ = case
    with db:
        if verdict == "Offen":
            db.execute("delete from decisions where key=?", (key,))
        elif verdict in ("Widerspruch", "Anderer Kontext"):
            db.execute(
                "insert or replace into decisions values(?,?,?,?)",
                (key, a["doc"], b["doc"], verdict),
            )
        else:
            raise ValueError(verdict)


def confidence(method, body, summary):
    labels = (
        ["OCR" if method == "OCR" else "PDF-Text"] if body.strip() else ["Text fehlt"]
    )
    if summary:
        labels.append("KI-Entwurf")

        def values(text):
            return set(re.findall(r"(?<!\w)\d+(?:[.,]\d+)?", text.replace(",", ".")))

        missing = values(summary) - values(body)
        if missing:
            labels.append(
                "Zahlen im Original prüfen · " + ", ".join(sorted(missing)[:4])
            )
    return " · ".join(labels)
