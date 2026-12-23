"""Document categories are independent of course folders and original filenames."""

DEFAULTS = ("Lehrmittel", "Normen", "Skripts", "Zusatzunterlagen")
NORM = 2


def install(db):
    if db.execute(
        "select 1 from sqlite_master where name='category_created'"
    ).fetchone():
        return
    db.executescript("""
    create table if not exists categories(id integer primary key,name text unique not null);
    create table if not exists classification(doc text primary key,category integer not null);
    create table if not exists source_category(path text primary key,category integer not null);
    create trigger if not exists category_removed after delete on documents begin
      delete from classification where doc=old.id;
    end;
    create trigger if not exists category_source_removed after delete on sources begin
      delete from source_category where path=old.path;
    end;
    """)
    with db:
        db.executemany(
            "insert or ignore into categories values(?,?)", enumerate(DEFAULTS, 1)
        )
        rule = """case when standard then 2 when lower(name) like '%skript%' or lower(name) like '%script%' then 3
          when lower(name) like '%lehrmittel%' or lower(name) like '%fachbuch%' then 1 else 4 end"""
        db.execute(
            "insert or ignore into classification select id," + rule + " from documents"
        )
        db.execute(
            "create trigger if not exists category_created after insert on documents begin insert or replace into classification select id,"
            + rule
            + " from documents where id=new.id; end"
        )


def choices(db):
    return dict(db.execute("select id,name from categories order by id"))


def change(db, name, key=None):
    name = " ".join(name.split())
    if not name or len(name) > 45:
        raise ValueError("Bitte 1 bis 45 Zeichen verwenden.")
    if any(
        i != key and v.casefold() == name.casefold() for i, v in choices(db).items()
    ):
        raise ValueError("Diese Kategorie gibt es bereits.")
    with db:
        if key is None:
            return db.execute(
                "insert into categories(name) values(?)", (name,)
            ).lastrowid
        db.execute("update categories set name=? where id=?", (name, key))
        return key


def assign(db, keys, category):
    if category not in choices(db):
        raise ValueError("Kategorie nicht mehr verfügbar.")
    for key in keys:
        db.execute("update classification set category=? where doc=?", (category, key))
        db.execute(
            "update documents set standard=? where id=?", (int(category == NORM), key)
        )
