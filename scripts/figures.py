#!/usr/bin/env python3
"""Crop and orient the two unnumbered plate groups from the primary scan."""

import io
from pathlib import Path

from PIL import Image, ImageOps

from crops import images

ARTWORK = Path(__file__).resolve().parent.parent / "artwork"

# Fractional crop boxes retain the original printed labels inside the illustrations.
PLATES = {
    114: ((.07, .12, .99, .87), -90, "Experiments I and II: an original spiral and four circles with the corresponding reproductions."),
    115: ((.12, .055, .91, .89), 0, "Experiment III: a four-pointed shape compared with two angular reproductions."),
    116: ((.07, .05, .92, .85), 0, "Experiment IV: a looping original and several looping reproductions."),
    117: ((.18, .11, .68, .85), 0, "Experiment V: an inverted triangle with a stem, and its reproduction."),
    118: ((.17, .11, .85, .83), 0, "Experiment VI: four parallel horizontal bars compared with four drawn lines."),
    119: ((.21, .10, .74, .86), 0, "Experiment VII: a profile and its smaller reproduction."),
    120: ((.15, .07, .87, .82), 0, "Experiment VIII: four circles joined across the diagonals, with a hand-drawn reproduction."),
    234: ((.13, .08, .94, .90), -90, "Figure I: a pencil sketch of a cluster of trees on sloping ground."),
    235: ((.08, .10, .96, .85), -90, "Figure II: a dark cluster of trees against a lighter hillside."),
    236: ((.12, .11, .96, .83), -90, "Figure III: a landscape dominated by a spreading tree."),
    237: ((.11, .09, .85, .90), -90, "Figure IV: trees at the edge of a rough, open landscape."),
    238: ((.10, .06, .90, .89), 0, "Figures V and VI: photographs of a wooded site and a rocky coastal landscape."),
    239: ((.09, .05, .89, .95), 0, "Figures VII and VIII: photographs of bent branches against a cloth backdrop."),
    240: ((.11, .05, .93, .95), 0, "A sketch from a hallucination above a photograph of the actual spot, both showing trees."),
}


def main():
    archive, names = images()
    ARTWORK.mkdir(exist_ok=True)
    for leaf, (box, rotation, _) in PLATES.items():
        with Image.open(io.BytesIO(archive.read(names[leaf]))) as page:
            width, height = page.size
            crop = tuple(round(v * extent) for v, extent in zip(box, (width, height, width, height)))
            plate = ImageOps.grayscale(page.crop(crop))
            if leaf < 121:
                plate = ImageOps.autocontrast(plate, cutoff=(0.25, 1.25))
            plate = plate.convert("RGB")
        if rotation:
            plate = plate.rotate(rotation, expand=True)
        plate.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
        plate.save(ARTWORK / f"figure-{leaf}.jpg", quality=91, progressive=False, subsampling=0)


if __name__ == "__main__":
    main()
