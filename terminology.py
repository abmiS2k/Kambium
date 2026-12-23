"""Source-backed glossary. Keep the original spellings for search and citations."""

import re


def install(db):
    db.executescript("""
    create table if not exists other_drafts(doc text,number integer,primary key(doc,number)) without rowid;
    create trigger if not exists clear_other_drafts after delete on documents begin
      delete from other_drafts where doc=old.id;
    end;

    create table if not exists analysis_terms(doc text,number integer,term text,alias text,primary key(doc,number,term,alias)) without rowid;
    create trigger if not exists clear_analysis_terms after delete on documents begin
      delete from analysis_terms where doc=old.id;
    end;
    """)

    if not db.execute(
        "select 1 from sqlite_master where name='analysis_term_names'"
    ).fetchone():
        with db:
            db.execute("begin immediate")
            for doc, n, body, notes, model in db.execute(
                """select doc,number,body,notes,model from pages where coalesce(notes,'')<>'' and coalesce(model,'')<>'Grafikanalyse'"""
            ):
                index(db, doc, n, body or "", notes)
                db.execute(
                    "insert or ignore into other_drafts select ?1,?2 where not exists(select 1 from hermes_drafts where doc=?1 and number=?2)",
                    (doc, n),
                )
            db.execute(
                "create index if not exists analysis_term_names on analysis_terms(term,alias)"
            )


def index(db, doc, n, body, summary):
    from retrieval import extract_abbreviations, extract_pairs, person

    pairs = extract_pairs(summary) | extract_abbreviations(summary)
    for line in re.findall(r"(?im)^fachbegriffe?\s*:\s*(.+)$", summary):
        for word in re.split("[,;·]", line):
            word = word.strip().strip(".")
            if re.fullmatch(r"[A-ZÄÖÜ][a-zäöüß-]{3,55}", word):
                pairs.add((word, ""))
    original = set(re.findall(r"[^\W\d_]+", body.casefold()))

    def anchored(name):
        return all(t in original for t in re.findall(r"[^\W\d_]+", name.casefold()))

    db.execute("delete from analysis_terms where doc=? and number=?", (doc, n))
    db.executemany(
        "insert or ignore into analysis_terms values(?,?,?,?)",
        (
            (doc, n, t, a)
            for t, a in pairs
            if anchored(t)
            and anchored(a)
            and not person(t)
            and (not a or not person(a))
        ),
    )


def sources(db, group, short):
    terms = (group[1],) if short else group
    params = ",".join("?" for _ in terms)
    condition = f"term in ({params})" + (" and alias=?" if short else "")
    args = (*terms, group[0]) if short else terms
    return db.execute(
        f"""select name,number,doc,min(ai) from (
    select doc,number,0 ai from term_pairs where {condition} union all
    select doc,number,1 ai from analysis_terms where {condition})
    join documents on id=doc group by doc,number order by min(ai),name,number limit 3""",
        args + args,
    ).fetchall()
