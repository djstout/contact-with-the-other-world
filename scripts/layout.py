"""Lay out the settled text: headings, paragraphs, small type, verse and each page's notes.

Every line of proofreading/reconciled.md (with the corrections of scripts/proofreading.py, via scripts/text.py) has the
box and type size of the printed line it came from (proofreading/geometry.tsv, written by scripts/reconcile.py).

The book sets its body at a line pitch of about 62 pixels, its quotations, verse and notes in a smaller type at about
50–55. The readings' type size is noisy (a body line can read anywhere from 43 to 52), so the pitch decides, with the
size only to break ties. So, page by page:

  headings    from STRUCTURE (below): every heading, subtitle, epigraph and signature, each checked on the scan
  notes       the run of small type at the foot of the page, from the first of its lines that begins with a figure
  small       small type within the text: a quotation, or verse (a run whose lines are set in and mostly stop short)
  paragraphs  begin where a line is set in from the left edge (fitted per page: the scan is skewed), or after a line
              that ends a sentence well short of the right edge
  marks       the printer's gathering marks at the foot of a page (B, C2…) are dropped

Some passages the readings could not follow (the list of phenomena on pp. 20–21, the tables on p. 179) are
set by hand from the scan in proofreading/hand.md and stand in for those lines.

Lines are joined into paragraphs; a word broken at a line end is joined, keeping the hyphen only if the book never
prints the word unbroken. A paragraph that runs on from the page before starts with "+ ".

Output: proofreading/text.md (one block to a line, `<!-- Page N -->` between pages):

  # Foreword by the Author                    a piece of the front matter
  ## Chapter I: The Rational and …            a chapter (## Appendix I: … an appendix)
  {subtitle} Creature-Feeling                 the line set under a chapter's title
  {epigraph} text                             an epigraph, one line to a block
  ### 1. The Element of Awefulness            a section heading within a chapter
  text…                                       a paragraph ("+ text…" continues the paragraph before)
  > text…                                     a quotation in small type ("> + " continues one)
  | line                                      a line of verse (consecutive lines are one stanza)
  {verse 7} text                              a numbered verse of the Gita, set with a hanging figure
  {break}                                     a section break (* * *)
  {signature} J. W. H.                        a signature or date line, set to the right
  [n] text…                                   a note at the foot of the page, n its mark as read
  [+] text…                                   the end of a note carried on from the page before
"""
import csv
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import text  # noqa: E402
from contents import CONTENTS, scan_leaf

ROOT = Path(__file__).resolve().parent.parent
GEOMETRY = ROOT / "proofreading" / "geometry.tsv"
HAND = ROOT / "proofreading" / "hand.md"
OUT = ROOT / "proofreading" / "text.md"



def measure(p):
    """Type and leading thresholds, in pixels on the primary scan."""
    return {"small": 83, "tie": 86, "tie_size": 58, "note_gap": 113, "continued_gap": 145}


VERSE_INDENT = 150
SHORT = 225
INDENT = 50
FIRST, LAST = 13, 520
SKIP = set()

STRUCTURE = []
for level, title, page in CONTENTS:
    leaf = scan_leaf(page)
    if leaf in {19, 358}:
        continue
    if level == 1:
        STRUCTURE.append((leaf, 0, 2, [f"# {title}"]))
    else:
        STRUCTURE.append((leaf, 0, 4 if leaf == 19 else 2, ["## " + title.replace(". ", ": ", 1)]))

# The printed drop capitals sometimes split off from the first line or cause
# the OCR to omit it. Restore the verified prefix at a reliably read phrase.
OPENINGS = {
    28: ("our present knowledge", "If it had not been for "),
    39: ("English society", "It is a curious fact that most investigators connected with the "),
    48: ("phenomena finally excited", "Psychic "),
    59: ("in a life after death", "Most unsophisticated people have no difficulty in believing "),
    70: ("present chapter is", "The "),
    83: ("are three distinct meanings", "There "),
    88: ("is a process now very widely", "Telepathy "),
    98: ("have discussed the meaning", "We "),
    128: ("popular terms for the method", "The "),
    149: ("ing to represent the supernatural", "It has frequently been the accusation that experiences purport"),
    164: ("only spontaneous incidents", "The "),
    189: ("science when it wants", "Experiment is always the most important resource of "),
    227: ("present chapter will", "The "),
    263: ("died on August", "Professor James "),
    281: ("after I had published", "Soon "),
    314: ("was well enough known", "Dr. Funk "),
    342: ("Commissioner and afterward", "Mr. Carroll D. Wright was United States Labor "),
    358: ("has been clear in my treatment", "It "),
    367: ("alleged physical phenomena", "The "),
    384: ("general public has been led", "The "),
    398: ("discussion in the previous chapter", "The "),
    409: ("doctrine of reincarnation", "The "),
    417: ("Christian church should", "The "),
    433: ("people would like to know", "Many "),
    443: ("explanation of certain experiences", "The "),
    452: ("people of the last generation", "Many "),
    460: ("few would deny the eclipse", "Very "),
    475: ("age is so practical", "This "),
    486: ("chose", "Walter Bagehot "),
    509: ("facts reported in this volume", "The "),
}


HAND_LINES = {13: [(0, None)], 19: [(0, None)], 36: [(21, None)], 37: [(0, 7)], 203: [(0, None)], 358: [(0, None)], 520: [(0, None)]}
NOTES_AT = {
    46: r'1\s*[“”]?\s*Proceedings',
    107: r'1\s*[“”]?\s*Proceedings',
    122: r'1\s*[“”]?\s*Proceedings',
    174: r'1\s*[“”]?\s*Proceedings',
    175: r'1\s*[“”]?\s*Proceedings',
    287: r'1\s*Reference to his',
    301: r'1\s*Circumstances which',
}
NOTE_RUN_ON = []
STANZA_BEFORE = []
VERSE_SET_IN = []
VERSE_AT = {}
BESIDE_FIGURE = {}
CARRY_ON = []
NEW_PARAGRAPH = [
    (102, "“In reply to inquiries"), (105, "“Dear Sir"), (169, "“Dear Doctor"), (169, "“I am on the track"),
    (170, "“My Dear Sir"), (170, "“I am sorry to inform"), (171, "I have not been entirely"), (172, "“I wish to give"),
    (172, "“Dear Sir"), (172, "“My mother used to say"), (181, "“I was in very weak"), (181, "“I was so distressed"),
    (183, "“When I was living"), (355, "(Was there anything else"),
]
# date lines, closes and signatures, set to the right as the book sets them: (PDF page, how the line begins)
SIGNATURES = [
    (101, "“‘BRANTWOOD"), (102, "“‘JOAN R"), (102, "“‘January 26"), (103, "“‘November, 1884"), (103, "“‘JEANIE"),
    (104, "“S. G. G"), (104, "“January 15"), (105, "“JAMES H"), (105, "“FREDERIKA"), (105, "“BROOKLYN"),
    (105, "“May 6"), (106, "“(Mrs.) F"), (110, "“TICKHILL"), (111, "“September, 1893"), (169, "February 4, 1907"),
    (169, "“Yours truly"), (169, "“Dr. H. L."), (170, "“March 15"), (170, "“Yours truly"), (170, "“DR. H. L."),
    (170, "“Your cousin"), (170, "“ELSIE"), (171, "“BUFFALO"), (171, "“Cordially"), (171, "“FRANK W"),
    (172, "“March 3"), (172, "“Yours faithfully"), (172, "“HARRISON"), (172, "“MILWAUKEE"), (176, "“November 9"),
    (179, "“R"), (180, "“ULYSSES"), (180, "“April, 1892"), (183, "“LAHAINA"), (183, "“Sincerely"), (183, "“A. B. W"),
    (187, "“MARY SEYMOUR"),
]
PROSE_LINES = []
GATHERING_MARK = re.compile(r"[A-ZА-Я]{1,2}\s?2?")
MARK = r"(?:[*°®•†‡§¶‘]|\d{1,2})"     # ‘: a superior 1 the readings took for a quotation mark
# note lines whose superior figure the readings took for a quotation mark or dropped: (page, as read) -> as printed
NOTE_MARKS = {}
NOTE_START = re.compile(rf"^{MARK}(?:\s+(?=\S)|(?=[A-ZÀ-Ý“‘(”’]))")


def geometry():
    g = {}
    with GEOMETRY.open(encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            g[int(r["pdf"]), int(r["line"])] = (int(r["x0"]), int(r["y0"]), int(r["x1"]), int(r["y1"]), float(r["size"]))
    return g


def hand_pages():
    """{(PDF page, first line): [blocks]} from proofreading/hand.md, each passage under "<!-- Page P:A -->" (lines
    beginning with % are comments; a line's "⏎" is a line break within a note)."""
    if not HAND.exists():
        return {}
    out, cur = {}, None
    for line in HAND.read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"<!-- Page (\d+):(\d+) -->", line.strip())
        if m:
            cur = out.setdefault((int(m.group(1)), int(m.group(2))), [])
        elif line.strip() and cur is not None and not line.startswith("%"):
            cur.append(line.replace("⏎", NOTE_LINE))
    return out


def left_edge(rows):
    """The left edge of the text as a line x = a + b*y, fitted to the lines that are not set in."""
    pts = [(y, x) for x, y in rows]
    for _ in range(3):
        if len(pts) < 3:
            break
        ys, xs = zip(*pts)
        my, mx = statistics.mean(ys), statistics.mean(xs)
        vy = sum((y - my) ** 2 for y in ys) or 1
        b = sum((y - my) * (x - mx) for y, x in pts) / vy
        a = mx - b * my
        res = [x - (a + b * y) for y, x in pts]
        keep = [(y, x) for (y, x), r in zip(pts, res) if r < 20]
        if len(keep) == len(pts):
            break
        pts = keep
    ys, xs = zip(*pts) if pts else ((0,), (0,))
    my, mx = statistics.mean(ys), statistics.mean(xs)
    vy = sum((y - my) ** 2 for y in ys) or 1
    b = sum((y - my) * (x - mx) for y, x in pts) / vy
    return lambda y: mx + b * (y - my)


def gaps(rows):
    """For each row, the pitch to the row before and after (None where a row has no box or the boxes are merged).
    A run of merged boxes takes the pitch above and below the run."""
    ys = [x[1] if x else None for _, _, x in rows]
    before = [ys[j] - ys[j - 1] if j and ys[j] is not None and ys[j - 1] is not None and ys[j] > ys[j - 1] else None
              for j in range(len(ys))]
    return before, before[1:] + [None]


def small_flags(rows, m, skip=()):
    """For each row, whether it is set in the smaller type. A line in the smaller type stands closer to its neighbour
    (about 53 pixels against 62); but a short line's box often starts lower than the type (no capital or ascender),
    so one close pitch proves nothing: it takes a run of three such lines, or two that also read small."""
    before, after = gaps(rows)
    cand = [j not in skip and (any(d is not None and d <= m['small'] for d in (b, a))
                               or (b is None and a is None and x is not None and x[4] < m['tie_size']))   # merged boxes
            for j, ((_, _, x), b, a) in enumerate(zip(rows, before, after))]
    flags = [False] * len(rows)
    j = 0
    while j < len(rows):
        if not cand[j]:
            j += 1
            continue
        k = j + 1
        while k < len(rows) and cand[k] and (before[k] is None or before[k] < m['note_gap']):   # a space ends a run
            k += 1
        sizes = [rows[i][2][4] for i in range(j, k) if rows[i][2]]
        inner = [before[i] for i in range(j + 1, k) if before[i] is not None]
        close = not inner or sum(inner) / len(inner) <= m['small']     # pitches that only alternate are noise
        quoted = rows[j][1][:1] in "‘“" and j > 0 and rows[j - 1][1].rstrip().endswith(":")    # an introduced quotation
        if close and (k - j >= 3 or (k - j == 2 and (quoted or all(s < m['tie_size'] for s in sizes)))):
            for i in range(j, k):
                flags[i] = True
        j = k
    return flags


def classify(p, lines, g, taken):
    """{line: (kind, text, geometry, indent, ends)} for a page's lines not in `taken` (headings and hand-set lines,
    laid out elsewhere); kinds: body, small, verse, note. The gathering mark at the page's foot is left out."""
    rows = [(i, l, g.get((p, i))) for i, l in enumerate(lines) if i not in taken and l.strip()]
    while rows and (GATHERING_MARK.fullmatch(rows[-1][1].strip()) or len(rows[-1][1].strip()) <= 4):
        rows.pop()
    m = measure(p)
    boxed = [r[2] for r in rows if r[2]]
    widest = max((x[2] - x[0] for x in boxed), default=0)
    edge = left_edge([(x[0], x[1]) for x in boxed if x[2] - x[0] >= 0.85 * widest] or [(x[0], x[1]) for x in boxed])
    # verse (and lines set like it: a centred attribution): set in well beyond a paragraph's indent
    beside = {j for j, (i, _, x) in enumerate(rows) if p in BESIDE_FIGURE and BESIDE_FIGURE[p][0] <= i <= BESIDE_FIGURE[p][1]}
    indented = {j for j, (_, _, x) in enumerate(rows)
                if x and x[0] - edge(x[1]) > VERSE_INDENT and x[2] - x[0] < 0.82 * widest}
    verse = {j for j in indented if j - 1 in indented or j + 1 in indented}
    if p in VERSE_AT:
        verse.update(j for j, (i, _, _) in enumerate(rows) if VERSE_AT[p][0] <= i <= VERSE_AT[p][1])
    verse -= beside
    verse -= {j for j, (i, l, x) in enumerate(rows) if any(p == q and l.strip().startswith(w) for q, w in PROSE_LINES)}
    flags = small_flags(rows, m, verse)
    body = [(x[0], x[1]) for j, ((i, l, x), s) in enumerate(zip(rows, flags)) if x and not s and j not in verse]
    edge = left_edge(body or [(r[2][0], r[2][1]) for r in rows if r[2]])
    widths = sorted(x[2] for j, ((i, l, x), s) in enumerate(zip(rows, flags)) if x and not s and j not in verse)
    right = widths[len(widths) * 3 // 4] if widths else max((r[2][2] for r in rows if r[2]), default=0)
    # the notes: the foot of the page below a space (wider than any pitch within the text), every line of it in the
    # smaller type and at least one beginning a note; lines above its first figure carry on a note from the page before
    before, _ = gaps(rows)
    smallish = [f or j in verse or (x is not None and x[4] < m['tie_size']) or NOTE_START.match(l) is not None
                for j, (f, (_, l, x)) in enumerate(zip(flags, rows))]
    notes_from = len(rows)
    for j in range(len(rows) - 1, -1, -1):
        if p not in NOTES_AT or not smallish[j]:
            break
        if NOTE_START.match(rows[j][1]) and (before[j] is None or before[j] >= m['note_gap']):
            notes_from = j
        elif before[j] is not None and before[j] >= m['continued_gap'] and (flags[j] or j in verse) and j and \
                rows[j - 1][0] == rows[j][0] - 1 and not rows[j - 1][1].rstrip().endswith(":") and \
                any(NOTE_START.match(rows[k][1]) for k in range(j + 1, len(rows))):     # (after a colon: a quotation)
            notes_from = j
    if p in NOTES_AT:
        notes_from = next((j for j, r in enumerate(rows) if re.search(NOTES_AT[p], r[1], re.IGNORECASE)), None)
        if notes_from is None:
            sys.exit(f"PDF {p}: the verified footnote opening was not found")
    for j in range(notes_from, len(rows)):
        flags[j] = True
    out, prev_line, prev_short = {}, "", False
    for j, (i, l, x) in enumerate(rows):
        kind = "note" if j >= notes_from else "verse" if j in verse else "small" if flags[j] else "body"
        ind = (x[0] - edge(x[1])) if x and j not in beside else 0
        short = bool(x) and right - x[2] > SHORT
        ends = short and re.search(r"[.?!:’”)\]]\W*$", l) is not None
        # a line set in after a full line that breaks off mid-sentence is not a new paragraph
        if kind != "note" and prev_line and not prev_short and re.search(r"[A-Za-zà-ž,;-]$", prev_line):
            ind = 0
        prev_line, prev_short = l, short
        out[i] = (kind, l, x, ind, ends)
    return out


def unbroken_words(pages):
    """The words the book prints whole, and the compounds it prints with a hyphen within a line."""
    whole = {w.lower() for x in pages.values() for w in re.findall(r"(?<![-\w’])[A-Za-zÀ-žāēīōū]+(?![-\w’])", x)}
    compounds = {c.lower() for x in pages.values() for c in re.findall(r"[A-Za-zÀ-žāēīōū]+-[A-Za-zÀ-žāēīōū]+", x)}
    return whole, compounds


_DICT = None
SUFFIXES = ("s", "es", "ed", "d", "ing", "ly", "al", "ally", "ness", "ity", "ities", "ism", "ist", "ists", "ion", "ions",
            "ive", "ively", "ies", "ied", "er", "ers", "ment", "ments", "ical", "ically", "ize", "izes", "ized", "ization",
            "able", "ability", "ibility", "ous", "ously")


LOOKUPS = ROOT / "proofreading" / "dictionary.tsv"   # every answer the word list gave, so a build needs no word list
_SEEN = None


def in_dictionary(w):
    """The system's word list, with the common endings. Each answer is kept in proofreading/dictionary.tsv, which
    is all a machine without the word list (the CI) has to go on."""
    global _DICT, _SEEN
    w = w.lower()
    if _SEEN is None:
        _SEEN = {}
        if LOOKUPS.exists():
            for line in LOOKUPS.read_text(encoding="utf-8").splitlines()[1:]:
                k, v = line.split("\t")
                _SEEN[k] = v == "yes"
    if w in _SEEN:
        return _SEEN[w]
    words = Path("/usr/share/dict/words")
    if not words.exists():
        sys.exit(f"{w!r} is not in {LOOKUPS.name}, and there is no word list here: run the scripts on macOS and "
                 "commit what they write")
    if _DICT is None:
        _DICT = {x.strip().lower() for x in open(words, encoding="utf-8")}
    found = False
    for v in {w, w.replace("our", "or"), w.replace("ll", "l")}:      # British spellings
        if v in _DICT or any(v.endswith(x) and (v[:-len(x)] in _DICT or v[:-len(x)] + "e" in _DICT
                                                or v[:-len(x)] + "y" in _DICT) for x in SUFFIXES):
            found = True
            break
    _SEEN[w] = found
    LOOKUPS.write_text("word\tin the word list\n" + "".join(f"{k}\t{'yes' if v else 'no'}\n" for k, v in sorted(_SEEN.items())),
                       encoding="utf-8")
    return found


NOTE_LINE = "\u2028"    # a line break within a note (notes are one line each): before each line of verse in a note
                        # ("| " then the line) and before the prose that follows it


# Words broken at a line end that the dictionary does not know (Latin, German, names), checked on the scan: JOIN
# are one word, KEEP are hyphenated. proofreading/hyphens.md lists every hyphen kept at a line end.
JOIN = {
    "pharma-copœia", "otherworldli-ness",
    # names
    "an-drade", "babbi-combe", "bel-size", "ber-saglieri", "bul-strode", "car-lotta", "cumber-landism", "dalma-cius",
    "derry-gonnelly", "don-nell", "es-pérance", "four-nat", "gal-vani", "garo-falo", "kaigo-doroff", "les-singhall",
    "lincoln-shire", "liv-onia", "mada-lene", "mar-cellinus", "marchan-don", "michel-angelo", "mont-fort", "méri-mée",
    "ol-chowski", "korn-gold", "slàtes-borough", "vet-tellini", "west-minster",
    # French, German, Italian, Latin
    "emana-tionen", "gegen-wart", "heau-tontimoroumenos", "lebensmag-netismus", "lö-sung", "raris-simo", "res-picit",
    "répub-lique", "saducis-mus", "spiritualis-tiche", "tisch-rücken", "uebers-innlichen", "alz-andosi",
    "aufge-fangen", "consi-déré", "dist-inta", "divina-toriæ", "gere-bat", "in-adaequaten", "intel-lectus",
    "mani-festar", "om-nino", "opé-rant", "pau-perem", "psi-chiatria", "scien-tifiche", "sugges-tione",
    "théra-peutiques", "uti-liser",
    # names and words broken at a line end, checked on the scan
    "bel-fast", "liver-pool", "choic-est", "com-batting", "exor-cize", "pre-ferring", "coöp-erators",
    # English the book prints whole elsewhere
    "pre-tence", "super-normal",
}
KEEP = {"in-law"}
KEPT = []
HYPHENS = ROOT / "proofreading" / "hyphens.md"


def join_lines(a, b, words):
    """Join a printed line to the next; a word broken at the line end loses its hyphen unless the book prints it
    with one within a line, or neither the book nor the dictionary has it whole."""
    if not a:
        return b
    if a.endswith("-") and not a.endswith("--"):
        whole, compounds = words
        m1 = re.search(r"([A-Za-zÀ-žāēīōū]+)-$", a)
        m2 = re.match(r"([A-Za-zÀ-žāēīōū]+)", b)
        if m1 and m2:
            w1, w2 = m1.group(1).lower(), m2.group(1).lower()
            if f"{w1}-{w2}" in JOIN or f"{w1}-{w2}" not in compounds and f"{w1}-{w2}" not in KEEP and \
                    (w1 + w2 in whole or in_dictionary(w1 + w2)):
                return a[:-1] + b
            KEPT.append(f"{m1.group(1)}-{m2.group(1)}")
        return a + b
    if a.endswith("——"):                                 # a name left blank: "Miss W—— / knew"
        return a + " " + b
    if a.endswith(("—", "‘", "“")) or b.startswith("—") and not b.startswith("——"):
        return a + b                                     # a dash at either end of a line: "it seems to me / —to"
    return a + " " + b


def split_notes(t):
    """Short notes are set two or three to a line ("2 Suso, … pp. 289 ff. 3 Ibid., p. 291."): split a note where the
    next figure in order follows the end of a sentence."""
    m = re.match(r"\[(\d+)\] ", t)
    if not m:
        return [t]
    n, out = int(m.group(1)), []
    while True:
        nxt = re.search(rf"(?<=[.)’”])\s+{n + 1} (?=[A-Z‘“(])", t)
        if not nxt:
            return out + [t]
        out.append(t[:nxt.start()])
        n += 1
        t = f"[{n}] " + t[nxt.end():]


def main():
    pages = text.load()
    g = geometry()
    words = unbroken_words(pages)
    hand = hand_pages()
    structure = {}
    for p, first, n, blocks in STRUCTURE:
        structure.setdefault(p, []).append((first, n, blocks))
    out = []
    cur = None      # the open block: [kind, text]
    ended = False   # the last body line ended a paragraph short of the right edge

    pending = []    # figures to set after the paragraph that runs on past them

    def flush():
        nonlocal cur
        if cur:
            k, t = cur
            if k == "note":
                out.extend(split_notes(t))
            else:
                out.append({"body": "", "small": "> ", "cont": "+ ", "smallcont": "> + "}[k] + t)
        cur = None

    for p in range(FIRST, LAST + 1):
        if p == 113:
            out.append("{figure 96} Experiments in Telepathy")
        if p == 233:
            out.append("{figure 208} Thompson–Gifford Case")
        if p in SKIP or p not in pages:
            continue
        out.append(f"\n<!-- Page {p} -->\n")
        lines = pages[p].splitlines()
        for (q, read), printed in NOTE_MARKS.items():
            if q == p:
                hit = [j for j, l in enumerate(lines) if l.lstrip().startswith(read)]
                if len(hit) != 1:
                    sys.exit(f"NOTE_MARKS: page {p}: {read!r} begins {len(hit)} lines")
                lines[hit[0]] = lines[hit[0]].replace(read, printed, 1)
        taken, at = set(), {}
        for first, n, blocks in structure.get(p, []):
            if p in OPENINGS:
                phrase, prefix = OPENINGS[p]
                for j, line in enumerate(lines[:9]):
                    match = re.search(re.escape(phrase), line, re.IGNORECASE)
                    if match:
                        n = j
                        lines[j] = prefix + line[match.start():]
                        break
                else:
                    sys.exit(f"OPENINGS: page {p}: {phrase!r} was not found")
            taken.update(range(first, first + n))
            at[first] = blocks
        for a, b in HAND_LINES.get(p, []):
            b = len(lines) if b is None else b
            taken.update(range(a, b))
            at.setdefault(a, []).append(f"{{hand {a}}}")
        rows = classify(p, lines, g, taken)
        first_on_page = True
        for i in range(max(len(lines), max(at, default=-1) + 1)):          # in printed order, so a heading falls where it stood
            figures = [b for b in at.get(i, []) if b.startswith("{figure")]
            pending.extend(figures)            # a figure waits for the end of the paragraph it interrupts
            blocks = [b for b in at.get(i, []) if b not in figures]
            if blocks:
                flush()
                out.extend(pending)
                pending.clear()
                ended = False
                for b in blocks:
                    m = re.fullmatch(r"\{hand (\d+)\}", b)
                    if m and not hand.get((p, int(m.group(1)))):
                        sys.exit(f"hand.md has no passage for page {p}, line {m.group(1)}")
                    out.extend(hand[p, int(m.group(1))] if m else [b])
                first_on_page = False
            if i not in rows:
                continue
            kind, l, x, ind, ends = rows[i]
            if re.fullmatch(r"[*\s]+", l):
                flush()
                out.append("{break}")
                continue
            if kind == "note":
                if NOTE_START.match(l) and (ind > 20 or not (cur and cur[0] == "note")):
                    flush()
                    m = NOTE_START.match(l)
                    rest = l[m.end():]
                    rest = {"”": "“", "’": "‘"}.get(rest[:1], rest[:1]) + rest[1:]   # an opening quote read as closing
                    cur = ["note", f"[{m.group(0).strip()}] {rest}"]
                elif cur and cur[0] == "note" and ind > VERSE_INDENT:
                    # verse in a note: each line after a line separator and a bar, as "| " in the text
                    cur[1] = cur[1].rstrip() + NOTE_LINE + "| " + l.strip()
                elif cur and cur[0] == "note" and cur[1].rsplit(NOTE_LINE, 1)[-1].startswith("| "):
                    cur[1] = cur[1].rstrip() + NOTE_LINE + l.strip()        # the prose again after the verse
                elif cur and cur[0] == "note" and ind > 20 and not any(p == q and l.startswith(w) for q, w in NOTE_RUN_ON):
                    cur[1] = cur[1].rstrip() + NOTE_LINE + l.strip()        # a new paragraph within the note
                elif cur and cur[0] == "note":
                    cur[1] = join_lines(cur[1], l, words)
                else:
                    flush()
                    cur = ["note", "[+] " + l]
                continue
            if any(p == q and l.startswith(w) for q, w in SIGNATURES):
                flush()
                out.append("{signature} " + l.strip())
                first_on_page, ended = False, False
                continue
            if kind == "verse":
                flush()
                if re.match(r"[a-z]", l) and out and out[-1].startswith("| "):      # a turnover
                    out[-1] += " " + l.strip()
                else:
                    if any(p == q and l.strip().startswith(w) for q, w in STANZA_BEFORE):
                        out.append("|")                                     # a stanza ends
                    em = "\u2003" if any(p == q and l.strip().startswith(w) for q, w in VERSE_SET_IN) else ""
                    out.append("| " + em + l.strip())
                first_on_page = False
                continue
            # a line beginning in lower case carries on its paragraph, whatever its box says
            starts = (ind > INDENT or ended or any(p == q and l.startswith(w) for q, w in NEW_PARAGRAPH)) and \
                not re.match(r"[a-z]", l) and not any(p == q and l.startswith(w) for q, w in CARRY_ON)
            ended = ends
            block = "small" if kind == "small" else "body"
            if cur and cur[0] != "note" and re.match(r"[a-z]", l):     # a lower-case line carries on the open block
                block = "small" if cur[0] in ("small", "smallcont") else "body"
            if cur and cur[0] in ("body", "cont") and block == "body" and not starts:
                cur[1] = join_lines(cur[1], l, words)
            elif cur and cur[0] in ("small", "smallcont") and block == "small" and not starts:
                cur[1] = join_lines(cur[1], l, words)
            else:
                prev = next((o for o in reversed(out) if o.strip() and "<!--" not in o and not re.match(r"\[\S+\] ", o) and not o.startswith("{figure ")), "")
                cont = first_on_page and not starts and prev and (p == 204 or not prev.startswith(("#", "{", "|")))
                if cont:
                    block = "small" if p != 204 and prev.startswith("> ") else "body"
                flush()
                if not cont:
                    out.extend(pending)
                    pending.clear()
                if block == "body":
                    cur = ["cont" if cont else "body", l]
                else:
                    cur = ["smallcont" if cont else "small", l]
            first_on_page = False
        flush()
    flush()
    out.extend(pending)
    OUT.write_text("\n".join(out).lstrip() + "\n", encoding="utf-8")
    HYPHENS.write_text("# Hyphens kept at a line end\n\nBy scripts/layout.py: check each on the scan; a word to join goes in "
                       "JOIN.\n\n" + "".join(f"- {w}\n" for w in sorted(set(KEPT))), encoding="utf-8")
    print(OUT.relative_to(ROOT), sum(1 for o in out if o and not o.startswith(("<!--", "\n"))), "blocks")


if __name__ == "__main__":
    main()
