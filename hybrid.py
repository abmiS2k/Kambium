"""Intent-aware full text with bounded, offline expansion from the top source."""

import re

from retrieval import search
from semantic_index import concepts, unit

INTENTS = [
    ("Formel", r"wie (?:berechne|ermittle) ich|berechnung|formel|calculate"),
    ("Definition", r"was (?:ist|bedeutet|sind)|definition|what is"),
    ("Zeichnung", r"(?:technische )?(?:zeichnung|skizze|grundriss|drawing)"),
    ("Beispiel", r"beispiel|example"),
]


def intent(query):
    for kind, prefix in INTENTS:
        rest = re.sub(
            r"^\s*(?:"
            + prefix
            + r")\b[\s:]*(?:(?:von|für|zu|die|das|der|ein|eine|den|einen|of|the)\s+)*",
            "",
            query,
            flags=re.I,
        ).strip(" ?")
        if (
            rest
            and rest != query.strip(" ?")
            and re.match(r"^\s*(?:" + prefix + r")\b", query, re.I)
        ):
            return kind, rest
    return "", query


def lookup(
    db, query, doc=None, *, folder="", mode=0, scope="all", synonyms=True, grouped=True
):
    kind, term = intent(query) if synonyms else ("", query)
    pref, words, results = search(
        db,
        term,
        doc,
        grouped=True,
        folder=folder,
        mode=mode,
        scope=scope,
        synonyms=synonyms,
    )
    if not synonyms or not words:
        return pref, words, results
    rows = [dict(r) for r in results]
    if kind:

        def rank(r):
            first = int(r["numbers"].split(",", 1)[0])
            hit = db.execute(
                "select kind from graph_pages where doc=? and number=?",
                (r["doc"], first),
            ).fetchone()
            return r["indirect"], r["expanded"], not (hit and kind in hit[0])

        rows[:60] = sorted(rows[:60], key=rank)
    if not (
        mode or doc or folder or scope != "all" or pref or re.search(r'[0-9"«»]', query)
    ):
        rows.extend(expand(db, term, rows))
    return pref, words, rows


def expand(db, query, rows):
    seen = {r["doc"] for r in rows}
    matches = {}
    terms = concepts(query)
    for term in terms[:5]:
        for key in db.execute(
            "select doc,number from graph_terms where term=? limit 64",
            (term.lstrip("#").casefold(),),
        ):
            if key[0] not in seen:
                matches[tuple(key)] = (1, "Verwandter Begriff")
    if rows and not rows[0]["indirect"]:
        seed = (rows[0]["doc"], int(rows[0]["numbers"].split(",")[0]))
        for row in db.execute(
            """select target,dest from hermes_links where doc=? and number=?
        union all select doc,number from hermes_links where target=? and dest=? limit 10""",
            seed + seed,
        ):
            if row[0] not in seen:
                matches[tuple(row)] = (3, "Querverweis")
        if db.execute(
            "select 1 from sqlite_master where name='page_vectors'"
        ).fetchone():
            vector = db.execute(
                "select space,vector from page_vectors where doc=? and number=? and space<>''",
                seed,
            ).fetchone()
            if vector:
                base = unit(vector[1])
                for doc, n, data in db.execute(
                    """with candidates as (
                select b.doc,b.number from graph_terms a join graph_terms b on a.term=b.term
                where a.doc=? and a.number=? and b.doc<>a.doc limit 160)
                select distinct v.doc,v.number,v.vector from candidates c join page_vectors v on v.doc=c.doc and v.number=c.number
                where v.space=? limit 64""",
                    (*seed, vector[0]),
                ):
                    if doc in seen or len(data) != len(vector[1]):
                        continue
                    sim = sum(a * b for a, b in zip(base, unit(data)))
                    if sim >= 0.76:
                        matches[(doc, n)] = max(
                            matches.get((doc, n), (0, "")),
                            (1 + sim, "Ähnlicher Inhalt"),
                        )
    for (doc, n), (score, why) in sorted(matches.items(), key=lambda k: -k[1][0]):
        if doc in seen or (score == 1 and len(terms) > 1):
            continue
        r = db.execute(
            "select name,total,standard from documents where id=?", (doc,)
        ).fetchone()
        if r:
            yield dict(r, doc=doc, numbers=str(n), indirect=0, expanded=1, related=why)
            seen.add(doc)
            if len(seen) >= len(rows) + 6:
                break
