#!/usr/bin/env python3
"""Build the EPUB of James H. Hyslop’s Contact with the Other World (Century, 1919)."""

import difflib
import html
import re
import sys
import unicodedata
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contents as printed  # noqa: E402
import figures  # noqa: E402
import layout  # noqa: E402
import text as page_text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEXT = ROOT / "proofreading" / "text-final.md"
INDEX_MD = ROOT / "proofreading" / "index.md"
ABOUT = ROOT / "proofreading" / "about.html"
COVER = ROOT / "artwork" / "cover.jpg"
CSS = Path(__file__).resolve().parent / "book.css"
TITLE = "Contact with the Other World"
OUT = ROOT / "build" / f"{TITLE}.epub"
BOOK_ID = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "reader-edition/contact-with-the-other-world/1919"))

# The Anamnesis Edition: its number (raise it for each release) and who prepared it
EDITION, EDITION_YEAR, EDITOR = "1.0", "2026", "Daniel Stout II"
REPO = "https://github.com/djstout/contact-with-the-other-world"
SCAN = "https://archive.org/details/contactwithother00hysl_0"

ROMAN = ["", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv", "xvi"]
INDEX_PAGES = range(521, 526)
FIGURES = ROOT / "artwork"
PLATE_LEAVES = set(range(113, 121)) | set(range(233, 241))
BLANK = {14, 18, 58, 146, 148, 366}
TRAILING = set()


def page_label(leaf):
    if 9 <= leaf <= 16:
        return ROMAN[leaf - 8]
    if leaf in PLATE_LEAVES:
        return f"plate-{leaf}"
    if 17 <= leaf <= 525:
        return str(leaf - (16 if leaf <= 112 else 24 if leaf <= 232 else 32))
    raise ValueError(f"No printed page for scan leaf {leaf}")


def roman_value(r):
    v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    return sum(-v[a] if i + 1 < len(r) and v[a] < v[r[i + 1]] else v[a] for i, a in enumerate(r))


# ---------------------------------------------------------------------------------------------------------------
# The figures
# ---------------------------------------------------------------------------------------------------------------

COLUMN = 2000          # the text's width on the scan, in pixels: a figure is set at its printed share of it
# A figure drawn over several pages is one figure of several images
from figures import PLATES

FIGURE_IMAGES = {"96": list(map(str, range(114, 121))), "208": list(map(str, range(234, 241)))}
FIGURE_ALT = {str(leaf): description for leaf, (_, _, description) in PLATES.items()}
PLATE_IDS = {"96": "telepathy-plates", "208": "gifford-plates"}


def figure_width(img):
    return 92


# ---------------------------------------------------------------------------------------------------------------
# Typesetting
# ---------------------------------------------------------------------------------------------------------------

PB_OPEN, PB_CLOSE = "\x03", "\x04"
NOTE_LINE = layout.NOTE_LINE
AM_PM = re.compile(r"(?<!furt )\b([AaPp])\. ?([Mm])\.")      # not Franckfurt A. M. (am Main)
NBSP = "\u00a0"


def pb(label):
    return (f'<span class="pb" id="p{label}" epub:type="pagebreak" role="doc-pagebreak" '
            f'aria-label="Page {label}" title="Page {label}"></span>')


def small_caps(s):
    """Words the book sets in capitals (PYTHAGORAS, TRANSL.) as small capitals."""
    def sc(m):
        w = m.group(0)
        if re.fullmatch(r"[IVXLC]+", w):
            return w                                         # a numeral: XI, LXX
        return f'<span class="sc">{w[0] + w[1:].lower()}</span>'
    return re.sub(r"(?<![\w&;])[A-ZÄÖÜ][A-ZÄÖÜ’]*[A-ZÄÖÜ](?![\w’])", sc, s)


def typeset(s, refs=None):
    """Escape, then italics (*...*), capitals, the hours (A.M., P.M., in small capitals), page markers and note
    references ([^n])."""
    literal_star = "\x05"
    s = re.sub(r"(?<!\S)\*(?!\S)", literal_star, s)
    if s.count("*") % 2:
        sys.exit(f"unbalanced italics: {s[:120]!r}")
    s = html.escape(s, quote=False)
    s = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", s)
    s = small_caps(s).replace(literal_star, "&#42;")
    s = AM_PM.sub(lambda m: f'<span class="sc">{m.group(1).lower()}.{m.group(2).lower()}.</span>', s)
    s = s.replace(". . .", f".{NBSP}.{NBSP}.")
    s = re.sub(r"[ \t]{2,}", " ", s).strip()
    s = re.sub(PB_OPEN + r"([^" + PB_CLOSE + r"]+)" + PB_CLOSE, lambda m: pb(m.group(1)), s)
    s = re.sub(r"\[\^(\d+)\]", (lambda m: refs(int(m.group(1)))) if refs else (lambda m: ""), s)
    return s


def unmarked(s):
    """A heading without its page markers and note references, its italics kept."""
    return re.sub(r"\[\^\d+\]|" + PB_OPEN + "[^" + PB_CLOSE + "]*" + PB_CLOSE, "", s)


def plain(s):
    """A heading for the contents and the tab: no marks, notes or asterisks."""
    return unmarked(s).replace("*", "")


# ---------------------------------------------------------------------------------------------------------------
# The text: sections and their blocks
# ---------------------------------------------------------------------------------------------------------------

class Section:
    def __init__(self, kind, first, title, file, kicker=None, book=None):
        self.kind, self.first, self.title, self.file, self.kicker, self.book = kind, first, title, file, kicker, book
        self.marks = ""
        self.blocks = []          # [kind, ...]
        self.id = None


class Heading:
    """A heading of the text, as the Contents list them: level 1 a Book, 2 a chapter, 3-5 the sections within."""
    def __init__(self, level, title, pdf, file, hid):
        self.level, self.title, self.pdf, self.file, self.id = level, title, pdf, file, hid


USED = []
ALL_NOTES = {}    # n: (text, pdf); each section takes those it refers to
HEADINGS = []


def load_pages():
    t = TEXT.read_text(encoding="utf-8")
    return {int(n): [x for x in b.split("\n") if x.strip()]
            for n, b in re.findall(r"<!-- Page (\d+) -->\n(.*?)(?=<!-- Page |\Z)", t, re.S)}


def heading_text(s):
    """A heading's words: the book sets its headings in italic or small capitals throughout, which the style sheet
    gives them; its note reference kept."""
    return s.replace("*", "").strip()


def sections_from_text(pages, words):
    secs = []
    sec = None
    book = None
    pending = []                  # page labels not yet placed
    counter = [0]

    def mark():
        nonlocal pending
        s = "".join(f"{PB_OPEN}{l}{PB_CLOSE}" for l in pending)
        pending = []
        return s

    def new(s):
        nonlocal sec
        sec = s
        sec.marks = mark()
        secs.append(sec)

    def hid():
        counter[0] += 1
        return f"h{counter[0]}"

    def heading(level, title, pdf):
        h = Heading(level, plain(title), pdf, sec.file, hid())
        HEADINGS.append(h)
        return h.id

    def last_text_block(kinds, skip):
        """The open block a carried-on line belongs to: the last of `kinds`, past any blocks of `skip` (a figure
        or a note in small type set at the foot of the page)."""
        for b in reversed(sec.blocks):
            if b[0] in kinds:
                return b
            if b[0] not in skip:
                return None
        return None

    for pdf in sorted(set(pages) | BLANK):
        label = page_label(pdf)
        if pdf in TRAILING:
            b = sec.blocks[-1]
            if isinstance(b[1], list):
                b[1][-1] += f"{PB_OPEN}{label}{PB_CLOSE}"
            else:
                b[1] += f"{PB_OPEN}{label}{PB_CLOSE}"
            continue
        pending.append(label)
        for line in pages.get(pdf, []):
            m = re.match(r"# (Preface|Translator’s Note)$", line)
            if m:
                new(Section("front", pdf, m.group(1), "preface.xhtml" if m.group(1) == "Preface"
                            else "translators-note.xhtml"))
                continue
            m = re.match(r"# Part ([IV]+): (.+)", line)
            if m:
                book = m.group(1)
                new(Section("book", pdf, m.group(2), f"book{roman_value(book)}.xhtml", f"Part {book}", book))
                sec.id = heading(1, line[2:], pdf)
                continue
            m = re.match(r"## (.+)", line)
            if m and sec.kind == "front":
                sec.blocks.append(["h2", mark() + heading_text(m.group(1)), None])
                continue
            if m:
                t = heading_text(m.group(1))
                mc = re.match(r"Chapter ([IVXL]+): (.+)", t)
                if mc:
                    n = roman_value(mc.group(1))
                    new(Section("chapter", pdf, mc.group(2), f"b{roman_value(book)}-ch{n:02d}.xhtml",
                                f"Chapter {mc.group(1)}", book))
                else:
                    n = int(re.match(r"(\d+)\.", t).group(1))
                    new(Section("chapter", pdf, t, f"b{roman_value(book)}-{n:02d}.xhtml", None, book))
                sec.id = heading(2, t.replace(":", ".", 1) if mc else t, pdf)
                continue
            m = re.match(r"(###|####|#####) (.+)", line)
            if m:
                level = len(m.group(1))
                t = heading_text(m.group(2))
                sec.blocks.append([{3: "h2", 4: "h3", 5: "h4"}[level], mark() + t, heading(level, t, pdf)])
                continue
            m = re.match(r"\[\^(\d+)\]: (.+)", line)
            if m:
                n = int(m.group(1))
                if n in ALL_NOTES:
                    sys.exit(f"note {n} twice")
                ALL_NOTES[n] = (m.group(2), pdf)      # a page's notes stand at its foot, after any new heading
                continue
            m = re.match(r"\{figure ([\d-]+)\} (.+)", line)
            if m:
                sec.blocks.append(["figure", mark(), m.group(1), m.group(2)])
                continue
            m = re.match(r"\{(formula|label)\} (.+)", line)
            if m:
                sec.blocks.append([m.group(1), mark() + m.group(2)])
                continue
            m = re.match(r"\{(th|tr)\} (.*)", line)
            if m:
                cells = [c.strip() for c in m.group(2).split("|")]
                cells[0] = mark() + cells[0]
                if sec.blocks and sec.blocks[-1][0] == "table":
                    sec.blocks[-1][1].append((m.group(1), cells))
                else:
                    sec.blocks.append(["table", [(m.group(1), cells)]])
                continue
            m = re.match(r"\{signature\} (.+)", line)
            if m:
                if sec.blocks and sec.blocks[-1][0] == "signature":
                    sec.blocks[-1][1].append(mark() + m.group(1))
                else:
                    sec.blocks.append(["signature", [mark() + m.group(1)]])
                continue
            if line == "|":                                   # a stanza ends
                if not (sec.blocks and sec.blocks[-1][0] == "poem"):
                    sys.exit(f"page {pdf}: a stanza break outside verse")
                sec.blocks[-1][1].append(None)
                continue
            if line.startswith("| "):
                if sec.blocks and sec.blocks[-1][0] == "poem":
                    sec.blocks[-1][1].append(mark() + line[2:])
                else:
                    sec.blocks.append(["poem", [mark() + line[2:]]])
                continue
            small = line.startswith("> ")
            if small:
                line = line[2:]
            if line.startswith("+ "):
                prev = last_text_block(("small",) if small else ("p",), ("figure",) if small else ("figure", "small", "table", "label"))
                rest = line[2:]
                if prev is None:
                    sec.blocks.append(["small" if small else "p", mark() + rest])
                    continue
                joined = layout.join_lines(prev[1], rest, words)
                cut = len(joined) - len(rest)
                if joined.endswith(rest) and prev[1].endswith("-") and cut == len(prev[1]) - 1:
                    cut += re.match(r"[^\s]*", rest).end()          # after the word the page broke
                prev[1] = joined[:cut] + mark() + joined[cut:]
                continue
            if line.startswith(("{", "#")):
                sys.exit(f"page {pdf}: markup not understood: {line[:60]!r}")
            sec.blocks.append(["small" if small else "p", mark() + line])
    if pending:
        sys.exit(f"page markers with nowhere to go: {pending}")
    return secs


# ---------------------------------------------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------------------------------------------

def page_doc(title, body):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head>
  <meta charset="UTF-8"/>
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" type="text/css" href="style.css"/>
</head>
<body>
{body}
</body>
</html>
"""


def header(h, kicker=None, marks="", hid=None):
    out = '<div class="chapter-header">'
    if kicker:
        out += f'<p class="chapter-kicker">{marks}{kicker}</p>'
    idattr = f' id="{hid}"' if hid else ""
    out += f'<h1 class="chapter-title"{idattr}>{"" if kicker else marks}{h}</h1>'
    return out + '<p class="chapter-fleuron" aria-hidden="true">❦</p></div>'


class Notes:
    """A section's notes. The book numbers them afresh on each page; this edition numbers them through each chapter,
    and gives the page of each."""

    def __init__(self):
        self.notes, self.used = ALL_NOTES, []

    def ref(self, n):
        if n not in self.notes:
            sys.exit(f"reference {n} but no such note")
        if n in self.used:
            sys.exit(f"note {n} referred to twice")
        self.used.append(n)
        k = len(self.used)
        return (f'<a class="fn-ref" id="fnref-{k}" href="#fn-{k}" epub:type="noteref" role="doc-noteref">'
                f'<sup>{k}</sup></a>')

    @staticmethod
    def body(t):
        """A note's text: its verse a line to a line (after a line separator and a bar), its paragraphs each on a
        new line (after a line separator)."""
        parts = t.split(NOTE_LINE)
        out = []
        for k, p in enumerate(parts):
            if p.startswith("| "):
                out.append(f'<span class="note-line">{typeset(p[2:])}</span>')
            elif k:
                out.append(f'<span class="note-prose">{typeset(p)}</span>')
            else:
                out.append(typeset(p))
        return "".join(out)

    def html(self):
        if self.used != sorted(self.used):
            sys.exit(f"notes out of order: {self.used}")
        if not self.used:
            return ""
        rows = []
        for k, n in enumerate(self.used, 1):
            t, pdf = self.notes[n]
            back = f'<a class="fn-back" href="#fnref-{k}" title="Back to the text">{k}</a> '
            rows.append(f'<aside class="footnote" epub:type="footnote" role="doc-footnote" id="fn-{k}"><p>'
                        f'{back}{self.body(t)} <span class="fn-page">(p. {page_label(pdf)})</span></p></aside>')
        return ('<section class="footnotes" epub:type="footnotes" role="doc-endnotes">'
                '<h2 class="footnotes-heading">Notes</h2>' + "\n".join(rows) + "</section>")


ATTRIBUTION = re.compile(r"(?:—|\().*")


def poem_html(lines, refs):
    """Verse, a stanza to a stanza; a closing line that names the author (—Molière., (Flournoy, loc. cit.)) set
    to the right after it."""
    attribution = None
    if lines[-1] is not None and ATTRIBUTION.fullmatch(re.sub(PB_OPEN + "[^" + PB_CLOSE + "]*" + PB_CLOSE, "",
                                                              lines[-1])):
        attribution = lines.pop()
    out = []
    if lines:
        rows, stanza = [], False
        for l in lines:
            if l is None:
                stanza = True
                continue
            cls = ["line"]
            if stanza:
                cls.append("stanza")
            body = typeset(l, refs)
            if "\u2003" in l:
                cls.append("indent")
                body = body.replace("\u2003", "")
            rows.append(f'<p class="{" ".join(cls)}">{body}</p>')
            stanza = False
        out.append('<div class="poem">' + "".join(rows) + "</div>")
    if attribution:
        out.append(f'<p class="attribution">{typeset(attribution, refs)}</p>')
    return "".join(out)


def figure_html(marks, fid, caption):
    imgs = FIGURE_IMAGES.get(fid, [fid])
    parts = []
    for img in imgs:
        if img not in FIGURE_ALT:
            sys.exit(f"figure {img}: no description")
        with Image.open(FIGURES / f"figure-{img}.jpg") as im:
            w, h = im.size
        parts.append(f'<p class="figure-img"><img src="images/figure-{img}.jpg" width="{w}" height="{h}" '
                     f'style="width: {figure_width(img)}%" alt="{html.escape(FIGURE_ALT[img])}"/></p>')
    cap = typeset(caption)
    cap = re.sub(r"^(Figs?\.)", r'<span class="sc">\1</span>', cap)
    anchor = f' id="{PLATE_IDS[fid]}"' if fid in PLATE_IDS else ""
    return (f'<div class="plate-group"{anchor}>{typeset(marks)}'
            f'<p class="figure-caption">{cap}</p>'
            + "".join(f'<div class="figure">{part}</div>' for part in parts) + "</div>")


def table_html(rows, refs):
    head = [cells for kind, cells in rows if kind == "th"]
    body = [cells for kind, cells in rows if kind == "tr"]
    if [k for k, _ in rows][:len(head)] != ["th"] * len(head):
        sys.exit(f"a table heading within its rows: {rows[0][1]}")

    def cell(tag, c):
        num = ' class="num"' if re.fullmatch(r"[\d.,:/ ]+|[\d.,]+ times", re.sub(r"\x03[^\x04]*\x04", "", c)) else ""
        return f"<{tag}{num}>{typeset(c, refs)}</{tag}>"
    out = '<div class="table-wrap"><table class="book-table">'
    if head:
        out += "<thead>" + "".join("<tr>" + "".join(cell("th", c) for c in r) + "</tr>" for r in head) + "</thead>"
    out += "<tbody>" + "".join("<tr>" + "".join(cell("td", c) for c in r) + "</tr>" for r in body) + "</tbody>"
    return out + "</table></div>"


def body_html(sec, notes):
    out = []
    after = "heading"           # what the paragraph follows: a heading, a display (formula, table, verse) or text
    for b in sec.blocks:
        kind = b[0]
        if kind in ("h2", "h3", "h4"):
            cls = {"h2": "section-heading", "h3": "subheading", "h4": "minor-heading"}[kind]
            idattr = f' id="{b[2]}"' if b[2] else ""
            out.append(f'<{kind} class="{cls}"{idattr}>{typeset(b[1], notes.ref)}</{kind}>')
        elif kind == "numeral":
            out.append(f'<h2 class="section-numeral" id="{b[2]}">{typeset(b[1], notes.ref)}</h2>')
        elif kind == "p":
            text = b[1]
            bare = re.sub(PB_OPEN + "[^" + PB_CLOSE + "]*" + PB_CLOSE, "", text)
            if after == "heading":
                cls = ' class="first"'
            elif after == "display" and re.match(r"[a-z]", bare):
                cls = ' class="cont"'            # the sentence the formula or table stood in goes on
            else:
                cls = ""
            out.append(f"<p{cls}>{typeset(text, notes.ref)}</p>")
        elif kind == "small":
            out.append(f'<p class="small-print">{typeset(b[1], notes.ref)}</p>')
        elif kind == "figure":
            out.append(figure_html(b[1], b[2], b[3]))
        elif kind == "formula":
            out.append(f'<p class="formula">{typeset(b[1], notes.ref)}</p>')
        elif kind == "label":
            out.append(f'<p class="label">{typeset(b[1], notes.ref)}</p>')
        elif kind == "table":
            out.append(table_html(b[1], notes.ref))
        elif kind == "poem":
            out.append(poem_html(list(b[1]), notes.ref))
        elif kind == "signature":
            out.append('<div class="signature">' + "".join(f"<p>{typeset(l)}</p>" for l in b[1]) + "</div>")
        if kind in ("h2", "h3", "h4", "numeral"):
            after = "heading"
        elif kind in ("formula", "table", "poem", "figure"):
            after = "display"
        elif kind in ("p", "small", "label"):
            after = "text"
    return out


def doc_title(sec):
    if sec.kind == "chapter" and sec.kicker:
        return f"{sec.kicker}: {plain(sec.title)}"
    if sec.kind == "book":
        return f"{sec.kicker}: {plain(sec.title)}"
    return plain(sec.title)


def section_doc(sec):
    notes = Notes()
    if sec.kind == "book":
        head = (f'<div class="part-header solo" id="{sec.id}"><p class="part-number">{typeset(sec.marks)}{sec.kicker}'
                f'</p><h1 class="part-title">{typeset(sec.title, notes.ref)}</h1></div>')
    else:
        head = header(typeset(sec.title, notes.ref), sec.kicker, typeset(sec.marks), sec.id)
    body = body_html(sec, notes)
    USED.extend(notes.used)
    return page_doc(doc_title(sec), head + "\n".join(body) + notes.html())


def index_doc(page_file):
    """The index as printed, each page number linked to its page."""
    linked = 0

    def link_number(number):
        nonlocal linked
        if number not in page_file:
            sys.exit(f"index: page {number} is not in the book")
        linked += 1
        return f'<a class="idx-link" href="{page_file[number]}#p{number}">{number}</a>'

    def link(m):
        first, last = m.groups()
        return link_number(first) + ("–" + link_number(last) if last else "")

    rows, letters, letter = [], [], None
    marks = ""
    src = re.sub(r"<!--(?! Page \d+ -->).*?-->", "", INDEX_MD.read_text(encoding="utf-8"), flags=re.S)
    for line in src.splitlines():
        m = re.match(r"<!-- Page (\d+) -->", line)
        if m:
            marks += pb(page_label(int(m.group(1))))
            continue
        if not line or line.startswith("<!--"):
            continue
        subentry = line.startswith("> ")
        c = letter if subentry else re.sub(r"^[‘“*]+", "", line)[0].upper()
        c = {"Æ": "A", "Œ": "O"}.get(c, unicodedata.normalize("NFKD", c)[0])      # Æschylus, Élie: A, E
        if c != letter:
            letter = c
            letters.append(c)
            rows.append(f'<h2 class="idx-letter" id="idx-{c}">{c}</h2>')
        body = typeset(line[2:] if subentry else line)
        body = re.sub(r"(?<![\w.;&#–])(\d{1,3})(?:[–-](\d{1,3}))?(?!\w)", link, body)
        css_class = "idx-entry idx-subentry" if subentry else "idx-entry"
        rows.append(f'<p class="{css_class}">{marks}{body}</p>')
        marks = ""
    out = [header("Index"),
           '<p class="readers-note first">The book’s index. Tap a page number to go to that page.</p>',
           '<p class="az-bar">' + " ".join(f'<a href="#idx-{c}">{c}</a>' for c in letters) + "</p>",
           '<div class="idx-columns">', *rows, "</div>"]
    return page_doc("Index", "\n".join(out)), linked


def title_page():
    return page_doc(TITLE, f"""<div class="title-page" epub:type="titlepage">
  <p class="edition-tag">{pb("i")}{pb("ii")}{pb("iii")}1919 · Anamnesis Edition</p>
  <h1 class="book-title">{TITLE}</h1>
  <p class="book-subtitle">The Latest Evidence as to Communication with the Dead</p>
  <hr class="ornament-rule"/>
  <p class="book-by">By</p>
  <p class="book-author">James H. Hyslop, <span class="sc">Ph.D., LL.D.</span></p>
  <p class="colophon-small">Formerly Professor of Logic and Ethics in Columbia University</p>
  <p class="colophon-small">New York · The Century Co. · 1919</p>
  <p class="colophon-small">{pb("iv")}Anamnesis Edition {EDITION} · Prepared by {EDITOR}</p>
</div>""")


def contents_page(secs, has_index):
    """The printed Contents linked to each part and chapter."""
    rows = []
    for h, (level, title, page) in zip(align_contents(), printed.CONTENTS):
        if level == 1:
            if rows:
                rows.append("</ul>")
            number, name = title.split(": ", 1)
            rows.append(f'<h2 class="toc-group"><a href="{h.file}">{number}</a></h2>')
            rows.append(f'<p class="toc-book">{html.escape(name)}</p><ul class="toc-list">')
        else:
            marker = pb("viii") if page == 366 else ""
            rows.append(f'<li class="toc-l2">{marker}<a href="{h.file}#{h.id}">{html.escape(title)}</a> '
                        f'<span class="toc-pg">{page}</span></li>')
    if has_index:
        rows.append('<li><a href="index.xhtml">Index</a> <span class="toc-pg">489</span></li>')
    rows.append("</ul>")
    rows.append('<h2>Illustrations</h2><ul class="toc-list">'
                '<li><a href="b2-ch09.xhtml#telepathy-plates">Experiments in Telepathy</a> '
                '<span class="toc-pg">Facing 96</span></li>'
                '<li><a href="b3-ch14.xhtml#gifford-plates">Thompson–Gifford Case</a> '
                '<span class="toc-pg">Facing 208</span></li></ul>')
    return page_doc("Contents", header("Contents", marks=pb("vii")) + "\n".join(rows))


def nav_doc(secs, page_targets, has_index):
    toc = ['<li><a href="title.xhtml">Title Page</a></li>']
    toc += [f'<li><a href="{s.file}">{html.escape(s.title)}</a></li>' for s in secs if s.kind == "front"]
    toc.append('<li><a href="contents.xhtml">Contents</a></li>')
    for b in (s for s in secs if s.kind == "book"):
        chapters = [s for s in secs if s.kind == "chapter" and s.book == b.book]
        name = f"Part {b.book}: {html.escape(plain(b.title))}"
        if chapters:
            toc.append(f'<li><a href="{b.file}">{name}</a><ol>' + "".join(
                f'<li><a href="{s.file}">{html.escape(doc_title(s))}</a></li>' for s in chapters) + "</ol></li>")
        else:
            toc.append(f'<li><a href="{b.file}">{name}</a></li>')
    if has_index:
        toc.append('<li><a href="index.xhtml">Index</a></li>')
    toc.append('<li><a href="about.xhtml">About This Edition</a></li>')
    plist = "\n".join(f'<li><a href="{f}#p{l}">{l}</a></li>' for l, f in page_targets)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head><meta charset="UTF-8"/><title>Contents</title><link rel="stylesheet" type="text/css" href="style.css"/></head>
<body>
<nav epub:type="toc" id="toc"><h1>Contents</h1><ol>
{chr(10).join(toc)}
</ol></nav>
<nav epub:type="page-list" id="page-list" hidden="hidden"><h1>Pages</h1><ol>
{plist}
</ol></nav>
<nav epub:type="landmarks" id="landmarks" hidden="hidden"><h1>Landmarks</h1><ol>
<li><a epub:type="titlepage" href="title.xhtml">Title Page</a></li>
<li><a epub:type="toc" href="contents.xhtml">Contents</a></li>
<li><a epub:type="bodymatter" href="book1.xhtml">Part I</a></li>
{'<li><a epub:type="index" href="index.xhtml">Index</a></li>' if has_index else ""}
</ol></nav>
</body>
</html>
"""


def edition_credit():
    return (f'<h2 class="section-heading">This Edition</h2>'
            f'<p class="first">Anamnesis Edition {EDITION}, {EDITION_YEAR}. Prepared by {EDITOR}.</p>'
            f'<p>The <a href="{SCAN}">primary scan</a> is held by the Internet Archive.</p>')


def about_page():
    body = ABOUT.read_text(encoding="utf-8") if ABOUT.exists() else ""
    return page_doc("About This Edition", header("About This Edition") + body + edition_credit())


def opf(files, images):
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
             '<item id="css" href="style.css" media-type="text/css"/>']
    for f in files:
        items.append(f'<item id="x-{Path(f).stem}" href="{f}" media-type="application/xhtml+xml"/>')
    for img in images:
        props = ' properties="cover-image"' if img == "cover.jpg" else ""
        items.append(f'<item id="img-{Path(img).stem}" href="images/{img}" media-type="image/jpeg"{props}/>')
    spine = "\n".join(f'<itemref idref="x-{Path(f).stem}"/>' for f in files)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{BOOK_ID}</dc:identifier>
<dc:title>{TITLE}</dc:title>
<dc:creator id="author">James H. Hyslop</dc:creator>
<dc:contributor id="editor">{EDITOR}</dc:contributor>
<meta refines="#editor" property="role" scheme="marc:relators">edt</meta>
<dc:language>en</dc:language>
<dc:date>1919</dc:date>
<dc:publisher>Anamnesis Edition</dc:publisher>
<dc:description>James H. Hyslop’s survey of psychical research and the evidence he considered for survival after death, based on the 1919 Century Co. edition.</dc:description>
<dc:source>{SCAN}</dc:source>
<meta property="dcterms:modified">{modified}</meta>
<meta property="schema:accessMode">textual</meta>
<meta property="schema:accessMode">visual</meta>
<meta property="schema:accessModeSufficient">textual</meta>
<meta property="schema:accessibilityFeature">structuralNavigation</meta>
<meta property="schema:accessibilityFeature">printPageNumbers</meta>
<meta property="schema:accessibilityFeature">alternativeText</meta>
<meta property="schema:accessibilityFeature">tableOfContents</meta>
<meta property="schema:accessibilityHazard">none</meta>
<meta property="schema:accessibilitySummary">Headings, linked notes, the printed page numbers, and a text description of each figure and photograph.</meta>
<meta property="pageBreakSource">Contact with the Other World, The Century Co., New York, 1919</meta>
</metadata>
<manifest>
{chr(10).join(items)}
</manifest>
<spine>
{spine}
</spine>
</package>
"""


def align_contents():
    """The text's headings against the printed Contents, entry by entry: the same level, the same page and much
    the same words (the text's headings are sometimes fuller: "Premonitions Under Hypnotism" for "Under Hypnotism")."""
    heads = HEADINGS
    heads = [h for h in heads if h.level <= 2]
    if len(heads) != len(printed.CONTENTS):
        sys.exit(f"{len(heads)} headings in the text, {len(printed.CONTENTS)} entries in the Contents")
    bad = []
    norm = lambda s: re.sub(r"[^a-z]", "", s.lower())   # noqa: E731
    for h, (level, title, pg) in zip(heads, printed.CONTENTS):
        same = difflib.SequenceMatcher(None, norm(title), norm(h.title)).ratio()
        lettered = level == 4 and h.level == 3 and title.startswith("(")   # Book III's (a), (b) stand next below a chapter
        if (h.level != level and not lettered) or page_label(h.pdf) != str(pg) or same < 0.6:
            bad.append(f"{title!r} (level {level}, p. {pg}): the text has {h.title!r} (level {h.level}, "
                       f"p. {page_label(h.pdf)})")
    if bad:
        sys.exit("the text is not the Contents:\n  " + "\n  ".join(bad))
    return heads


def main():
    raw = page_text.load()
    words = layout.unbroken_words(raw)
    secs = sections_from_text(load_pages(), words)
    has_index = INDEX_MD.exists()

    docs = {}
    if COVER.exists():
        with Image.open(COVER) as im:
            cw, ch = im.size
        docs["cover.xhtml"] = page_doc("Cover", f'<div class="cover"><img src="images/cover.jpg" alt="Cover" '
                                       f'width="{cw}" height="{ch}"/></div>')
    docs["title.xhtml"] = title_page()
    for section in secs:
        if section.kind == "front":
            docs[section.file] = section_doc(section)
    docs["contents.xhtml"] = contents_page(secs, has_index)
    for section in secs:
        if section.kind != "front":
            docs[section.file] = section_doc(section)
    nnotes = len(USED)
    if sorted(USED) != sorted(ALL_NOTES) or USED != sorted(USED):
        sys.exit(f"notes without a reference: {sorted(set(ALL_NOTES) - set(USED))}")
    page_file = {}
    for f, x in docs.items():
        for l in re.findall(r'<span class="pb" id="p([^"]+)"', x):
            page_file[l] = f
    nlinks = 0
    if has_index:
        docs["index.xhtml"], nlinks = index_doc(page_file)
    docs["about.xhtml"] = about_page()

    page_targets = []
    for f, x in docs.items():
        page_targets += [(l, f) for l in re.findall(r'<span class="pb" id="p([^"]+)"', x)]
    order = {page_label(leaf): leaf for leaf in range(9, 526)}
    page_targets.sort(key=lambda t: order[t[0]])
    labels = [l for l, _ in page_targets]
    if len(set(labels)) != len(labels):
        sys.exit(f"page markers in the book twice: {sorted({l for l in labels if labels.count(l) > 1}, key=order.get)}")
    expected = [page_label(p) for p in range(9, 526) if p not in PLATE_LEAVES and (has_index or p not in INDEX_PAGES)]
    lost = [l for l in expected if l not in set(labels)]
    if lost:
        sys.exit(f"pages with no marker: {lost}")
    if not has_index:
        print("No index yet: pp. 489–493 are left out.")

    files = list(docs)
    images = (["cover.jpg"] if COVER.exists() else []) + [f"figure-{i}.jpg" for i in FIGURE_ALT]
    OUT.parent.mkdir(exist_ok=True)
    tmp = OUT.with_suffix(".tmp.epub")
    with zipfile.ZipFile(tmp, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/package.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
""", compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/package.opf", opf(files, images), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav_doc(secs, page_targets, has_index), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", CSS.read_text(encoding="utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        for f, d in docs.items():
            z.writestr(f"OEBPS/{f}", d, compress_type=zipfile.ZIP_DEFLATED)
        for img in images:
            src = COVER if img == "cover.jpg" else FIGURES / img
            if not src.exists():
                sys.exit(f"no {src.relative_to(ROOT)}")
            z.write(src, f"OEBPS/images/{img}", compress_type=zipfile.ZIP_STORED)
    tmp.replace(OUT)
    print(f"Built {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.1f} MB): {len(secs)} sections, "
          f"{nnotes} notes, {len(page_targets)} page markers, {nlinks} index links")


if __name__ == "__main__":
    main()
