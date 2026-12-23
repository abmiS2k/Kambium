"""Offline page/term graph. Edges are looked up through terms, never a page cross product."""

import hashlib
import json
import re
from contextlib import closing

import evidence
from semantic_index import Index, concepts


def install(db):
    evidence.install(db)
    db.executescript("""
    create table if not exists graph_pages(doc text,number integer,digest blob,kind text,excerpt text,primary key(doc,number)) without rowid;
    create table if not exists graph_terms(doc text,number integer,term text,primary key(doc,number,term)) without rowid;
    create index if not exists term_pages on graph_terms(term,doc,number);
    create trigger if not exists clean_graph after delete on documents begin
    delete from graph_terms where doc=old.id;
    delete from graph_pages where doc=old.id;
    end;
    """)


def refresh(root, check=lambda: None):
    from library import connect

    with closing(connect(root)) as db:
        Index(db, lambda _: check())
        return rebuild(db, check)


def describe(body, summary, formula, pairs):
    words = concepts(body)
    tags = {
        w.lstrip("#").casefold()
        for w in words[:12]
        + [t for t in words if t.startswith("#")]
        + concepts(summary)[:4]
    }
    tags.update(t.casefold() for t in pairs.split("|") if t)
    kinds = []
    if formula:
        kinds.append("Formel")
    if pairs or re.search(
        r"\b(?:bezeichnet|definition|versteht man|bedeutet)\b", body, re.I
    ):
        kinds.append("Definition")
    if re.search(r"\b(?:beispiel|musterlösung|rechenbeispiel)\b", body, re.I):
        kinds.append("Beispiel")
    if re.search(
        r"\b(?:zeichnung|schnitt|grundriss|detail|skizze|massstab)\b", body, re.I
    ):
        kinds.append("Zeichnung")
    return tags, " · ".join(kinds) or "Fachtext"


def rebuild(db, check=lambda: None, progress=lambda _: None):
    cursor = changed = count = 0
    while True:
        check()
        rows = db.execute(
            """select p.rowid,p.doc,p.number,p.body,coalesce(h.summary,p.notes,''),p.method,g.digest,
        coalesce((select group_concat(formula,' | ') from equations where doc=p.doc and number=p.number),''),
        coalesce((select group_concat(term||'|'||alias,'|') from term_pairs where doc=p.doc and number=p.number),'') ||
        coalesce((select group_concat('|'||term||'|'||alias,'|') from analysis_terms where doc=p.doc and number=p.number),'')
        from pages p left join hermes_drafts h on h.doc=p.doc and h.number=p.number
        left join graph_pages g on g.doc=p.doc and g.number=p.number
        where p.rowid>? order by p.rowid limit 96""",
            (cursor,),
        ).fetchall()
        if not rows:
            return changed
        updates = []
        for cursor, doc, n, body, summary, method, old, formula, pairs in rows:
            body = body or ""
            sig = hashlib.sha256(
                json.dumps([2, body, summary, method, formula, pairs]).encode()
            ).digest()
            if sig == old:
                continue
            tags, kind = describe(body, summary, formula, pairs)
            excerpt = " ".join(body.split())[:210]
            if formula:
                excerpt = "Formel · " + formula[:140] + "\n" + excerpt
            excerpt = evidence.confidence(method, body, summary) + "\n" + excerpt
            updates.append(
                (doc, n, sig, kind, excerpt, tags, list(evidence.extract(body)))
            )
        if updates:
            with db:
                db.execute("begin immediate")
                for doc, n, sig, kind, excerpt, tags, claims in updates:
                    if not db.execute(
                        "select 1 from documents where id=?", (doc,)
                    ).fetchone():
                        continue
                    db.execute(
                        "insert or replace into graph_pages values(?,?,?,?,?)",
                        (doc, n, sig, kind, excerpt),
                    )
                    db.execute(
                        "delete from graph_terms where doc=? and number=?", (doc, n)
                    )
                    db.executemany(
                        "insert into graph_terms values(?,?,?)",
                        ((doc, n, t) for t in tags),
                    )
                    evidence.record(db, doc, n, claims)
                    changed += 1
        count += len(rows)
        progress(count)


def browse(db, term="", kind="", offset=0):
    args = []
    sql = "select g.*,d.name,d.standard from graph_pages g join documents d on d.id=g.doc "
    if term.strip():
        sql += "join graph_terms t on t.doc=g.doc and t.number=g.number where t.term=? "
        args.append(term.strip().casefold())
    else:
        sql += "where 1 "
    if kind:
        sql += "and g.kind like ? "
        args.append("%" + kind + "%")
    return db.execute(
        sql + "order by d.standard,d.name,g.number limit 101 offset ?", (*args, offset)
    ).fetchall()


def related(db, doc, n):
    cited = db.execute(
        """select target doc,dest number,reason,evidence,citation from hermes_links where doc=? and number=?
    union all select doc,number,reason,citation,evidence from hermes_links where target=? and dest=?""",
        (doc, n, doc, n),
    ).fetchall()
    links = {(r[0], r[1]): f"Beleg · {r[2]}\n«{r[3]}» ↔ «{r[4]}»" for r in cited}
    for other, num, tags in db.execute(
        """select b.doc,b.number,group_concat(b.term,', ')
    from graph_terms a join graph_terms b on b.term=a.term
    where a.doc=? and a.number=? and b.doc<>a.doc
    group by b.doc,b.number order by count(*) desc,b.doc,b.number limit 12""",
        (doc, n),
    ):
        links.setdefault((other, num), "Gemeinsame Begriffe · " + tags)
    result = []
    for key, why in links.items():
        row = db.execute(
            "select name,standard from documents where id=?", key[:1]
        ).fetchone()
        if row:
            result.append(
                dict(
                    doc=key[0], number=key[1], name=row[0], standard=row[1], reason=why
                )
            )
    return result
