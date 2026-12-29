# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# The animated picture of the READMEs (tools/make_gif.py): what is written is read again with the GIF reader of Qt. Skipped without PyQt6.

import importlib.util
import random
from collections import Counter
from pathlib import Path

import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtGui import QColor, QImage, QImageReader  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("make_gif", ROOT / "tools" / "make_gif.py")
make_gif = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_gif)


def image_of(width, height, color):
    image = QImage(width, height, QImage.Format.Format_RGB888)
    for y in range(height):
        for x in range(width):
            image.setPixelColor(x, y, QColor(*color(x, y)))
    return image


def read(path):
    """[(pixels, delay in milliseconds)] of the file as Qt reads it, and how often it repeats (-1 = for ever)."""
    reader, found = QImageReader(str(path)), []
    while reader.canRead():
        image = reader.read()
        assert not image.isNull(), reader.errorString()
        found.append((make_gif.pixels(image.convertToFormat(QImage.Format.Format_RGB888)), reader.nextImageDelay()))
    return found, reader.loopCount()


@pytest.mark.parametrize("colors, width, height", [(1, 7, 5), (2, 300, 200), (17, 64, 64), (256, 400, 300)])
def test_a_picture_of_few_colors_comes_back_exactly(tmp_path, colors, width, height):
    """Noise of 256 colors fills the table of the packing many times, so every width of the codes and the restart are used."""
    rng = random.Random(colors)
    table = [(k, 255 - k, k * 7 % 256) for k in range(colors)]
    image = image_of(width, height, lambda x, y: rng.choice(table))
    (tmp_path / "x.gif").write_bytes(make_gif.gif([(image, 1)]))
    ((found, _delay),), _loops = read(tmp_path / "x.gif")
    assert found == make_gif.pixels(image)


def test_the_pictures_have_their_times_and_repeat_for_ever(tmp_path):
    images = [(image_of(9, 4, lambda x, y, c=c: (c, x, y)), seconds) for c, seconds in ((10, 3), (200, 1.5))]
    (tmp_path / "x.gif").write_bytes(make_gif.gif(images))
    found, loops = read(tmp_path / "x.gif")
    assert [delay for _p, delay in found] == [3000, 1500] and loops == -1
    assert [pixels for pixels, _d in found] == [make_gif.pixels(image) for image, _s in images]


def test_many_colors_become_256_that_are_close():
    counts = Counter({(r, g, 40): 1 for r in range(0, 256, 5) for g in range(0, 256, 5)})
    number, entries = make_gif.palette(counts)
    assert len(entries) == 256 and set(number) == set(counts)
    assert max(abs(a - b) for color, k in number.items() for a, b in zip(color, entries[k])) <= 16


def test_a_frame_is_cut_at_the_chosen_end_or_filled_up_with_the_ground():
    high = image_of(20, 40, lambda x, y: (255, 0, 0) if y < 20 else (0, 0, 255))
    assert set(make_gif.pixels(make_gif.frame(high, "top", 20, 10))) == {(255, 0, 0)}
    assert set(make_gif.pixels(make_gif.frame(high, "bottom", 20, 10))) == {(0, 0, 255)}
    low = make_gif.pixels(make_gif.frame(image_of(20, 4, lambda x, y: (255, 0, 0)), "top", 20, 10))
    assert low[:60] == [(18, 18, 18)] * 60 == low[-60:] and low[60:140] == [(255, 0, 0)] * 80


def test_every_language_has_the_pictures_it_is_made_of():
    for lang in make_gif.LANGS:
        for name, keep, seconds in make_gif.FRAMES:
            assert (make_gif.IMAGES / f"{name}-{lang}.png").is_file() and keep in ("top", "bottom") and 1 <= seconds <= 5


def test_make_writes_one_file_per_language_and_names_a_missing_picture(tmp_path, monkeypatch):
    monkeypatch.setattr(make_gif, "FRAMES", (("a", "top", 1), ("b", "top", 2)))
    image_of(96, 57, lambda x, y: (x, y, 0)).save(str(tmp_path / "a-en.png"))
    with pytest.raises(SystemExit, match="b-en.png"):
        make_gif.main(["--pictures", str(tmp_path), "--out", str(tmp_path / "out"), "--lang", "en"])
    assert not (tmp_path / "out").exists()
    image_of(96, 57, lambda x, y: (0, x, y)).save(str(tmp_path / "b-en.png"))
    make_gif.main(["--pictures", str(tmp_path), "--out", str(tmp_path / "out"), "--lang", "en"])
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["tour-en.gif"]
    found, _loops = read(tmp_path / "out" / "tour-en.gif")
    assert [len(pixels) for pixels, _d in found] == [make_gif.WIDTH * make_gif.HEIGHT] * 2
