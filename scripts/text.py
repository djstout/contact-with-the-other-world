"""The reconciled text, page by page, with the corrections in scripts/proofreading.py applied.

    import text; pages = text.load()      # {PDF page: text, one printed line to a line}
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from marks import MARKS  # noqa: E402
from proofreading import PROOFREADING  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RECONCILED = ROOT / "proofreading" / "reconciled.md"


THOUSANDS = re.compile(r"(?<![\d.])(?<!\. )(?<!\d, )(\d{1,2}|\d{3}(?=, 000))((?:, \d{3})+)(?![\d-])")
DECIMAL = re.compile(r"(?<![\d.])(\d{1,3})\. (\d{2})(?![\d,-])")


def numbers(t):
    """The readings set a space after the comma of a number in thousands (1, 132) and after the point of a decimal or
    a time (108. 42, 10. 30): the book sets none. A figure of one digit after a point is a note mark, left alone (the
    few such decimals are in proofreading.py), as are lists of pages (pp. 122, 282)."""
    t = THOUSANDS.sub(lambda m: m.group(1) + m.group(2).replace(", ", ","), t)
    t = DECIMAL.sub(r"\1.\2", t)
    t = re.sub(r"\b(\d{1,3})\. (\d\d)\b(?=[,;])", r"\1.\2", t)        # a time or a decimal: 10. 30, 108. 42
    return re.sub(r"(?<=\d) ?: ?(?=\d)", ":", t)          # a time or a verse, closed up as the book sets it: 3:40, 1:15


CONTRACTION = re.compile(r"(?<=[A-Za-z.])’ (?=(?:s|t|ll|re|ve|d|m|clock)\b)")
ELISION = re.compile(r"\b([dlLDjJnNsScCmMtTO]|[Qq]u|aujourd|[Jj]usqu|[Ll]orsqu|[Pp]uisqu)’ (?=[A-Za-zÀ-ÿ])")
# the readings also take the apostrophe of a French elision for an opening quotation mark, often with a space before
ELISION_OPEN = re.compile(r"\b([dlLDjJnNcC]|[Qq]u) ?‘ ?(?=[A-Za-zÀ-ÿœŒæÆ])")

# a possessive after an initial: the readings set A. ‘s, the book A.’s
INITIAL_S = re.compile(r"\b([A-Z][a-z]?\.) ?[‘’] ?s\b")


def apostrophes(t):
    """The readings set a space after an apostrophe: o’ clock, G.’ s, d’ Arc. The book sets none, after an English
    contraction or a French elision. A closing quotation mark keeps its space."""
    t = CLOCK.sub("o’clock", OER.sub("o’er", t))                    # o ‘clock, ơ ‘clock, ơ’ clock; ơ ‘er
    t = INITIAL_S.sub(r"\1’s", t)                                  # A. ‘s vision: A.’s
    return ELISION_OPEN.sub(r"\1’", ELISION.sub(r"\1’", CONTRACTION.sub("’", t)))


OER = re.compile(r"ơ ?‘er\b")
CLOCK = re.compile(r"[oơ] ?[‘’] ?clock")


ROMAN = re.compile(r"\b[I1](?=[xvi]*[xv])([xvi]+)\b")


def roman(t):
    """The book's case numbers are small roman numerals (case lxxvii); the readings take the l for I or 1."""
    return ROMAN.sub(r"l\1", t)


# Cyrillic letters the readings put for their Latin look-alikes (S. Р., p. м.): the book prints no Cyrillic
CYRILLIC = str.maketrans("АВЕКМНОРСТХаеорсхум", "ABEKMHOPCTXaeopcxym")


# Scan-checked restorations in the passages where the engines disagree on Greek.
GREEK = {
    191: [
        (r"Panopticon[^\n]*", "Panopticon σφαιρᾶς ἀτιτάλλει συνδέγμα μυστικον. τί οὐκ ἐδίδως;"),
        (r"with the word \S+, which is the Greek", "with the word σφαιρᾶς, which is the Greek"),
        (r"pro telo and \S+ at the", "pro telo and σφαιρᾶς at the"),
    ],
    195: [
        (r"\[star\], [^\n]*?\[wonder or sign\]", "[star], τέρας [wonder or sign]"),
        (r"WINGED DESIRE[^\n]*", "WINGED DESIRE ὑπόπτερος ἔρως"),
        (r"the winged desire,.*?\[passion\]", "the winged desire, ἔρως ποθεινός [passion]"),
    ],
    196: [(r"rall queried if .*? was an attempt", "rall queried if ὑπόπτερος was an attempt")],
    197: [
        (r"(diapason,) .*?\[rhythm through it all\]", r"\1 δια\nπασων ρυθμος [rhythm through it all]"),
        (r"^harmony .*?\[as Plato says\]", "harmony ως εφη οπλατων [as Plato says]"),
        (r"(The words were) \S+$", r"\1 καὶ"),
    ],
    198: [(r"^[^\n]+?, or, [Ss]pelled in English", "αὐτὸς οὐρανὸς ἀκύμων, or, spelled in English")],
    199: [(r"paraphrase as this of .*? \(kai autos akumon\)", "paraphrase as this of αὐτος οὐρανὸς ἀκύμων (kai autos akumon)")],
}


def load():
    pages = {int(n): x for n, x in re.findall(r"<!-- Page (\d+) -->\n\n(.*?)\n\n---\n",
                                               RECONCILED.read_text(encoding="utf-8"), re.S)}
    pages = {p: roman(apostrophes(numbers(x.translate(CYRILLIC)))) for p, x in pages.items()}
    for leaf, replacements in GREEK.items():
        if leaf in pages:
            for old, new in replacements:
                pages[leaf] = re.sub(old, new, pages[leaf], flags=re.MULTILINE | re.DOTALL)
    if 36 in pages:
        pages[36] = pages[36].replace("Phystological", "Physiological")
    for p, old, new in MARKS:
        lines = pages.get(p, "").split("\n")
        if lines.count(old) != 1:
            sys.exit(f"marks.py: page {p}: {old!r} is {lines.count(old)} lines")
        lines[lines.index(old)] = new
        pages[p] = "\n".join(lines)
    for p, old, new in PROOFREADING:
        n = pages.get(p, "").count(old)
        if n != 1:
            sys.exit(f"proofreading.py: page {p}: {old!r} found {n} times")
        pages[p] = pages[p].replace(old, new)
    if 29 in pages:
        pages[29] = pages[29].replace("deviations * and", "deviations and")
    if 101 in pages:
        pages[101] = re.sub(r'“< [“”]?[IT] then fell asleep', '“‘I then fell asleep', pages[101])
    if 208 in pages:
        pages[208] = pages[208].replace("resumed. |", "resumed.]")
    for p in pages:
        pages[p] = re.sub(r"([“‘])\* +", r"\1", pages[p])
        pages[p] = pages[p].replace("‘‘", "“")       # the book's opening double quote, which every reading split
    return pages
