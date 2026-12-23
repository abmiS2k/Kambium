"""Offline retrieval. Cache Apple sentence vectors and compact trade vocabulary in SQLite."""

import base64
import hashlib
import json
import math
import subprocess
import sys
from array import array
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from heapq import nlargest
from pathlib import Path

from retrieval import BASE_TERMS, tokens
from topics import infer

HELPER = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "KambiumEmbeddings"
ALIASES = {s.casefold(): group[0].casefold() for group in BASE_TERMS for s in group}
IGNORE = set(
    "eine einen einem einer eines mehr wird oder werden sind zwischen durch diese dieser dieses diese auch nicht sich nach kann können immer muss müssen beim haben ohne wenn unter seite seiten alle wird with from this that werden über damit sowie einer dann".split()
)


@contextmanager
def encoder():
    if not HELPER.exists():
        yield lambda texts: [""] * len(texts)
        return
    with subprocess.Popen(
        [str(HELPER)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ) as proc:

        def encode(texts):
            proc.stdin.write(json.dumps(texts) + "\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        try:
            yield encode
        finally:
            proc.stdin.close()


def concepts(text):
    words = Counter(
        ALIASES.get(t, t)
        for t in tokens(text)
        if (len(t) >= 4 or t in ALIASES) and t not in IGNORE and t.isalpha()
    )
    return [w for w, _ in words.most_common(32)] + sorted("#" + t for t in infer(text))


def unpack(code):
    if not code:
        return "", b""
    name, data = code.split(":")
    return name, base64.b64decode(data, validate=True)


def signbits(data):
    return int("".join("1" if v > 0 else "0" for v in array("f", data)) or "0", 2)


def unit(data):
    vector = array("f", data)
    scale = math.sqrt(sum(x * x for x in vector)) or 1
    return [x / scale for x in vector]


class Index:
    def __init__(self, db, checkpoint):
        self.db = db
        self.postings = defaultdict(list)
        self.keys = {}
        self.signs = defaultdict(list)
        self.count = 0
        db.executescript("""
        create table if not exists page_vectors(doc text,number integer,digest blob,terms text,space text,vector blob,primary key(doc,number)) without rowid;
        create trigger if not exists remove_vectors after delete on documents begin
        delete from page_vectors where doc=old.id; end;
        """)
        # No live cursor or write lock during embedding or inference.
        with ExitStack() as stack:
            encode = None
            start = 0
            while True:
                checkpoint(self.count)
                rows = db.execute(
                    """select p.rowid pid,p.doc,p.number,p.body,v.digest,v.terms,v.space,v.vector
                from pages p left join page_vectors v on p.doc=v.doc and p.number=v.number
                where p.rowid>? order by p.rowid limit 96""",
                    (start,),
                ).fetchall()
                if not rows:
                    break
                start = rows[-1]["pid"]
                missing = []
                for r in rows:
                    key = (r["doc"], r["number"])
                    digest = hashlib.sha256(r["body"].encode()).digest()
                    if digest != r["digest"]:
                        missing.append((key, digest, r["body"]))
                    else:
                        self.add(key, json.loads(r["terms"]), r["space"], r["vector"])
                if missing:
                    if encode is None:
                        encode = stack.enter_context(encoder())
                    codes = encode(
                        [" ".join(text.split())[:1440] for _, _, text in missing]
                    )
                    updates = []
                    for (key, digest, text), code in zip(missing, codes, strict=True):
                        name, vector = unpack(code)
                        terms = concepts(text)
                        self.add(key, terms, name, vector)
                        updates.append((*key, digest, json.dumps(terms), name, vector))
                    with db:
                        db.executemany(
                            "insert or replace into page_vectors values(?,?,?,?,?,?)",
                            updates,
                        )
        checkpoint(self.count)

    def add(self, key, terms, name, vector):
        self.count += 1
        self.keys[key] = (terms, name, signbits(vector))
        if name:
            self.signs[name].append((key, self.keys[key][2]))
        for word in terms:
            self.postings[word].append(key)

    def vector(self, key):
        row = self.db.execute(
            "select vector from page_vectors where doc=? and number=?", key
        ).fetchone()
        return unit(row[0]) if row else []

    def related(self, key):
        terms, name, bits = self.keys[key]
        scores = Counter()
        for word in terms:
            matches = self.postings[word]
            if len(matches) > max(50, self.count // 5):
                continue
            weight = math.log((self.count + 1) / len(matches))
            for target in matches:
                if target[0] != key[0]:
                    scores[target] += weight
        top = dict(scores.most_common(24))
        if name:
            vec = self.vector(key)
            near = nlargest(
                24,
                (
                    (-(bits ^ mask).bit_count(), other)
                    for other, mask in self.signs[name]
                    if other[0] != key[0]
                ),
            )
            for _, target in near:
                similarity = sum(x * y for x, y in zip(vec, self.vector(target)))
                if similarity > 0.40:
                    top[target] = scores[target] + similarity * 8
        return sorted(top, key=top.get, reverse=True)[:8]
