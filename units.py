"""Multiplicative units. Ratios stay exact until the final display step."""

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
    if source == target:
        return value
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
