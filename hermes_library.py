"""Kambium side of the local Hermes workflow. No model or network calls."""

import hashlib
import re
from pathlib import Path

from formulas import index_page
from topics import install_topics, plain_notes, split_topic

MODEL = "Hermes · Kambium-Skill"


def install(db):
    import knowledge

    knowledge.install(db)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS reusable_pages(signature blob primary key,doc text,number integer);
    CREATE INDEX IF NOT EXISTS reuse_source ON reusable_pages(doc);
    CREATE TRIGGER IF NOT EXISTS clear_reuse AFTER DELETE ON documents BEGIN
      DELETE FROM reusable_pages WHERE doc=old.id;
    END;
    CREATE TABLE IF NOT EXISTS hermes_drafts(
      doc TEXT, number INTEGER, summary TEXT NOT NULL, PRIMARY KEY(doc,number));
    CREATE TABLE IF NOT EXISTS hermes_links(
      doc TEXT, number INTEGER, target TEXT, dest INTEGER, reason TEXT, evidence TEXT, citation TEXT,
      PRIMARY KEY(doc,number,target,dest));
    CREATE INDEX IF NOT EXISTS hermes_reverse ON hermes_links(target,dest);
    CREATE TRIGGER IF NOT EXISTS clear_hermes AFTER DELETE ON documents BEGIN
      DELETE FROM hermes_drafts WHERE doc=old.id;
      DELETE FROM hermes_links WHERE doc=old.id OR target=old.id;
    END;
    """)


def access(root):
    path = root / "hermes-mcp.enabled"
    return path.is_file() and not path.is_symlink()


def stats(db):
    docs, total = db.execute(
        "select count(*),coalesce(sum(total),0) from documents"
    ).fetchone()
    done = db.execute("select count(*) from hermes_drafts").fetchone()[0]
    hermes_done = done
    done += db.execute("select count(*) from other_drafts").fetchone()[0]
    links = db.execute("select count(*) from hermes_links").fetchone()[0]
    return dict(
        documents=docs,
        pages=total,
        hermes_done=hermes_done,
        done=done,
        remaining=total - done,
        links=links,
    )


def references(db, doc, n):
    return db.execute(
        """select l.target id,l.dest page,d.name,l.reason,l.citation quote from hermes_links l
        join documents d on d.id=l.target where l.doc=?1 and l.number=?2
        union all select l.doc,l.number,d.name,l.reason,l.evidence from hermes_links l
        join documents d on d.id=l.doc where l.target=?1 and l.dest=?2
        order by name,page""",
        (doc, n),
    ).fetchall()


def page(db, ref):
    match = re.fullmatch(r"([0-9a-f]{64}):([1-9][0-9]{0,6})", ref)
    if match:
        row = db.execute(
            """select p.rowid pid,p.doc,p.number,p.body,p.method,p.notes,p.model,d.name,d.standard,d.total
        from page_lookup m join pages p on p.rowid=m.pid and p.doc=m.doc and p.number=m.number
        join documents d on d.id=p.doc where m.doc=? and m.number=?""",
            (match[1], int(match[2])),
        ).fetchone()
        if row:
            return row
    raise ValueError("Unbekannte Seite. Bitte Bestand neu abrufen.")


def info(row):
    return dict(
        ref=f"{row['doc']}:{row['number']}",
        pdf=Path(row["name"]).name,
        page=row["number"],
        standard=bool(row["standard"]),
    )


def read(db, ref, offset=0):
    row = page(db, ref)
    body = row["body"]
    end = offset + 9000
    return dict(
        **info(row),
        total=row["total"],
        method=row["method"],
        text=body[offset:end],
        next_offset=end if len(body) > end else None,
        links=[
            dict(
                ref=f"{r['id']}:{r['page']}",
                pdf=Path(r["name"]).name,
                reason=r["reason"],
                quote=r["quote"],
            )
            for r in references(db, row["doc"], row["number"])[:12]
        ],
    )


def picture(root, db, ref):
    import pdf_backend
    from structure import resolve_pdf

    row = page(db, ref)
    data = resolve_pdf(root, db, row["doc"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != row["doc"]:
        raise ValueError("Quelle geändert. Zuerst Bestand prüfen.")
    with pdf_backend.open(stream=data) as doc:
        return doc[row["number"] - 1].png(1800)


def queue(db, doc="", offset=0):
    rows = db.execute(
        """select m.doc,m.number,d.name,d.standard from page_lookup m
      join documents d on m.doc=d.id left join hermes_drafts h on h.doc=m.doc and h.number=m.number
      where h.doc is null and not exists(select 1 from other_drafts o where o.doc=m.doc and o.number=m.number) and (?1='' or m.doc=?1) order by d.standard,m.doc,m.number limit 10 offset ?2""",
        (doc, offset),
    )
    return [info(row) for row in rows]


def find(db, query, exclude=""):
    from retrieval import tokens

    words = tokens(query)[:10]
    if not words:
        raise ValueError("Bitte Fachbegriffe eingeben.")
    expr = (
        "body : ("
        + " AND ".join('"' + word.replace('"', '""') + '"*' for word in words)
        + ")"
    )
    rows = db.execute(
        """select p.doc,p.number,d.name,d.standard,snippet(pages,3,'','', ' … ',45) excerpt
      from pages p join documents d on d.id=p.doc where pages match ? and p.doc<>?
      order by rank limit 12""",
        (expr, exclude),
    )
    return [dict(**info(row), excerpt=row["excerpt"]) for row in rows]


def quote(body, s):
    cleaned = " ".join(s.split())
    if len(cleaned) < 6 or cleaned not in " ".join(body.split()):
        raise ValueError("Beleg fehlt im Seitentext. Beide Zitate wörtlich kopieren.")
    return cleaned


def retire(db, doc, n, *, keep_links=False):
    for table in (
        "hermes_drafts",
        "hermes_links",
        "reusable_pages",
        "other_drafts",
        "graph_pages",
        "graph_terms",
        "claims",
    ):
        if keep_links and table == "hermes_links":
            continue
        db.execute(f"delete from {table} where doc=? and number=?", (doc, n))


def save(
    db, ref, summary, links, *, model=MODEL, replace=False, keep_links=False, audit=None
):
    """One atomic draft per page. Only explicit local jobs may replace a draft."""
    body, topic = split_topic(plain_notes(summary))
    if len(body) < 10:
        raise ValueError("Aussagekräftige Zusammenfassung fehlt.")
    install_topics(db)
    with db:
        db.execute("begin immediate")
        row = page(db, ref)
        key = (row["doc"], row["number"])
        if audit:
            from run_archive import capture

            capture(db, audit, key, model, body)
        if replace:
            retire(db, *key, keep_links=keep_links)
            db.execute("delete from page_topics where doc=? and number=?", key)
        old = db.execute(
            "select summary from hermes_drafts where doc=? and number=?", key
        ).fetchone()
        if old and old[0] != body:
            raise ValueError("Schon analysiert. Bestehender Entwurf bleibt erhalten.")
        db.execute("insert or ignore into hermes_drafts values(?,?,?)", (*key, body))
        for link in links:
            other = page(db, link["target"])
            if other["doc"] == key[0]:
                raise ValueError("Nur Querverweise zwischen verschiedenen PDFs.")
            args = (*key, other["doc"], other["number"])
            if not db.execute(
                "select 1 from hermes_links where target=? and dest=? and doc=? and number=?",
                args,
            ).fetchone():
                db.execute(
                    "insert or ignore into hermes_links values(?,?,?,?,?,?,?)",
                    (
                        *args,
                        link["reason"].strip(),
                        quote(row["body"], link["source_quote"]),
                        quote(other["body"], link["target_quote"]),
                    ),
                )
        db.execute("delete from other_drafts where doc=? and number=?", key)
        if replace or (
            (not row["notes"] or row["model"] == "Grafikanalyse") and not old
        ):
            import analysis_inventory
            import terminology

            analysis_inventory.record(db, *key, model)
            terminology.index(db, *key, row["body"], body)
            visual = db.execute(
                "select description from graphic_notes where doc=? and number=?", key
            ).fetchone()
            if visual:
                body += "\n\n" + visual[0]
            db.execute(
                "update pages set notes=?,model=? where rowid=?",
                (body, model, row["pid"]),
            )
            index_page(db, *key, row["body"], body)
            if topic:
                db.execute(
                    "insert or ignore into page_topics values(?,?,?)", (*key, topic)
                )
    return dict(
        saved=ref,
        linked=len(references(db, *key)),
        existing_notes_preserved=bool(row["notes"]) and not replace,
    )
