"""Shared notation for single-line equations, OCR corrections and PDF matching."""

import re
import unicodedata

GREEK = dict(zip(
    "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi "
    "omicron pi rho sigma tau upsilon phi chi psi omega".split(),
    "αβγδεζηθικλμνξοπρστυφχψω", strict=True,
))
COMMANDS = {
    **GREEK,
    **{name.title(): letter.upper() for name, letter in GREEK.items()},
    "cdot": "*", "times": "*", "div": "/", "sqrt": "sqrt",
}
SUB = dict(zip("0123456789aehijklmnoprstuvxβγρφχ", "₀₁₂₃₄₅₆₇₈₉ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓᵦᵧᵨᵩᵪ", strict=True))
INDEX = re.compile("[" + "".join(SUB.values()) + "]+")
OPERATORS = str.maketrans({
    **dict.fromkeys("×·⋅∙•∗✕✖⨯⋆＊", "*"),
    **dict.fromkeys("÷∕⁄／", "/"),
    "−": "-", "–": "-", "＋": "+", "＝": "=", "√": "sqrt",
    "²": "**2", "³": "**3", "^": "**", "µ": "μ",
})


def normalize(text):
    # NFKC on a whole formula would flatten powers and indices into numbers.
    text = re.sub(
        r"[𝐀-𝟿ℎℓ]",
        lambda m: unicodedata.normalize("NFKC", m[0]),
        unicodedata.normalize("NFC", text),
    )
    text = re.sub(r"\\([a-zA-Z]+)", lambda m: COMMANDS.get(m[1], m[0]), text)
    text = re.sub(r"_\s*\{([^\W_]+)\}", r"_\1", text)
    text = re.sub(r"\^\{([23])\}", r"^\1", text)
    text = re.sub(r"sqrt\{([^{}]+)\}", r"sqrt(\1)", text)
    text = INDEX.sub(lambda m: "_" + unicodedata.normalize("NFKC", m[0]), text)
    text = text.translate(OPERATORS)
    text = re.sub(r"(?<=\w)\s*_\s*(?=\w)", "_", text)
    text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    text = re.sub(r"(?<=[\w)])\s+[xX]\s+(?=[\w(])", " * ", text)
    # Compact products of single dimensions, e.g. lxbxh. Leave x1 and x alone.
    text = re.sub(
        r"\b[abdlhABDLH](?:[xX][abdlhABDLH])+\b",
        lambda m: re.sub("[xX]", "*", m[0]),
        text,
    )
    # Keep scientific notation and multi-letter identifiers intact.
    text = re.sub(r"(\b\d+(?:\.\d+)?)\s*(?=[a-df-zA-DF-Zα-ωΑ-Ω]\b|\()", r"\1*", text)
    text = re.sub(r"(?<=[\d)])\s*(?=π)", "*", text)
    text = re.sub(r"π\s*(?=[^\W\d_]|\()", "π*", text)
    return text.replace("π", "pi")


def pretty(expr):
    def index(match):
        return "".join(SUB[c] for c in match[1]) if all(c in SUB for c in match[1]) else match[0]

    expr = re.sub(r"_([^\W_]+)\b", index, expr)
    expr = re.sub(r"\s*\*\*\s*([23])\b", lambda m: "²" if m[1] == "2" else "³", expr)
    return re.sub(r"\bpi\b", "π", expr).replace("*", "·").replace("sqrt(", "√(")
