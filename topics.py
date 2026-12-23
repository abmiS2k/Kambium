"""Page-level topic metadata, kept out of the full-text search index."""

import re
from unicodedata import normalize

# Stable labels prevent near-identical subfolders. Stems also cover older summaries.
THEMES = {
    "Holzkunde": "holzart holzfeuchte holztrocknung holzaufbau schwindmass woodgrain timber",
    "Holzwerkstoffe": "spanplatte holzwerkstoff sperrholz faserplatte furnier mdf plywood veneer",
    "Klebstoffe": "klebstoff verleim leimart adhesive",
    "Oberflächen": "lackier oberflächenbehand oberflächentechnik beizen lackaufbau",
    "Beschläge": "beschläg beschlag scharnier auszugsführung",
    "Montage": "montage befestigungstechnik baustellenorganisation dübeltechnik",
    "Konstruktion": "holzverbindung zapfenverbindung möbelbau konstruktion",
    "Bauphysik": "bauphysik schallschutz wärmeschutz wärmedurchgang dampfdiffusion",
    "Brandschutz": "brandschutz feuerwiderstand brandverhalten",
    "Maschinen und CNC": "cnc kreissäge fräsmaschine maschinenkunde",
    "Arbeitssicherheit": "arbeitssicherheit gesundheitsschutz unfallverhütung schutzausrüstung suva",
    "Qualitätssicherung": "qualitätssicherung qualitätsüberwachung qualitätskontrolle qualitätsmanagement prüfplan",
    "Produktionsplanung": "fertigungsplanung produktionsplanung arbeitsvorbereitung avor",
    "Projektmanagement": "projektmanagement projektplanung meilenstein projektleitung",
    "Kalkulation": "kalkulation selbstkosten zuschlagssatz stundensatz deckungsbeitrag",
    "Rechnungswesen": "buchhaltung buchführung bilanz erfolgsrechnung rechnungswesen",
    "Vertragsrecht": "werkvertrag vertragsrecht mängelrüge gewährleistung obligationenrecht",
    "Arbeitsrecht": "arbeitsgesetz arbeitsvertrag arbeitsrecht arbeitszeit",
    "Personalführung": "personalführung mitarbeitergespräch führungsstil teamführung",
    "Kommunikation": "kommunikation konfliktmanagement gesprächsführung",
    "Lerntechnik": "lerntyp lerntechnik lernstrategie lernmethode",
    "Kompetenzentwicklung": "kompetenzentwicklung selbstkompetenz standortbestimmung",
}
INSTRUCTION = (
    " Nenne bis zu fünf zentrale Fachbegriffe wörtlich aus dem Quelltext auf einer Zeile «Fachbegriffe: Begriff, Begriff». Keine Namen, Autoren oder Personen."
    " Übernimm nur ausdrücklich sichtbare Gleichungen als eigene Zeilen vor dem Thema mit dem Präfix «Formel: » und einem Gleichheitszeichen. Nutze * für Multiplikation und / für Division. Keine Formeln erfinden. "
    " Verwende Klartext ohne Markdown. Gib nie nur ein Thema aus. Ergänze nach der Inhaltsangabe genau eine letzte Zeile «Thema: …» mit dem "
    "treffendsten dieser Begriffe oder «Thema: -» bei unklarem Schwerpunkt. "
    + ", ".join(THEMES)
)
STEMS = {s: t for t, stems in THEMES.items() for s in stems.split()}
WORDS = re.compile(
    r"(?<![^\W\d_])(" + "|".join(sorted(STEMS, key=len, reverse=True)) + ")"
)
LABELS = {t.casefold(): t for t in THEMES}


def infer(text):
    return {STEMS[word] for word in WORDS.findall(normalize("NFC", text).casefold())}


def split_topic(text):
    body, _, last = text.rpartition("\n")
    match = re.fullmatch(r"\s*Thema:\s*(.*?)\s*", last, re.I)
    if not match:
        return text, None
    return body.strip(), LABELS.get(normalize("NFC", match[1]).casefold())


def install_topics(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS page_topics(doc TEXT,number INTEGER,topic TEXT NOT NULL,
      PRIMARY KEY(doc,number)) WITHOUT ROWID;
    CREATE TRIGGER IF NOT EXISTS clear_topics AFTER DELETE ON documents
    BEGIN DELETE FROM page_topics WHERE doc=old.id; END;
    """)


def plain_notes(text):
    """Remove presentation markup without stripping arithmetic operators."""
    text = re.sub(r"(?m)^\s*#{1,6}[ \t]+", "", text)
    text = re.sub(r"(?m)^[ \t]*\*[ \t]+", "• ", text)
    text = re.sub(r"(?<!\w)(\*\*|__|`)([^\n]+?)\1(?!\w)", r"\2", text)
    return re.sub(r"(?<!\w)\*([^*\s][^*\n]*?)\*(?!\w)", r"\1", text).strip()
