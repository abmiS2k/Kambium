"""Local immutable Hermes result snapshots, written with the live draft."""

from datetime import datetime

RATINGS = ("Ungeprüft", "Passt", "Teilweise", "Falsche Seite", "Inhalt falsch")


def install(db):
    db.execute("create table if not exists dismissed_runs(run text primary key)")
    db.execute("""create table if not exists run_results(
    run text, started real, scope text, doc text, number integer, model text,
    summary text, rating integer default 0, primary key(run,doc,number)) without rowid""")
    db.execute("create index if not exists results_pdf on run_results(doc)")
    db.execute("""create trigger if not exists remove_run_results after delete on documents begin
    delete from run_results where doc=old.id; end""")


def capture(db, audit, key, model, summary):
    if audit:
        db.execute(
            "insert into run_results(run,started,scope,doc,number,model,summary) values(?,?,?,?,?,?,?)",
            (*audit, *key, model, summary),
        )


def recover(db, state):
    # Before run IDs existed, only the most recent batch has known boundaries.
    if (
        not isinstance(state, dict)
        or not isinstance(state.get("run"), str)
        or not isinstance(state.get("model"), str)
    ):
        return
    if (
        any(
            type(state.get(k)) not in (int, float) or not 0 < state[k] < 1e11
            for k in ("saved", "started", "elapsed")
        )
        or type(state["saved"]) != int
    ):
        return
    if (
        state.get("audit_version")
        or state.get("benchmark")
        or not state.get("run")
        or state.get("phase") != "Beendet"
    ):
        return
    run = "legacy-" + state["run"]
    if db.execute("select 1 from dismissed_runs where run=?", (run,)).fetchone():
        return
    if db.execute("select 1 from run_results where run=?", (run,)).fetchone():
        return
    start = int(state["started"])
    end = int(state["started"] + state["elapsed"])
    with db:
        db.execute(
            """insert or ignore into run_results(run,started,scope,doc,number,model,summary)
        select ?,?,?,h.doc,h.number,a.model,h.summary from hermes_drafts h
        join analysis_source a using(doc,number)
        where a.model=? and cast(strftime('%s',a.stamp) as integer) between ? and ?
        order by a.stamp desc limit ?""",
            (
                run,
                state["started"],
                str(state.get("scope", "open")),
                state.get("model"),
                start,
                end,
                state["saved"],
            ),
        )


def runs(db):
    from analysis_inventory import SCOPES

    for (
        run,
        started,
        scope,
        count,
        checked,
        model,
    ) in db.execute("""select run,started,scope,count(*),sum(rating>0),
            case when count(distinct model)>1 then 'Mehrere Modelle' else min(model) end
            from run_results group by run order by started desc"""):
        date = datetime.fromtimestamp(started).strftime("%d.%m.%Y · %H:%M:%S")
        prefix = "Geschätzt · " if run.startswith("legacy-") else ""
        yield (
            run,
            f"{prefix}{date} · {SCOPES.get(scope, scope)} · {checked}/{count} geprüft\n{model} · {run[-8:]}",
        )
