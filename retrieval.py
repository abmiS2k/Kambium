"""Offline retrieval over a Kambium SQLite library. Only Python and SQLite FTS5."""

import re

SCOPES = ("all", "body", "notes")


def match_query(words, scope):
    expr = " AND ".join('"' + w + '"*' for w in words)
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
    db.execute("create temp table page_lookup as select rowid pid,doc from pages")
    db.execute("create index temp.by_document on page_lookup(doc,pid)")


def search(
    db, query="", doc=None, *, grouped=False, folder="", mode=0, scope="all", limit=None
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
    query = re.sub(r"\b(?:norm(?:en)?|sia|din|iso)\b", " ", query, flags=re.IGNORECASE)
    if preferred:
        query = re.sub(
            r"\b(?:was|sagt|die|der|den|zu|laut|nach|gemäss|in|steht|zum)\b",
            " ",
            query,
            flags=re.IGNORECASE,
        )
    words = tokens(query)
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
    if grouped:
        # Order within each PDF by relevance and page number. Return one row per PDF.
        score = "bm25(pages)" if words else "0"
        join = " join documents on doc=id" if ref else ""
        filters = " where " + " and ".join(where) if where else ""
        sql = f"""with hits as (
                select doc,number,{priority} as indirect,{score} as score from pages{join}{filters}
                order by indirect,score,number
            ), grouped as (
                select doc,min(indirect) indirect,coalesce(min(case when indirect=0 then score end),min(score)) best,group_concat(number) numbers from hits group by doc
            )
            select doc,name,standard,total,numbers,indirect from grouped join documents on id=doc
            order by indirect,best,name,doc"""
        return preferred, words, db.execute(sql, args)
    order = "indirect,rank," if words else ""
    sql = f"select pages.rowid as pid,doc,number,method,name,standard,model,total,{priority} as indirect from pages join documents on doc=id"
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
        _, _, rows = search(db, query, scope="notes", limit=limit)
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
