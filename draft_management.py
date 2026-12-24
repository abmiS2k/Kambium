"""Model-filtered current drafts. Archived versions are managed separately."""

import formulas
import hermes_library

ROWS = """select h.doc,h.number,d.name,h.summary,coalesce(a.model,'') model,a.stamp
from hermes_drafts h join documents d on d.id=h.doc
left join analysis_source a on a.doc=h.doc and a.number=h.number
union all
select o.doc,o.number,d.name,p.notes,coalesce(a.model,''),a.stamp
from other_drafts o join documents d on d.id=o.doc
join page_lookup m on m.doc=o.doc and m.number=o.number
join pages p on p.rowid=m.pid and p.doc=o.doc and p.number=o.number
left join analysis_source a on a.doc=o.doc and a.number=o.number
where not exists(select 1 from hermes_drafts h where h.doc=o.doc and h.number=o.number)"""


def select(db, model=None, query="", limit=None, offset=0):
    return db.execute(
        f"""select * from ({ROWS}) where (?1 is null or model=?1)
    and (?2='' or instr(lower(summary),lower(?2)) or instr(lower(name),lower(?2)))
    order by stamp desc,name,number limit ?3 offset ?4""",
        (model, query, limit or -1, offset),
    ).fetchall()


def models(db):
    return db.execute(
        f"select model,count(*) from ({ROWS}) group by model order by count(*) desc"
    ).fetchall()


def remove(db, rows):
    # Recheck the exact confirmed selection under the write lock.
    with db:
        db.execute("begin immediate")
        for r in rows:
            key = (r["doc"], r["number"])
            current = db.execute(
                f"select * from ({ROWS}) where doc=? and number=?", key
            ).fetchone()
            if not current or tuple(current) != tuple(r):
                raise ValueError(
                    "Entwürfe geändert. Bitte aktualisieren und erneut auswählen."
                )
            page = hermes_library.page(db, f"{key[0]}:{key[1]}")
            visual = db.execute(
                "select description from graphic_notes where doc=? and number=?", key
            ).fetchone()
            notes = visual[0] if visual else ""
            hermes_library.retire(db, *key)
            for table in ("analysis_source", "analysis_terms", "page_topics"):
                db.execute(f"delete from {table} where doc=? and number=?", key)
            db.execute(
                "update pages set notes=?,model=? where rowid=?",
                (notes, "Grafikanalyse" if notes else "", page["pid"]),
            )
            formulas.index_page(db, *key, page["body"], notes)
