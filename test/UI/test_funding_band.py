## =========================================================================== ##
# MIT License
# Copyright (c) 2025 JIC Smart Factory
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
## =========================================================================== ##
# Author   : JIC Smart Factory
# File Name: ../test/UI/test_funding_band.py
## =========================================================================== ##

# System (Default)
import dataclasses
import hashlib
import math
import os
import re
# Qt must never open a window during tests: the offscreen platform renders without a display.
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
# Pytest (Testing framework) [pip3 install pytest]
import pytest
# Typing (Support for type hints)
import typing as tp
# Numpy (Array computing) [pip3 install numpy]
import numpy as np
# PyQt5 (Qt bindings) [pip3 install PyQt5]
from PyQt5.QtCore import QPoint, QRectF
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QApplication, QLabel, QWidget
# Custom Lib.: AnyScan UI — the band, the SVG image widget, the window and the style tokens
#   ../UI/Widgets, ../UI/Core, ../UI/Utilities/Style, ../Configuration/Core
from UI.Widgets import Funding_Row_Cls, Svg_Image_Cls
from UI.Core import AnyScan_Window_Cls
import UI.Utilities.Style as Style
from Configuration.Core import Load_Configuration, CONST_DEFAULT_CONFIG_FILE

"""
Description:
    The funding band at the foot of the window (the owner's decisions, 2026-10-14, 2026-10-15 and 2026-12-01): the logo
    row of the EDIH-DIGIMAT logolink (2026), the official White file unchanged and seen through a window on its three
    logos (the EDIH-DIGIMAT wordmark, the EU emblem, the Ministry of Industry and Trade's logo, in the logolink's order
    and spacing, no rule among them), centred on the purple, with the brand's pixel motif in the rest of the band, never
    within the EU emblem's protection area of the row. The logolink's funding text is not in the window's band; the
    README carries it, as text under its funding row. Measured on the built band, shown in the window at its default
    and minimum widths.
"""
# The logolink's funding text, word for word: the EU's disclaimer and the Ministry's co-financing.
#   Unit [string]
CONST_FUNDING_TEXT = ('Funded by the European Union. Views and opinions expressed are however those of the author(s) only '
                      'and do not necessarily reflect those of the European Union or the European Commission. Neither the '
                      'European Union nor the granting authority can be held responsible for them. The project is '
                      'co-financed by the Ministry of Industry and Trade of the Czech Republic.')
# The wording before the 2026 logolink, which no file carries any more: its "or European Commission".
#   Unit [string]
CONST_OLD_WORDING = 'European Union or European Commission'
# The official White logolink (EDIH-DIGIMAT_Logolink_2026_EN_V_White.svg), as delivered: its SHA-256 and its name
# in App/assets; and the three logos traced from PNGs that it replaced.
#   Unit [string], [string], [List<string>]
CONST_LOGOLINK_SHA256 = '59169b6cbc91a72ab0ca899f89978440e4574ad712f5543a7e69bbbaaf35cc59'
CONST_LOGOLINK = 'edih-digimat-logolink-2026-white.svg'
CONST_TRACED = ['edih-digimat-white.svg', 'partner-ministry-white.svg', 'funder-eu-white.svg']
# The logo row's marks, left to right, each by the columns of its ink in the file's units: the wordmark, the EU
# flag, the EU's words, the Ministry's logo. The scale the file is measured at, and the measurement's tolerance.
#   Unit [List<Tuple<string, float, float>>], [px per unit], [units]
CONST_MARKS = [('EDIH-DIGIMAT', 53.65, 282.20), ('EU flag', 306.85, 349.90),
               ('Funded by the European Union', 354.50, 440.65), ('Ministry', 465.95, 541.60)]
CONST_MEASURE_SCALE = 10
CONST_MEASURE_TOLERANCE = 0.15
# The station's maximised window width (None stands for the window's minimum width), and a band narrower than the
# window allows, where the motif's reach would run into the logos but for their clear space.
#   Unit [px]
CONST_DEFAULT = 1920
CONST_NARROW = 1100
CONST_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))


@pytest.fixture(scope='module')
def qt_app() -> QApplication:
    """A single offscreen QApplication for the module, with the bundled fonts."""
    app = QApplication.instance() or QApplication([])
    Style.Load_Fonts()
    return app


@pytest.fixture(scope='module', params=[CONST_DEFAULT, None, CONST_NARROW],
                ids=['default window', 'minimum window', 'narrow band'])
def shown(qt_app, request) -> tp.Tuple[tp.Optional[AnyScan_Window_Cls], Funding_Row_Cls]:
    """The main window, shown at the default or its minimum width, and its band; or the band alone, narrow."""
    if request.param == CONST_NARROW:
        band = Funding_Row_Cls()
        band.resize(CONST_NARROW, 90)
        band.show()
        for _ in range(10):
            QApplication.processEvents()
        yield None, band
        band.close()
        return
    configuration = dataclasses.replace(Load_Configuration(CONST_DEFAULT_CONFIG_FILE), Scale=None)
    window = AnyScan_Window_Cls(Configuration_Str=configuration)
    window.show()
    window.resize(request.param or window.minimumSizeHint().width(), 1000)
    for _ in range(30):
        QApplication.processEvents()
    yield window, window.findChild(Funding_Row_Cls)
    window.close()


def _Logos(band: Funding_Row_Cls) -> tp.List[tp.Tuple[int, int]]:
    """Each logo's left and right edge in the band, from left to right."""
    spans = [(w.mapTo(band, QPoint(0, 0)).x(), w.mapTo(band, QPoint(0, 0)).x() + w.width())
             for w in band.findChildren(Svg_Image_Cls)]
    return sorted(spans)


def _Pixels(band: Funding_Row_Cls) -> np.ndarray:
    """The band as drawn, RGB, in logical pixels (the tests run at DPR 1 here)."""
    image = band.grab().toImage().convertToFormat(QImage.Format_RGB32)
    pointer = image.constBits()
    pointer.setsize(image.byteCount())
    array = np.frombuffer(pointer, np.uint8).reshape(image.height(), image.bytesPerLine() // 4, 4)
    return array[:, :image.width(), 2::-1].astype(int)


def _Logolink_Ink() -> np.ndarray:
    """The whole logolink file as Qt draws it at CONST_MEASURE_SCALE px per unit: True where there is ink."""
    renderer = QSvgRenderer(os.path.join(Style.CONST_ASSETS, CONST_LOGOLINK))
    box = renderer.viewBoxF()
    size = (int(math.ceil(box.width() * CONST_MEASURE_SCALE)), int(math.ceil(box.height() * CONST_MEASURE_SCALE)))
    image = QImage(size[0], size[1], QImage.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, box.width() * CONST_MEASURE_SCALE, box.height() * CONST_MEASURE_SCALE))
    painter.end()
    pointer = image.constBits()
    pointer.setsize(image.byteCount())
    pixels = np.frombuffer(pointer, np.uint8).reshape(image.height(), image.bytesPerLine() // 4, 4)
    return pixels[:, :image.width(), 3] > 40


def test_the_band_carries_the_logolinks_logo_row_and_no_text(shown) -> None:
    """
    Description:
        The band holds exactly one image, the logolink's logo row at its height (the row's aspect its width), no rule
        and no text: the funding text is not in it.
    """

    _, band = shown
    logos = band.findChildren(Svg_Image_Cls)
    assert Funding_Row_Cls.LOGOS == [(CONST_LOGOLINK, 46)]
    assert Funding_Row_Cls.LOGO_ROW == (53.65, 27.30, 487.95, 29.30)
    assert [(logo.width(), logo.height()) for logo in logos] == [(int(math.ceil(46 * 487.95 / 29.30)), 46)]
    assert [w for w in band.findChildren(QWidget) if w.objectName() == 'hairline'] == [], 'a rule among the logos'
    assert [label for label in band.findChildren(QLabel) if label.text()] == []


def test_the_logo_row_is_the_logolinks_three_logos_whole_and_the_eu_emblem_the_tallest(qt_app) -> None:
    """
    Description:
        Measured on the file as Qt draws it: the band's window (LOGO_ROW) is the ink of the logolink's logo row, so it
        cuts no logo and shows nothing else (the funding text, outlined under the row, starts well below it); in
        the row lie the wordmark, the EU flag, the EU's words and the Ministry's logo, in that order, with nothing
        between them; and the EU flag is at least as tall as every other logo (the EU's visibility rules).
    """

    ink, scale, tolerance = _Logolink_Ink(), CONST_MEASURE_SCALE, CONST_MEASURE_TOLERANCE
    x, y, width, height = Funding_Row_Cls.LOGO_ROW
    top, bottom = int(round(y * scale)), int(round((y + height) * scale))
    rows = np.where(ink.any(axis=1))[0]
    # The row's ink starts and ends at the window's top and bottom, and the next ink below is the text, far under it.
    assert abs(rows[0] / scale - y) <= tolerance
    below = rows[rows >= bottom + 2]
    assert abs((rows[rows < bottom + 2][-1] + 1) / scale - (y + height)) <= tolerance
    assert below[0] / scale - (y + height) >= height / 2, 'the funding text reaches into the window'
    row = ink[top - 2:bottom + 2]
    columns = np.where(row.any(axis=0))[0]
    assert abs(columns[0] / scale - x) <= tolerance and abs((columns[-1] + 1) / scale - (x + width)) <= tolerance
    heights, taken = {}, np.zeros(row.shape[1], bool)
    for name, left, right in CONST_MARKS:
        part = row[:, int(round((left - tolerance) * scale)):int(round((right + tolerance) * scale))]
        inked = np.where(part.any(axis=1))[0]
        heights[name] = (inked[-1] - inked[0] + 1) / scale
        taken[int(round((left - tolerance) * scale)):int(round((right + tolerance) * scale))] = True
    assert not row[:, ~taken].any(), 'ink between the marks'
    assert [left for _, left, _ in CONST_MARKS] == sorted(left for _, left, _ in CONST_MARKS)
    assert abs(heights['EU flag'] - height) <= tolerance
    assert all(heights['EU flag'] >= value - tolerance for value in heights.values()), heights
    assert heights['EU flag'] > heights['EDIH-DIGIMAT'] + 5


def test_the_funding_text_is_kept_word_for_word_in_the_readme() -> None:
    """
    Description:
        The logolink's funding text, out of the window's band, is in the README word for word (across its line
        breaks), as text under the README's funding row, and the wording it replaced is nowhere in the README.
    """

    assert Funding_Row_Cls.DISCLAIMER == CONST_FUNDING_TEXT
    with open(os.path.join(CONST_ROOT, 'README.md'), 'r', encoding='utf-8') as handle:
        readme = ' '.join(handle.read().split())
    assert CONST_FUNDING_TEXT in readme
    assert CONST_OLD_WORDING not in readme and CONST_OLD_WORDING not in Funding_Row_Cls.DISCLAIMER


def test_the_logo_file_is_the_official_white_logolink_unchanged() -> None:
    """
    Description:
        The band's one logo file is the official White logolink byte for byte (its SHA-256 as delivered), its one
        colour white; the three logos traced from PNGs, which it replaced, are gone from the assets.
    """

    assert [name for name, _ in Funding_Row_Cls.LOGOS] == [CONST_LOGOLINK]
    with open(os.path.join(Style.CONST_ASSETS, CONST_LOGOLINK), 'rb') as handle:
        data = handle.read()
    assert hashlib.sha256(data).hexdigest() == CONST_LOGOLINK_SHA256, 'the logolink is not the delivered file'
    svg = data.decode('utf-8')
    assert re.findall(r'fill:\s*([^;]+);', svg) == ['#fff'] and ' fill="' not in svg and 'stroke' not in svg
    assert [name for name in CONST_TRACED if os.path.exists(os.path.join(Style.CONST_ASSETS, name))] == []


def test_the_logo_row_is_centred_and_the_band_is_as_tall_as_six_motif_cells(shown) -> None:
    """
    Description:
        The logo row is centred in the band (within a pixel); the band is six motif cells (90 px) at any width, the
        row centred in its height.
    """

    _, band = shown
    left, right = band.box.getContentsMargins()[0], band.box.getContentsMargins()[2]
    spans = _Logos(band)
    assert len(spans) == 1
    before, after = spans[0][0] - left, band.width() - right - spans[-1][1]
    assert abs(before - after) <= 1
    assert band.height() == Funding_Row_Cls.MOTIF_ROWS * Funding_Row_Cls.MOTIF_CELL == 90
    for logo in band.findChildren(Svg_Image_Cls):
        assert abs(logo.mapTo(band, QPoint(0, 0)).y() - (band.height() - logo.height()) / 2) <= 1
    assert Style.CONST_BAND_LINE.upper() == '#FFFFFF'


def test_the_motif_is_faint_squares_at_both_ends_clear_of_the_logo_row(shown) -> None:
    """
    Description:
        The band, as drawn, is the purple and the motif's squares everywhere but on its logo row: each square is
        a whole cell of the grid, white at the motif's low opacities, there are squares at both ends, and within
        CLEAR_SPACE of the row (the EU emblem's protection area) there is nothing but the purple and the logos.
    """

    _, band = shown
    drawn = _Pixels(band)
    purple = np.array([int(Style.CONST_BAND[i:i + 2], 16) for i in (1, 3, 5)])
    tints = [np.round(alpha * 255 + (1 - alpha) * purple) for alpha in Funding_Row_Cls.MOTIF_ALPHA]
    assert max(Funding_Row_Cls.MOTIF_ALPHA) <= 0.15
    spans = _Logos(band)
    # The EU emblem's protection area: half the flag's height, the flag as tall as the logo row.
    required = Funding_Row_Cls.LOGOS[0][1] / 2
    assert Funding_Row_Cls.CLEAR_SPACE >= required
    group = (int(spans[0][0] - required), int(spans[-1][1] + required))
    cell = Funding_Row_Cls.MOTIF_CELL
    outside = np.ones(drawn.shape[1], bool)
    outside[group[0]:group[1]] = False
    for x in np.where(outside)[0]:
        for y in range(drawn.shape[0]):
            pixel = drawn[y, x]
            is_tint = [np.abs(pixel - tint).max() <= 1 for tint in tints]
            assert np.abs(pixel - purple).max() <= 1 or any(is_tint), (x, y, pixel)
            if any(is_tint):
                # A square is a whole cell: the cell it is in is that tint throughout.
                cx = x if x < band.width() / 2 else band.width() - 1 - x
                left = x - cx % cell if x < band.width() / 2 else x + cx % cell - (cell - 1)
                block = drawn[y // cell * cell:(y // cell + 1) * cell, left:left + cell]
                assert (np.abs(block - pixel).max(axis=2) <= 1).all(), (x, y)
    # Within the clear space, every column that is not the logo row's is the bare purple.
    bare = [x for x in range(group[0], group[1]) if not any(a <= x < b for a, b in spans)]
    assert len(bare) >= 2 * required
    assert (np.abs(drawn[:, bare] - purple).max(axis=2) <= 1).all(), 'a square within the clear space'
    tinted = np.zeros(drawn.shape[1], bool)
    for tint in tints:
        tinted |= (np.abs(drawn - tint).max(axis=2) <= 1).any(axis=0)
    assert tinted[:group[0]].any() and tinted[group[1]:].any(), 'no squares at one end'
