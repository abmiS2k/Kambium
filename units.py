"""Multiplicative units. Ratios stay exact until the final display step."""

import ast
import re
from fractions import Fraction

GROUPS = (
    {"mm": 1, "cm": 10, "dm": 100, "m": 1000, "Zoll": Fraction(127, 5)},
    {"mm²": 1, "cm²": 100, "dm²": 10000, "m²": 1000000},
    {"mm³": 1, "cm³": 1000, "dm³": 1000000, "l": 1000000, "m³": 1000000000},
    {"mg": 1, "g": 1000, "kg": 1000000, "t": 1000000000},
    {"kg/m³": 1, "g/cm³": 1000, "kg/l": 1000, "t/m³": 1000},
    {"mm/s": 60, "mm/min": 1, "m/min": 1000, "m/s": 60000, "km/h": Fraction(50000, 3)},
    {"1/min": 1, "1/s": 60},
    {"%": 1, "‰": Fraction(1, 10), "Anteil": 100},
    {"s": 1, "min": 60, "h": 3600},
    {"N": 1, "kN": 1000},
    {"Pa": 1, "kPa": 1000, "MPa": 1000000, "N/mm²": 1000000, "bar": 100000},
    {"W": 1, "kW": 1000},
    {"Stück": 1},
)
UNITS = {name: group for group in GROUPS for name in group}


def convert(value, source, target):
    if source not in UNITS or target not in UNITS[source]:
        raise ValueError("Einheiten passen nicht zusammen")
    group = UNITS[source]
    return value * Fraction(group[source], group[target])


def read_number(text):
    text = text.strip().replace("’", "").replace("'", "").replace(",", ".")
    if (
        not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,2})?", text)
        or len(text) > 60
    ):
        raise ValueError
    return Fraction(text)


def display(value, places=None):
    """Half up, including negative ties. None uses up to ten fractional digits."""
    digits = 10 if places is None else places
    whole, rest = divmod(abs(value.numerator) * 10**digits, value.denominator)
    whole += int(rest * 2 >= value.denominator)
    integer, fraction = divmod(whole, 10**digits)
    text = ("-" if value < 0 and whole else "") + str(integer)
    if digits:
        text += f",{fraction:0{digits}d}"
        if places is None:
            text = text.rstrip("0").rstrip(",")
    return text, bool(rest)


def exact_text(value):
    text, rounded = display(value)
    return f"({value.numerator}/{value.denominator})" if rounded else text


# SI basis for imported expressions. Exponents represent length, mass, time
# and count. A percentage is a fraction, not an extra physical dimension.
DIMENSIONS = {
    "m": (1, 0, 0, 0),
    "m²": (2, 0, 0, 0),
    "m³": (3, 0, 0, 0),
    "kg": (0, 1, 0, 0),
    "kg/m³": (-3, 1, 0, 0),
    "m/s": (1, 0, -1, 0),
    "1/s": (0, 0, -1, 0),
    "Anteil": (0, 0, 0, 0),
    "s": (0, 0, 1, 0),
    "N": (1, 1, -2, 0),
    "Pa": (-1, 1, -2, 0),
    "W": (2, 1, -3, 0),
    "Stück": (0, 0, 0, 1),
}
BASE = {unit: base for base in DIMENSIONS for unit in UNITS[base]}


class UnitError(ValueError):
    pass


def calculation_units(lhs, node, selected):
    """Return compatible calculation units for a validated source expression."""
    if any(code not in BASE for code in selected.values()):
        raise UnitError("Wähle für alle Eingaben und das Ergebnis eine Einheit.")
    native = {name: BASE[code] for name, code in selected.items()}

    def dimension(n):
        if isinstance(n, ast.Constant) or isinstance(n, ast.Name) and n.id == "pi":
            return DIMENSIONS["Anteil"]
        if isinstance(n, ast.Name):
            return DIMENSIONS[native[n.id]]
        if isinstance(n, ast.UnaryOp):
            return dimension(n.operand)
        if isinstance(n, ast.Call):
            return tuple(Fraction(d, 2) for d in dimension(n.args[0]))
        left = dimension(n.left)
        if isinstance(n.op, ast.Pow):
            return tuple(d * int(n.right.value) for d in left)
        right = dimension(n.right)
        if isinstance(n.op, (ast.Add, ast.Sub)):
            if left != right:
                raise UnitError(
                    "Für Plus und Minus müssen die Einheiten zur gleichen Grösse gehören."
                )
            return left
        sign = -1 if isinstance(n.op, ast.Div) else 1
        return tuple(a + sign * b for a, b in zip(left, right, strict=True))

    if dimension(node) != DIMENSIONS[native[lhs]]:
        raise UnitError(
            "Die Ergebniseinheit passt nicht zur Formel. Prüfe die Einheiten."
        )
    # With plain sums show the calculation directly in the requested unit.
    if all(
        isinstance(n, (ast.Add, ast.Sub))
        for n in ast.walk(node)
        if isinstance(n, ast.operator)
    ) and not any(
        isinstance(n, (ast.Call, ast.Constant))
        or isinstance(n, ast.Name)
        and n.id == "pi"
        for n in ast.walk(node)
    ):
        return dict.fromkeys(selected, selected[lhs])
    return native
