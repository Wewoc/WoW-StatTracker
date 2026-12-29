#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The animated picture at the top of the READMEs (docs/images/tour-en.gif and tour-de.gif), made from the finished pictures in docs/images/.
Developer tool (not part of the release; it needs PyQt6, so run it with the build venv). Run it after the pictures were made again.

What it does: every picture of FRAMES is made 960 pixels wide, cut (or filled up with the ground of the page) to 960 x 570 and shown for its time, in an
endless loop. Qt reads GIF files but does not write them, so the file is written here: one table of 256 colors per picture (median cut, no
dithering: the text stays sharp and the file small) and the LZW packing of the format.

Usage (from the repository root):
  .venv-build/Scripts/python.exe tools/make_gif.py                       # both languages, into docs/images/
  .venv-build/Scripts/python.exe tools/make_gif.py --lang de --pictures <folder> --out <folder>
"""
import argparse
import struct
import sys
from collections import Counter
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage, QPainter

IMAGES = Path(__file__).resolve().parent.parent / "docs" / "images"
LANGS = ("en", "de")
WIDTH, HEIGHT = 960, 570
GROUND = "#121212"                 # --bg of the page
# (picture, the part that is kept when it is higher: "top" or "bottom", seconds)
FRAMES = (("stats", "bottom", 3), ("groups", "bottom", 3), ("sessions", "bottom", 3), ("map", "top", 3), ("history", "top", 3))
COLORS = 256


def frame(picture, keep, width=WIDTH, height=HEIGHT):
    """The picture at the width of the animation, cut to its height, or in the middle of the ground when it is lower."""
    scaled = picture.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
    if scaled.height() < height:
        top = (height - scaled.height()) // 2
    else:
        top = 0 if keep == "top" else height - scaled.height()
    image = QImage(width, height, QImage.Format.Format_RGB888)
    image.fill(QColor(GROUND))
    painter = QPainter(image)
    painter.drawImage(0, top, scaled)
    painter.end()
    return image


def pixels(image):
    """The colors of the image, row by row, as (red, green, blue)."""
    found = []
    for y in range(image.height()):
        row = image.constScanLine(y).asstring(image.width() * 3)
        found += zip(row[0::3], row[1::3], row[2::3])
    return found


def palette(counts, size=COLORS):
    """{color: number of its entry} and the entries, at most `size`: the box of colors with the widest spread is cut in two at the middle of its pixels
    until there are enough, an entry is the mean of its box. With no more colors than entries every color stays as it is."""
    def spread(box):
        return max((max(c[i] for c, _n in box) - min(c[i] for c, _n in box), i) for i in range(3))

    boxes = [sorted(counts.items())]
    spreads = [spread(boxes[0])]
    while len(boxes) < size:
        at = max(range(len(boxes)), key=lambda k: spreads[k][0])
        width, channel = spreads[at]
        if not width:
            break
        box = sorted(boxes[at], key=lambda entry: entry[0][channel])
        half, seen, cut = sum(n for _c, n in box) / 2, 0, 1
        for k, (_c, n) in enumerate(box[:-1], 1):
            seen, cut = seen + n, k
            if seen >= half:
                break
        boxes[at:at + 1] = [box[:cut], box[cut:]]
        spreads[at:at + 1] = [spread(box[:cut]), spread(box[cut:])]
    entries, number = [], {}
    for k, box in enumerate(boxes):
        total = sum(n for _c, n in box)
        entries.append(tuple(round(sum(c[i] * n for c, n in box) / total) for i in range(3)))
        number.update((c, k) for c, _n in box)
    return number, entries


def lzw(data):
    """The numbers of the pixels (bytes) packed as the format wants them, with 8 bits per pixel."""
    clear, end = 256, 257
    out, held, bits = bytearray(), 0, 0
    codes, size = {}, 9
    word = None                       # the code of the pixels read so far that are in the table

    def put(code):
        nonlocal held, bits
        held |= code << bits
        bits += size
        while bits >= 8:
            out.append(held & 255)
            held >>= 8
            bits -= 8

    put(clear)
    for value in data:
        if word is None:
            word = value
            continue
        known = codes.get((word, value))
        if known is not None:
            word = known
            continue
        put(word)
        new = end + 1 + len(codes)
        if new < 4096:
            codes[word, value] = new
            if new == 1 << size:
                size += 1
        else:                         # the table is full: start again
            put(clear)
            codes, size = {}, 9
        word = value
    if word is not None:
        put(word)
    put(end)
    if bits:
        out.append(held & 255)
    return bytes(out)


def gif(images):
    """The file: images = [(QImage in RGB888, seconds)], all of one size, in an endless loop."""
    width, height = images[0][0].width(), images[0][0].height()
    out = [b"GIF89a", struct.pack("<2H3B", width, height, 0x70, 0, 0), b"\x21\xff\x0bNETSCAPE2.0\x03\x01", struct.pack("<HB", 0, 0)]
    for image, seconds in images:
        colors = pixels(image)
        number, entries = palette(Counter(colors))
        entries += [(0, 0, 0)] * (COLORS - len(entries))
        packed = lzw(bytes(number[color] for color in colors))
        out += [b"\x21\xf9\x04\x04", struct.pack("<H2B", round(seconds * 100), 0, 0), b"\x2c", struct.pack("<4HB", 0, 0, width, height, 0x87),
                b"".join(bytes(entry) for entry in entries), b"\x08"]
        out += [bytes((len(packed[k:k + 255]),)) + packed[k:k + 255] for k in range(0, len(packed), 255)]
        out.append(b"\0")
    return b"".join(out) + b";"


def make(pictures, out, lang):
    """Writes tour-<lang>.gif into `out` from the pictures <name>-<lang>.png of the folder `pictures`; returns its path."""
    images = []
    for name, keep, seconds in FRAMES:
        path = Path(pictures) / f"{name}-{lang}.png"
        picture = QImage(str(path))
        if picture.isNull():
            raise SystemExit(f"cannot read the picture {path}")
        images.append((frame(picture, keep), seconds))
    target = Path(out) / f"tour-{lang}.gif"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(gif(images))
    return target


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pictures", default=str(IMAGES), help="the folder with the finished pictures (default docs/images)")
    ap.add_argument("--out", default=str(IMAGES), help="the folder for the animations (default docs/images)")
    ap.add_argument("--lang", choices=LANGS, help="only this language")
    a = ap.parse_args(argv)
    for lang in (a.lang,) if a.lang else LANGS:
        path = make(a.pictures, a.out, lang)
        print(f"{path}  ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    sys.exit(main())
