#!/usr/bin/env python3
"""Read printed pp. 4 and 5 from Cornell's copy, for leaves missing in the Duke witness."""

import json
import os
import subprocess
import tempfile
from pathlib import Path

from read_scan import HELPER_SRC, OUT
from reconcile import WIT, hocr_pages

SOURCE = WIT / "cornell-supplement"


def main():
    pages = json.loads((SOURCE / "Archive page numbers.json").read_text())["pages"]
    offset = next(row["leafNum"] - 7 for row in pages if row["pageNumber"] == "7")
    archive = hocr_pages(SOURCE / "Archive hOCR.html")
    output = OUT / "cornell-supplement"
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.setdefault("OMP_THREAD_LIMIT", "1")
    with tempfile.TemporaryDirectory() as scratch:
        binary = Path(scratch) / "vision_ocr"
        subprocess.run(["swiftc", "-O", str(HELPER_SRC), "-o", str(binary)], check=True)
        for page in (4, 5):
            image = SOURCE / f"{page}.jpg"
            ia = "\n".join(line[0] for line in archive[page + offset])
            vision = subprocess.run([str(binary), str(image)], capture_output=True, text=True, check=True).stdout
            vision_lines = [row.split("\t", 1)[1] for row in vision.splitlines() if "\t" in row]
            if not vision_lines:
                raise RuntimeError(f"Vision returned no text for p. {page}")
            tess = subprocess.run(["tesseract", str(image), "stdout", "-l", "eng"],
                                  capture_output=True, text=True, env=env, check=True).stdout
            for engine, text in (("ia", ia), ("vision", "\n".join(vision_lines)), ("tesseract", tess)):
                (output / f"{engine}-{page}.txt").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
