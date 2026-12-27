# Contact with the Other World

The base is James H. Hyslop's *Contact with the Other World: The Latest Evidence as to Communication with the Dead*, published by The Century Co., New York, June 1919. The title and copyright leaves establish the imprint and date. The printed index occupies pp. 489–493. Two groups of plates follow pp. 96 and 208.

## Rights

The 1919 edition is in the U.S. public domain. Hyslop died in 1920, so the authorial text clears the handbook's life-plus-70 screen. No translator or separately credited prefacer appears on the title page. Check any separately credited art as the plates are inventoried.

## Why do it: the existing editions

The Project Gutenberg catalog and searches of Standard Ebooks, Wikisource and Faded Page produced no matching edition. Google Books and the Internet Archive have scans. Preserve the original page references, telepathy and Thompson–Gifford illustrations, and index.

## Scans and vote

- Base: https://archive.org/details/contactwithother00hysl_0, 500 ppi, University of Illinois copy.
- Witness: https://archive.org/details/contactwithother00hysl, 400 ppi.
- Witness: https://archive.org/details/contactwithother01hysl, 350 ppi.

The three catalog records identify the 1919 Century issue, with the base and witnesses ending at printed p. 493. Each supplies hOCR, page-number data and JP2 images. The base passed the edge check (0 of 940 page sides flagged), and printed pp. 21–22 were visually inspected. The base hOCR was already made with Tesseract. Local Tesseract adds a separate engine reading on each ABBYY witness, for eight votes where all readings are available. Apple Vision reads all three scans.

Working page identifiers are scan leaves. The primary PDF omits the calibration leaves at the ends. In the main body, scan leaf minus printed page is 16 up to p. 96, 24 from p. 97 to 208, and 32 from p. 209 through the index. The 16 intervening plate leaves have no printed page numbers.


The JP2 ZIPs contain 534, 534 and 530 sequential image entries. Page-by-page OCR matching found the Duke witness lacks printed pp. 4–5 and the Preface. For pp. 4–5 only, use Cornell's copy (https://archive.org/details/cu31924028951247) as the second witness. Both pages were inspected visually. The base has both leaves and the Preface. The latter was transcribed directly. No source leaves have been replaced.

The plate groups were inspected in full. The unnumbered section titles have been set as text, and the fourteen image leaves are retained as baseline RGB JPEGs. The five index leaves were transcribed from the scan in column order. The tables on printed p. 179, the footnotes, and the concluding verse were also checked on the page images.

## Build checks

All three local Vision batches and both Tesseract witness batches finished. The final reconcile processed 492 scan leaves. All 213 remaining disputed passages were checked against the scan crops. The final vote and note checks report no open cases. The EPUB carries 501 ordered page markers, seven notes with return links, 846 index links and 14 plates. EPUBCheck and the series link, image and CSS checks passed. The print build has 547 pages at 432 × 648 points.

## Second pass, before release

- Quotation marks: the vote had turned about ninety the wrong way. Their direction now follows the three Tesseract readings, which see the shape of the mark; `scripts/marks.py` lists every change, and the places where the readings differed were looked at on the scan.
- Words left with a line-end hyphen, blank names (Miss W——), stray specks read as full stops or bullets, and misprints found by a word-list sweep: `scripts/proofreading.py`, `scripts/layout.py` (`JOIN`), `proofreading/book-errors.md`.
- Date lines, closes and signatures of letters are set to the right, and the list of phenomena on pp. 20–21 is set as a list under its three headings.
- Italic single letters and other false italics were dropped after looking at every short italic phrase on the scan.
- The first printed line of Chapters XI and XIII (pp. 125 and 165) was missing and has been restored from the scan; `scripts/layout.py` now stops if a chapter opening is not found.
- The footnote on p. 98 had run into the text and is a linked note again.
