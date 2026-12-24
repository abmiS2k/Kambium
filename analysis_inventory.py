"""Page selection and provenance shared by the desktop and Hermes."""

from datetime import datetime

SCOPES = {
    "open": "Noch nie analysiert",
    "other": "Mit anderem Modell analysiert",
    "current": "Mit aktuellem Modell analysiert",
    "incomplete": "Unvollständig oder Modell unbekannt",
    "all": "Alle erneut analysieren",
}


def model_name(label):
    for prefix in ("Wiederverwendet · ", "llama.cpp · ", "Rapid-MLX · "):
        if label.startswith(prefix):
            return label[len(prefix) :].strip()
    if label in ("Hermes · Kambium-Skill", "Grafikanalyse"):
        return ""
    return label.strip()


def install(db):
    import run_archive

    run_archive.install(db)
    if db.execute(
        "select 1 from sqlite_master where name='inventory_ready'"
    ).fetchone():
        return
    with db:
        db.execute("begin immediate")
        if db.execute(
            "select 1 from sqlite_master where name='inventory_ready'"
        ).fetchone():
            return
        db.execute(
            "create table analysis_source(doc text,number integer,model text,stamp text,partial integer,primary key(doc,number)) without rowid"
        )
        db.execute(
            "create table model_activity(day text, model text, count integer,primary key(day,model)) without rowid"
        )
        db.execute(
            "create table analysis_pending(doc text,number integer,task text,primary key(doc,number)) without rowid"
        )
        db.execute("""create trigger inventory_legacy after insert on hermes_drafts begin
          insert or ignore into analysis_source values(new.doc,new.number,'',null,1);
        end""")
        db.execute("""create trigger inventory_ready after delete on documents begin
          delete from analysis_source where doc=old.id;
          delete from analysis_pending where doc=old.id;
        end""")
        for (
            doc,
            n,
            label,
            size,
        ) in db.execute("""select doc,number,coalesce(model,''), length(trim(coalesce(notes,''))) from pages
        where coalesce(notes,'')<>'' or coalesce(model,'')<>''"""):
            model = model_name(label)
            db.execute(
                "insert into analysis_source values(?,?,?,null,?)",
                (doc, n, model, int(not model or size < 10)),
            )

        db.execute(
            "insert or ignore into analysis_source select doc,number,'',null,1 from hermes_drafts"
        )


def record(db, doc, n, label):
    """Part of the transaction committing a valid answer."""
    model = model_name(label)
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    db.execute(
        "insert or replace into analysis_source values(?,?,?,?,?)",
        (doc, n, model, now, int(not model)),
    )
    db.execute(
        "insert into model_activity values(?,?,1) on conflict(day,model) do update set count=count+1",
        (now[:10], model or label),
    )
    db.execute("delete from analysis_pending where doc=? and number=?", (doc, n))


def summary(db, model):
    counts = dict.fromkeys(SCOPES, 0)
    counts["all"] = db.execute(
        "select coalesce(sum(total),0) from documents"
    ).fetchone()[0]
    models = []
    for label, partial, n, latest in db.execute(
        "select model,partial,count(*),max(stamp) from analysis_source group by model,partial order by count(*) desc"
    ):
        scope = "incomplete" if partial else "current" if label == model else "other"
        counts[scope] += n
        models.append(
            dict(model=label or "Unbekannt", pages=n, last=latest, scope=scope)
        )
    counts["open"] = max(0, counts["all"] - sum(m["pages"] for m in models))
    history = [
        dict(r)
        for r in db.execute(
            "select day,model,count from model_activity order by day desc,model limit 30"
        )
    ]
    return dict(scopes=counts, models=models, history=history)


def select(db, state, model):
    if state.get("graph_only"):
        return []
    scope = state.get("scope", "open")
    condition = {
        "open": "a.doc is null and h.doc is null and o.doc is null",
        "current": "a.partial=0 and a.model=:model",
        "other": "a.partial=0 and a.model<>:model",
        "incomplete": "a.partial=1",
        "all": "1",
    }[scope]
    task = state["task"]
    with db:
        db.execute("begin immediate")
        if not state.get("continue_queue"):
            db.execute("delete from analysis_pending")
            db.execute(
                f"""insert into analysis_pending
              select p.doc,p.number,:task from page_lookup p join documents d on d.id=p.doc
              left join analysis_source a on a.doc=p.doc and a.number=p.number
              left join hermes_drafts h on h.doc=p.doc and h.number=p.number
              left join other_drafts o on o.doc=p.doc and o.number=p.number
              where {condition} order by d.standard,p.doc,p.number limit :limit""",
                dict(task=task, limit=state["limit"] or -1, model=model),
            )
        return [
            tuple(r)
            for r in db.execute(
                """select p.doc,p.number from analysis_pending p join documents d on d.id=p.doc
          where task=? order by d.standard,p.doc,p.number""",
                (task,),
            )
        ]


def finish_group(db, keys, task):
    # Successful writes already removed their queue entry atomically.
    with db:
        for key in keys:
            if db.execute(
                "delete from analysis_pending where doc=? and number=? and task=?",
                (*key, task),
            ).rowcount:
                db.execute(
                    """insert into analysis_source values(?,?,'',null,1)
                on conflict(doc,number) do update set partial=1""",
                    key,
                )
