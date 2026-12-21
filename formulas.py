"""Offline formula catalogue and bounded arithmetic for untrusted source text."""

import ast
import math
import operator
import re
from contextlib import closing
from decimal import Decimal, localcontext
from fractions import Fraction

STARTERS = [
    ("Plattenfläche", "A = l * b", "m²", ["Länge (m)", "Breite (m)"]),
    ("Holzvolumen", "V = l * b * h", "m³", ["Länge (m)", "Breite (m)", "Dicke (m)"]),
    ("Masse aus Rohdichte", "m = rho * V", "kg", ["Rohdichte (kg/m³)", "Volumen (m³)"]),
    (
        "Holzfeuchte",
        "u = (m_feucht - m_darr) / m_darr * 100",
        "%",
        ["Feuchtmasse (g)", "Darrmasse (g)"],
    ),
    (
        "Schnittgeschwindigkeit",
        "v_c = pi * D * n / 60000",
        "m/s",
        ["Durchmesser (mm)", "Drehzahl (1/min)"],
    ),
    (
        "Drehzahl",
        "n = v_c * 60000 / (pi * D)",
        "1/min",
        ["Schnittgeschwindigkeit (m/s)", "Durchmesser (mm)"],
    ),
    (
        "Vorschubgeschwindigkeit",
        "v_f = f_z * z * n / 1000",
        "m/min",
        ["Zahnvorschub (mm)", "Zähne", "Drehzahl (1/min)"],
    ),
    ("Diagonale", "d = sqrt(a**2 + b**2)", "mm", ["Seite a (mm)", "Seite b (mm)"]),
]
OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
NAME = r"[^\W\d_]\w{0,15}"


def parse(line):
    if len(line) > 180 or not line.isprintable():
        raise ValueError
    line = (
        line.replace("·", "*")
        .replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace("^", "**")
        .replace("²", "**2")
        .replace("³", "**3")
        .replace("π", "pi")
        .replace("√(", "sqrt(")
    )
    line = re.sub(r"(?<=\d),(?=\d)", ".", line)
    line = re.sub(r"(?<=[\w)])\s+[xX]\s+(?=[\w(])", " * ", line)
    lhs, sep, rhs = line.partition("=")
    lhs = lhs.strip()
    if not sep or not re.fullmatch(NAME, lhs) or lhs in ("pi", "sqrt") or "#" in rhs:
        raise ValueError
    try:
        node = ast.parse(rhs.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        raise ValueError from None
    names = []

    def check(n):
        if (
            isinstance(n, ast.Name)
            and re.fullmatch(NAME, n.id)
            and n.id not in (lhs, "sqrt")
        ):
            if n.id != "pi" and n.id not in names:
                names.append(n.id)
        elif (
            isinstance(n, ast.Constant)
            and type(n.value) in (float, int)
            and math.isfinite(n.value)
        ):
            pass
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
            check(n.operand)
        elif isinstance(n, ast.BinOp) and type(n.op) in OPS:
            if isinstance(n.op, ast.Pow) and not (
                isinstance(n.right, ast.Constant) and n.right.value in (2, 3)
            ):
                raise ValueError
            check(n.left)
            check(n.right)
        elif (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "sqrt"
            and len(n.args) == 1
            and not n.keywords
        ):
            check(n.args[0])
        else:
            raise ValueError

    check(node)
    if not 1 <= len(names) <= 8:
        raise ValueError
    return lhs, node, names


def calculate(node, values):
    """Evaluate the validated expression with exact unit conversions and bounded powers."""

    def run(n):
        if isinstance(n, ast.Constant):
            result = Fraction(str(n.value))
        elif isinstance(n, ast.Name):
            result = (
                Fraction("3.1415926535897932384626433832795028841971693993751")
                if n.id == "pi"
                else Fraction(values[n.id])
            )
        elif isinstance(n, ast.Call):
            arg = run(n.args[0])
            a, b = math.isqrt(arg.numerator), math.isqrt(arg.denominator)
            if a * a == arg.numerator and b * b == arg.denominator:
                result = Fraction(a, b)
            else:
                with localcontext() as ctx:
                    ctx.prec = 55
                    result = Fraction(
                        (Decimal(arg.numerator) / Decimal(arg.denominator)).sqrt()
                    )
        elif isinstance(n, ast.UnaryOp):
            result = (-1 if isinstance(n.op, ast.USub) else 1) * run(n.operand)
        else:
            result = OPS[type(n.op)](run(n.left), run(n.right))
        if max(result.numerator.bit_length(), result.denominator.bit_length()) > 2048:
            raise ValueError
        return result

    return run(node)


# Automatic extraction is stricter than the calculator's expression parser.
QUANTITIES = frozenset(
    """
    länge breite dicke höhe tiefe radius durchmesser umfang fläche volumen
    masse gewicht dichte rohdichte holzfeuchte kraft druck leistung arbeit
    zeit dauer geschwindigkeit drehzahl vorschub preis kosten menge anzahl
    lohn ertrag gewinn umsatz rabatt material verschnitt zuschlag faktor
    length width height thickness area volume density mass time speed cost
    pi rho phi alpha beta gamma delta sigma tau omega
""".split()
)


def symbol(name):
    word = name.casefold()
    if word in QUANTITIES or word.endswith(
        (
            "zeit",
            "kosten",
            "preis",
            "fläche",
            "volumen",
            "länge",
            "breite",
            "höhe",
            "masse",
            "geschwindigkeit",
        )
    ):
        return True
    return bool(
        re.fullmatch(r"(?:[^\W\d_]|[A-Z]{2,4})(?:[0-9]{1,3}|_[^_]{1,8})?", name)
    )


def mathematical(line):
    lhs, node, names = parse(line)
    if not isinstance(node, (ast.BinOp, ast.Call)) or not all(
        map(symbol, [lhs, *names])
    ):
        raise ValueError
    # A unit description such as U = W / m²K is not an equation to solve.
    if ast.unparse(node) in {"m / s", "N / m ** 2", "W / m ** 2", "J / s", "N / m"}:
        raise ValueError
    return lhs, node, names


def candidates(text):
    found = set()
    for line in text.splitlines():
        if "=" not in line or len(line) > 300:
            continue
        line = line.rsplit(":", 1)[-1].strip()
        try:
            lhs, node, names = mathematical(line)
        except ValueError:
            continue
        formula = lhs + " = " + ast.unparse(node)
        if len(formula) <= 180 and formula not in found:
            yield formula
            found.add(formula)
        if len(found) >= 20:
            break


def install(db):
    db.executescript("""
    create table if not exists equations(doc text,number integer,formula text,origin text,primary key(doc,number,formula));
    create trigger if not exists clear_equations after delete on documents begin delete from equations where doc=old.id; end;
    create table if not exists formula_migrations(version integer primary key);
    create table if not exists captures(id integer primary key, formula text, image blob);
    """)

    # Only the derived PDF/AI index is disposable. Keep confirmed screenshots.
    if not db.execute("select 1 from formula_migrations where version=1").fetchone():
        with db:
            if db.execute(
                "insert or ignore into formula_migrations values(1)"
            ).rowcount:
                invalid = []
                for rowid, expr in db.execute("select rowid,formula from equations"):
                    try:
                        mathematical(expr)
                    except ValueError:
                        invalid.append((rowid,))
                db.executemany("delete from equations where rowid=?", invalid)


def index_page(db, key, n, body, notes=""):
    db.execute("delete from equations where doc=? and number=?", (key, n))
    for source, text in (("PDF", body), ("KI-Vorschlag", notes or "")):
        if source == "KI-Vorschlag":
            text = "\n".join(
                line
                for line in text.splitlines()
                if line.strip().casefold().startswith("formel:")
            )
        for formula in candidates(text):
            db.execute(
                "insert or ignore into equations values(?,?,?,?)",
                (key, n, formula, source),
            )


def scan(root, key, number, notify, cancelled, emit):
    from library import connect

    with closing(connect(root)) as db:
        where = " where (?1 is null or doc=?1) and (?2 is null or number=?2)"
        args = (key, number)
        total = db.execute("select count(*) from pages" + where, args).fetchone()[0]
        notify("Formeln aus Unterlagen und Entwürfen erfassen …")
        with db:
            for i, row in enumerate(
                db.execute("select doc,number,body,notes from pages" + where, args), 1
            ):
                if cancelled():
                    return "Formelsuche gestoppt"
                index_page(db, *row)
                if i % 100 == 0:
                    db.commit()
                    emit(i * 100 // total, None)
        count = db.execute("select count(*) from equations" + where, args).fetchone()[0]
        emit(100, 0)
        return (
            f"Fachrechner · {count} Formelfundstellen auf {total} untersuchten Seiten"
        )
