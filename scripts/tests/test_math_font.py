import json
import tempfile
import unicodedata
import unittest
from cmath import rect
from itertools import pairwise
from math import radians
from pathlib import Path
from string import ascii_lowercase
from typing import cast

import pathops
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.unicodedata import block

from scripts.font_ops.fonttools import load_font
from scripts.math_font.__main__ import BASE, ITALIC_BASE, SOURCE, build
from scripts.math_font.cursive import fit_letter_cell
from scripts.math_font.italic import (
    UPRIGHT_BOOK_FEATURES,
    freeze_book_forms,
    master_glyph,
)
from scripts.math_font.layout import (
    ROOT_BAR,
    SQRT_BEARING,
    SQRT_COMPACT_RADIUS,
    SQRT_FLOOR,
    SQRT_TURN_RADIUS,
)
from scripts.math_font.operators import (
    ARROW_SPINES,
    FALLBACKS,
    INTEGRAL_HEIGHTS,
    INTEGRAL_OPTICAL_HEIGHTS,
    INTEGRALS,
    TALL_OPERATORS,
    operator_drawings,
)
from scripts.math_font.pen import points
from scripts.math_font.turned import TURNED_BASES

WIDE_DISPLAY_OPERATORS = "⨀⨁⨂⨟⨠"


def ink_bounds(glyph):
    outline = pathops.Path()
    glyph.draw(outline.getPen())
    outline.simplify()
    return outline.bounds


class MathFontTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        output = Path(directory.name) / "math.ttf"
        build(output)
        cls.specimen = json.loads(output.with_suffix(".specimen.json").read_text())
        cls.font = load_font(output)
        cls.addClassCleanup(cls.font.close)
        cls.cmap = cls.font.getBestCmap() or {}
        italic_output = Path(directory.name) / "math-italic.ttf"
        build(italic_output, text_italic=True)
        cls.italic = load_font(italic_output)
        cls.addClassCleanup(cls.italic.close)

    def test_specimen_matches_built_font(self):
        report = self.specimen
        covered = {ord(c) for chars in report["blocks"].values() for c in chars}
        self.assertEqual(covered, set(self.cmap))
        self.assertEqual(set(report["characterNames"]), {chr(code) for code in covered})
        self.assertEqual(report["characterNames"]["∑"], "N-ARY SUMMATION")
        self.assertIn("∑", report["operators"])
        for small, large in (("⊎", "⨄"), ("⋈", "⨝")):
            self.assertNotEqual(self.cmap[ord(small)], self.cmap[ord(large)])
            self.assertNotIn(small, report["operators"])
            self.assertIn(large, report["operators"])
        self.assertIn("^", report["variants"]["horizontal"])
        self.assertTrue(report["variants"]["vertical"]["√"]["parts"])
        self.assertEqual(
            report["constants"]["RadicalRuleThickness"],
            {"default": ROOT_BAR, "limits": []},
        )

    def test_math_additions_exclude_arabic_blocks(self):
        for face, source in ((self.font, BASE), (self.italic, ITALIC_BASE)):
            with load_font(source) as base:
                added = set(face.getBestCmap() or {}) - set(base.getBestCmap() or {})
            self.assertFalse(
                any(block(chr(code)).startswith("Arabic") for code in added)
            )

    def test_accented_text_retains_native_weight_masters(self):
        for face, source, tags in (
            (self.font, BASE, UPRIGHT_BOOK_FEATURES),
            (self.italic, ITALIC_BASE, None),
        ):
            with load_font(source) as base:
                if tags is None:
                    freeze_book_forms(base)
                else:
                    freeze_book_forms(base, tags)
                actual_cmap = face.getBestCmap() or {}
                native_cmap = base.getBestCmap() or {}
                for code in actual_cmap.keys() - native_cmap.keys():
                    char = chr(code)
                    if unicodedata.category(char).startswith("L"):
                        self.assertFalse(
                            any(
                                unicodedata.category(part).startswith("M")
                                for part in unicodedata.normalize("NFD", char)
                            ),
                            f"U+{code:04X}",
                        )
                self.assertNotIn(0x01B5, actual_cmap)
                for weight in (100, 400, 625, 800):
                    actual = face.getGlyphSet(location={"wght": weight})
                    native = base.getGlyphSet(location={"wght": weight})
                    for char in "ẲỈĉçňťĥ":
                        with self.subTest(source=source.name, weight=weight, char=char):
                            outlines = []
                            for cmap, glyphs in (
                                (actual_cmap, actual),
                                (native_cmap, native),
                            ):
                                name = cmap[ord(char)]
                                pen = DecomposingRecordingPen(glyphs)
                                glyphs[name].draw(pen)
                                outlines.append(pen.value)
                            self.assertEqual(*outlines)

    def test_math_alphanumeric_coverage_and_advance(self):
        def varies(name):
            return bool(self.font["gvar"].variations[name]) or any(
                varies(component)
                for component in self.font["glyf"][name].getComponentNames(
                    self.font["glyf"]
                )
            )

        for code in range(0x1D400, 0x1D800):
            if unicodedata.name(chr(code), ""):
                name = self.cmap[code]
                self.assertEqual(self.font.table("hmtx")[name][0], 600)
                self.assertEqual(
                    varies(name), "BOLD" not in unicodedata.name(chr(code)), name
                )

    def test_fixed_bold_math_alphabets(self):
        upright = self.font.getGlyphSet(location={"wght": 700})
        italic = self.italic.getGlyphSet(location={"wght": 700})
        italic_cmap = self.italic.getBestCmap() or {}
        for bold, regular in (
            ("\N{MATHEMATICAL BOLD CAPITAL A}", "A"),
            ("\N{MATHEMATICAL BOLD DIGIT THREE}", "3"),
            ("\N{MATHEMATICAL BOLD SMALL ALPHA}", "\N{GREEK SMALL LETTER ALPHA}"),
            ("\N{MATHEMATICAL BOLD CAPITAL DIGAMMA}", "\N{GREEK LETTER DIGAMMA}"),
            (
                "\N{MATHEMATICAL BOLD ITALIC CAPITAL A}",
                "\N{MATHEMATICAL ITALIC CAPITAL A}",
            ),
            ("\N{MATHEMATICAL BOLD ITALIC SMALL H}", "h"),
            (
                "\N{MATHEMATICAL BOLD ITALIC SMALL ALPHA}",
                "\N{MATHEMATICAL ITALIC SMALL ALPHA}",
            ),
            ("\N{MATHEMATICAL BOLD SCRIPT CAPITAL B}", "\N{SCRIPT CAPITAL B}"),
            ("\N{MATHEMATICAL BOLD SCRIPT SMALL E}", "\N{SCRIPT SMALL E}"),
            ("\N{MATHEMATICAL BOLD FRAKTUR CAPITAL C}", "\N{BLACK-LETTER CAPITAL C}"),
            (
                "\N{MATHEMATICAL BOLD FRAKTUR SMALL I}",
                "\N{MATHEMATICAL FRAKTUR SMALL I}",
            ),
            ("\N{MATHEMATICAL SANS-SERIF BOLD CAPITAL A}", "A"),
            ("\N{MATHEMATICAL SANS-SERIF BOLD DIGIT THREE}", "3"),
            (
                "\N{MATHEMATICAL SANS-SERIF BOLD ITALIC CAPITAL ALPHA}",
                "\N{GREEK CAPITAL LETTER ALPHA}",
            ),
            ("\N{MATHEMATICAL SANS-SERIF BOLD ITALIC CAPITAL A}", "A"),
            (
                "\N{MATHEMATICAL SANS-SERIF BOLD ITALIC SMALL ALPHA}",
                "\N{GREEK SMALL LETTER ALPHA}",
            ),
        ):
            if regular == "h":
                expected = master_glyph(italic, italic_cmap[ord(regular)])
            else:
                expected = master_glyph(upright, self.cmap[ord(regular)])
            for face in (self.font, self.italic):
                cmap = face.getBestCmap() or {}
                for weight in (100, 400, 700, 800):
                    glyphs = face.getGlyphSet(location={"wght": weight})
                    actual = master_glyph(glyphs, cmap[ord(bold)])
                    with self.subTest(char=bold, weight=weight):
                        self.assertEqual(actual.coordinates, expected.coordinates)
                        self.assertEqual(actual.flags, expected.flags)
                        self.assertEqual(
                            actual.endPtsOfContours, expected.endPtsOfContours
                        )

    def test_strokes_interpolate_in_one_cell(self):
        for char in "\N{DOUBLE-STRUCK CAPITAL R}\N{MATHEMATICAL SCRIPT CAPITAL G}\N{MATHEMATICAL FRAKTUR SMALL G}√":
            name = self.cmap[ord(char)]
            widths = []
            for weight in (100, 400, 637, 800):
                glyphs = self.font.getGlyphSet(location={"wght": weight})
                pen = BoundsPen(glyphs)
                glyphs[name].draw(pen)
                self.assertIsNotNone(pen.bounds)
                if pen.bounds:
                    x_min, _, x_max, _ = pen.bounds
                    widths.append(x_max - x_min)
                self.assertEqual(glyphs[name].width, 600)
            self.assertTrue(all(b > a for a, b in pairwise(widths)))

    def test_operator_pen_and_cell_at_each_weight(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            for weight in (100, 400, 525, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                bounds = {}
                for char in ("⋅", "\N{MINUS SIGN}", "∇", "⨌", "⨁"):
                    pen = BoundsPen(glyphs)
                    glyphs[cmap[ord(char)]].draw(pen)
                    assert pen.bounds is not None
                    left, _, right, _ = bounds[char] = pen.bounds
                    with self.subTest(char=char, weight=weight):
                        self.assertGreaterEqual(left, 0)
                        self.assertLessEqual(right, 600)
                dot, minus = bounds["⋅"], bounds["\N{MINUS SIGN}"]
                self.assertAlmostEqual(dot[2] - dot[0], minus[3] - minus[1], delta=1)

    def test_all_operator_cells_include_the_control_points(self):
        codes = {
            int(code, 16)
            for code in json.loads((SOURCE / "operator-spines.json").read_text())
        }
        codes.update(map(ord, FALLBACKS))
        # Check native relatives as well as generated operators. Slanting
        # a dense relation can push the heavy master into the adjacent cell.
        inline_codes = {*range(0x2200, 0x2300), *range(0x27C0, 0x27F0)}
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            base = {cmap[code] for code in codes}
            wide = {cmap[ord(char)] for char in WIDE_DISPLAY_OPERATORS}
            advances = dict.fromkeys(base, 600)
            advances.update({cmap[code]: 600 for code in inline_codes})
            variants = face["MATH"].table.MathVariants
            for prefix in ("Horiz", "Vert"):
                coverage = getattr(variants, prefix + "GlyphCoverage").glyphs
                constructions = getattr(variants, prefix + "GlyphConstruction")
                for glyph, construction in zip(coverage, constructions, strict=True):
                    if glyph in base:
                        for cells, record in enumerate(
                            construction.MathGlyphVariantRecord[1:], 2
                        ):
                            advances[record.VariantGlyph] = (
                                cells * 600
                                if prefix == "Vert" and glyph in wide
                                else 1200
                            )
            # Text shaping selects the one-cell sign. The compact MATH sign
            # overlaps the native rule and is checked with the stretch variants.
            sqrt = cmap[ord("√")]
            advances[f"{sqrt}.text"] = advances.pop(sqrt)
            # Between masters each point interpolates inside the same cell.
            for weight in (100, 400, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                for name, advance in advances.items():
                    with self.subTest(name=name, weight=weight):
                        self.assertEqual(glyphs[name].width, advance)
                        left, _, right, _ = master_glyph(
                            glyphs, name
                        ).coordinates.calcIntBounds()
                        self.assertGreaterEqual(left, 0)
                        self.assertLessEqual(right, advance)

    def test_text_derived_symbols_reference_their_variable_originals(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            glyf = face["glyf"]
            for symbol, sources in (
                ("⁇", ("?", "?")),
                ("ℏ", ("\N{MATHEMATICAL SCRIPT SMALL H}", "\N{MINUS SIGN}")),
                ("⑴", ("(", "\N{MATHEMATICAL MONOSPACE DIGIT ONE}", ")")),
                ("⑵", ("(", "\N{MATHEMATICAL MONOSPACE DIGIT TWO}", ")")),
            ):
                with self.subTest(symbol=symbol):
                    parts = glyf[cmap[ord(symbol)]].components
                    self.assertEqual(
                        [part.glyphName for part in parts],
                        [cmap[ord(char)] for char in sources],
                    )
            for underbar, plain in (
                (0x2376, 0x237A),
                (0x2378, 0x2373),
                (0x2379, 0x2375),
            ):
                letter, line = glyf[cmap[underbar]].components
                self.assertEqual(letter.glyphName, cmap[plain])
                self.assertEqual(line.glyphName, cmap[0x2212])
            glyphs = face.getGlyphSet()
            _, bar = glyf[cmap[ord("ℏ")]].components
            self.assertEqual(bar.getComponentInfo()[1][1], 0)
            pen = PointInsidePen(glyphs, (165, 582))
            glyphs[cmap[ord("ℏ")]].draw(pen)
            self.assertTrue(pen.getResult())

    def test_turned_characters_reference_their_variable_originals(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            turned = {chr(c) for c in cmap if "TURNED" in unicodedata.name(chr(c), "")}
            self.assertEqual(turned | {"⅃"}, set(TURNED_BASES))
            glyf = face["glyf"]
            for char, base in TURNED_BASES.items():
                with self.subTest(char=char):
                    name = cmap[ord(char)]
                    (part,) = glyf[name].components
                    source, (sx, xy, yx, sy, _, _) = part.getComponentInfo()
                    self.assertEqual(source, cmap[ord(base)])
                    self.assertEqual((xy, yx), (0, 0))
                    self.assertEqual(sy, -sx if char == "⅃" else sx)
                    if char in ("ᵆ", "\u0312"):
                        self.assertTrue(-1 < sx < 0)
                    else:
                        self.assertEqual(sx, -1)
                    for weight in (100, 400, 525, 800):
                        glyphs = face.getGlyphSet(location={"wght": weight})
                        self.assertEqual(
                            glyphs[name].width, 0 if char == "\u0312" else 600
                        )

    def test_monospace_and_sans_share_upright_text(self):
        italic_cmap = self.italic.getBestCmap() or {}
        pairs = set()
        for code in range(0x1D400, 0x1D800):
            char = chr(code)
            style = unicodedata.name(char, "")
            if "BOLD" not in style and style.startswith(
                ("MATHEMATICAL MONOSPACE ", "MATHEMATICAL SANS-SERIF ")
            ):
                base = int(unicodedata.decomposition(char).split()[1], 16)
                self.assertEqual(self.cmap[code], self.cmap[base])
                pairs.add((self.cmap[base], italic_cmap[code]))
        for weight in (100, 400, 525, 800):
            upright = self.font.getGlyphSet(location={"wght": weight})
            italic = self.italic.getGlyphSet(location={"wght": weight})
            for base, name in pairs:
                expected = master_glyph(upright, base)
                actual = master_glyph(italic, name)
                with self.subTest(name=name, weight=weight):
                    self.assertEqual(italic[name].width, 600)
                    self.assertEqual(actual.endPtsOfContours, expected.endPtsOfContours)
                    self.assertEqual(actual.flags, expected.flags)
                    self.assertEqual(actual.coordinates, expected.coordinates)
                    left, _, right, _ = actual.coordinates.calcIntBounds()
                    self.assertGreaterEqual(left, 0)
                    self.assertLessEqual(right, 600)

    def test_compound_operator_strokes_and_digit(self):
        encoded, _ = operator_drawings(SOURCE)
        # Both corners of the open square coproduct and every edge of the
        # triangle are straight centerlines at each pen width.
        for char, counts in (("⨿", [3]), ("⨺", [3, 1])):
            paths, _ = encoded[char]
            self.assertEqual([len(path.segments) for path in paths], counts)
            self.assertTrue(all(len(s) == 2 for path in paths for s in path.segments))
        self.assertTrue(encoded["⨺"][0][0].closed)
        self.assertFalse(encoded["⨿"][0][0].closed)
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            plus, two = face["glyf"][cmap[0x2A27]].components
            self.assertEqual(plus.glyphName, cmap[ord("+")])
            self.assertEqual(two.glyphName, cmap[0x1D7F8])
            for w in (100, 400, 800):
                glyphs = face.getGlyphSet(location={"wght": w})
                for char, contours in (("⨢", 3), ("⨺", 3), ("⨻", 3), ("⨿", 1)):
                    with self.subTest(char=char, weight=w):
                        outline = pathops.Path()
                        glyphs[cmap[ord(char)]].draw(outline.getPen())
                        outline.simplify()
                        self.assertEqual(len(list(outline.contours)), contours)

    def test_traced_operator_geometry(self):
        variants = self.font["MATH"].table.MathVariants
        for char, count in (("∫", len(INTEGRAL_HEIGHTS)), ("⨀", 4)):
            name = self.cmap[ord(char)]
            index = variants.VertGlyphCoverage.glyphs.index(name)
            sizes = variants.VertGlyphConstruction[index].MathGlyphVariantRecord
            self.assertEqual(len(sizes), count)
            if char == "⨀":
                glyphs = self.font.getGlyphSet()
                for record in sizes:
                    left, bottom, right, top = ink_bounds(glyphs[record.VariantGlyph])
                    self.assertAlmostEqual(right - left, top - bottom, delta=12)
                    scale = 1 if record.VariantGlyph == name else 0.8
                    self.assertAlmostEqual(
                        top - bottom, scale * record.AdvanceMeasurement, delta=1
                    )
        # Check the hooks as well as the straight sides at maximum pen width.
        glyphs = self.font.getGlyphSet(location={"wght": 800})
        for char, count in (("∬", 2), ("∭", 3), ("⨌", 4)):
            index = variants.VertGlyphCoverage.glyphs.index(self.cmap[ord(char)])
            for record in variants.VertGlyphConstruction[index].MathGlyphVariantRecord:
                outline = pathops.Path()
                glyphs[record.VariantGlyph].draw(outline.getPen())
                stems = [contour for contour in outline.contours if contour.area]
                self.assertEqual(len(stems), count)
                for left, right in pairwise(stems):
                    self.assertFalse(
                        pathops.op(left, right, pathops.PathOp.INTERSECTION).area
                    )

    def test_integral_paths_around_poles(self):
        inline, display = operator_drawings(SOURCE)
        for char in "⨒⨓⨔⨕":
            for (plain,), (upper, lower, detour, pole) in zip(
                [inline["∫"][0], *display["∫"]],
                [inline[char][0], *display[char]],
                strict=True,
            ):
                with self.subTest(char=char):
                    self.assertFalse(pole.segments)
                    self.assertEqual(
                        upper.segments[:-1], plain.segments[: len(upper.segments) - 1]
                    )
                    self.assertEqual(
                        lower.segments[1:], plain.segments[-(len(lower.segments) - 1) :]
                    )
                    top, bottom = upper.segments[-1][-1], lower.start
                    self.assertAlmostEqual(abs(detour.start - top), 0)
                    self.assertAlmostEqual(
                        abs(detour.segments[1 if char == "⨕" else -1][-1] - bottom), 0
                    )
                    self.assertEqual(detour.closed, char == "⨕")
                    if char == "⨒":
                        (a, b), (_, c), (_, d) = detour.segments
                        self.assertEqual(
                            (a.imag, b.real, c.imag), (b.imag, c.real, d.imag)
                        )
                        self.assertGreater(b.real, pole.start.real)
                    else:
                        self.assertEqual(
                            len(detour.segments), {"⨓": 2, "⨔": 3, "⨕": 4}[char]
                        )
                        radii = [abs(s[0] - pole.start) for s in detour.segments]
                        self.assertAlmostEqual(min(radii), max(radii))
                        if char == "⨔":
                            self.assertGreater(pole.start.real, detour.start.real)

    def test_supplemental_relation_components(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            for char in "⦞⧌⫡":
                _, letter = face["glyf"][cmap[ord(char)]].components
                self.assertEqual(
                    letter.glyphName, cmap[ord("\N{MATHEMATICAL MONOSPACE CAPITAL S}")]
                )
            for weight in (100, 400, 525, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                for char, contours in (("⦹", 3), ("⧃", 4), ("⪁", 3), ("⫋", 2)):
                    with self.subTest(char=char, weight=weight):
                        outline = pathops.Path()
                        glyphs[cmap[ord(char)]].draw(outline.getPen())
                        outline.simplify()
                        self.assertEqual(len(list(outline.contours)), contours)

    def test_dense_relations_keep_their_parts_separate(self):
        components = {
            "≪": 2,
            "≫": 2,
            "⨠": 2,
            "⟪": 2,
            "⟫": 2,
            "⧚": 2,
            "⧛": 2,
            "⩈": 3,
            "⩉": 3,
            "⩓": 2,
            "⩔": 2,
            "⩰": 4,
            "⩶": 6,
            "⩸": 7,
        }
        variants = self.font["MATH"].table.MathVariants
        constructions = dict(
            zip(
                variants.VertGlyphCoverage.glyphs,
                variants.VertGlyphConstruction,
                strict=True,
            )
        )
        glyphs = self.font.getGlyphSet(location={"wght": 800})
        for char, count in components.items():
            name = self.cmap[ord(char)]
            construction = constructions.get(name)
            names = (
                [record.VariantGlyph for record in construction.MathGlyphVariantRecord]
                if construction is not None
                else [name]
            )
            for variant in names:
                with self.subTest(char=char, variant=variant):
                    outline = pathops.Path()
                    glyphs[variant].draw(outline.getPen())
                    outline.simplify()
                    self.assertEqual(len(list(outline.contours)), count)

    def test_filled_symbols_keep_dark_fields_and_white_dots(self):
        for weight in (100, 400, 525, 800):
            glyphs = self.font.getGlyphSet(location={"wght": weight})
            for char, x, ink in (
                ("⬟", 300, True),
                ("\N{BLACK RIGHT-POINTING PENTAGON}", 300, True),
                ("⚈", 200, True),
                ("⚈", 400, False),
                ("⚉", 210, False),
                ("⚉", 390, False),
            ):
                with self.subTest(char=char, weight=weight, x=x):
                    probe = PointInsidePen(glyphs, (x, 330))
                    glyphs[self.cmap[ord(char)]].draw(probe)
                    self.assertEqual(probe.getResult(), ink)

    def test_pictorial_outlines_are_fixed_at_regular_weight(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            regular = face.getGlyphSet(location={"wght": 400})
            for char in "🟌🟋🟍⚄◄❤⭐⏸":
                name = cmap[ord(char)]
                expected = DecomposingRecordingPen(regular)
                regular[name].draw(expected)
                for weight in (100, 525, 800):
                    with self.subTest(char=char, weight=weight):
                        glyphs = face.getGlyphSet(location={"wght": weight})
                        actual = DecomposingRecordingPen(glyphs)
                        glyphs[name].draw(actual)
                        self.assertEqual(actual.value, expected.value)
                        self.assertEqual(glyphs[name].width, regular[name].width)

    def test_geometric_symbols_keep_their_counters_and_marks(self):
        # A filled pinwheel has one counter per arm. A die has two frame
        # contours and a separate dot for each pip.
        counters = {
            0x1F7C3: 4,
            0x1F7CD: 7,
            0x1F7D4: 13,
            0x263C: 10,
            0x235F: 3,
            0x3030: 1,
        }
        counters.update({0x2680 + i: 3 + i for i in range(6)})
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            for weight in (100, 400, 525, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                for code, count in counters.items():
                    with self.subTest(code=hex(code), weight=weight):
                        path = pathops.Path()
                        glyphs[cmap[code]].draw(path.getPen())
                        path.simplify()
                        self.assertEqual(len(list(path.contours)), count)

    def test_remaining_integrals_use_the_plain_stem_at_each_size(self):
        inline, display = operator_drawings(SOURCE)
        counts = {"∬": 2, "∭": 3, "∯": 2, "∰": 3, "⨌": 4}
        for char in INTEGRALS:
            if char in "∫⨒⨓⨔⨕":
                continue
            for (plain,), drawing in zip(
                [inline["∫"][0], *display["∫"]],
                [inline[char][0], *display[char]],
                strict=True,
            ):
                with self.subTest(char=char):
                    if char in counts or char in "⨛⨜":
                        # Multiple stems may fit horizontally. Barred stems
                        # reserve vertical space. All Bézier controls follow
                        # the same one-dimensional affine map as the tips.
                        for body in drawing[: counts.get(char, 1)]:
                            first, last = plain.start, plain.segments[-1][-1]
                            span = body.segments[-1][-1] - body.start
                            sx = span.real / (last - first).real
                            sy = span.imag / (last - first).imag
                            self.assertEqual(
                                [len(s) for s in plain.segments],
                                [len(s) for s in body.segments],
                            )
                            for p, q in zip(
                                points([plain]), points([body]), strict=True
                            ):
                                delta = p - first
                                expected = body.start + complex(
                                    sx * delta.real, sy * delta.imag
                                )
                                self.assertAlmostEqual(abs(q - expected), 0)
                                if char in counts:
                                    self.assertEqual(q.imag, p.imag)
                                else:
                                    self.assertEqual(q.real, p.real)
                    else:
                        self.assertEqual(drawing[0], plain)
                    if char in "∮∯∰⨖":
                        self.assertTrue(drawing[-1].closed)
                    if char == "⨘":
                        self.assertEqual([len(p.segments) for p in drawing[1:]], [1, 1])

    def test_integral_arrow_flanks_meet_at_shaft_tip(self):
        inline, display = operator_drawings(SOURCE)
        for char in ARROW_SPINES:
            for drawing in (inline[char][0], *display[char]):
                shaft, head = drawing[-2:]
                with self.subTest(char=char):
                    (left, tip), (joint, right) = head.segments
                    self.assertEqual(tip, joint)
                    self.assertEqual(tip, shaft.segments[-1][-1])
                    self.assertNotEqual(((left - tip) / (right - tip)).imag, 0)

    def test_two_headed_arrows_use_the_same_strokes_in_four_directions(self):
        # Probe the shaft, both chevrons and their gap in each orientation.
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            for weight in (100, 400, 525, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                for char, direction in zip("↠↞↟↡", (1, -1, 1j, -1j), strict=True):
                    glyph = glyphs[cmap[ord(char)]]
                    for point, ink in (
                        (-210, True),
                        (169 + 68j, True),
                        (169 - 68j, True),
                        (17 + 68j, True),
                        (17 - 68j, True),
                        (93.5 + 68.5j, False),
                        (93.5 - 68.5j, False),
                    ):
                        pos = 300 + 330j + direction * point
                        probe = PointInsidePen(glyphs, (pos.real, pos.imag))
                        glyph.draw(probe)
                        with self.subTest(char=char, weight=weight, point=point):
                            self.assertEqual(probe.getResult(), ink)

    def test_arrowheads_keep_their_flanks_when_stretched(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            variants = face["MATH"].table.MathVariants
            for alias in "￩￪￫￬":
                plain = int(unicodedata.decomposition(alias).split()[1], 16)
                self.assertEqual(cmap[ord(alias)], cmap[plain])
            for alias, plain in (("🡐", "←"), ("🡒", "→")):
                self.assertEqual(cmap[ord(alias)], cmap[ord(plain)])
            for char, axis in (("￪", "Vert"), ("￫", "Horiz"), ("⃗", "Horiz")):
                glyph = cmap[ord(char)]
                index = getattr(variants, axis + "GlyphCoverage").glyphs.index(glyph)
                sizes = getattr(variants, axis + "GlyphConstruction")[index]
                self.assertGreater(len(sizes.MathGlyphVariantRecord), 1)
                for weight in (100, 400, 525, 800):
                    glyphs = face.getGlyphSet(location={"wght": weight})
                    base = None
                    for record in sizes.MathGlyphVariantRecord:
                        outline = master_glyph(glyphs, record.VariantGlyph)
                        # The head is a separate contour. Its long on-curve edges
                        # describe the flanks; the short curves round the joins.
                        start = outline.endPtsOfContours[-2] + 1
                        coords = cast(
                            "list[tuple[int, int]]", outline.coordinates[start:]
                        )
                        edges = [
                            (x2 - x1, y2 - y1)
                            for i, ((x1, y1), (x2, y2)) in enumerate(
                                pairwise(coords), start
                            )
                            if outline.flags[i] & outline.flags[i + 1] & 1
                            and min(abs(x2 - x1), abs(y2 - y1)) > 50
                        ]
                        with self.subTest(
                            char=char, weight=weight, size=record.VariantGlyph
                        ):
                            self.assertEqual(len(edges), 4)
                            if base is None:
                                base = edges
                            for (dx, dy), (bx, by) in zip(edges, base, strict=True):
                                self.assertAlmostEqual(dx, bx, delta=2)
                                self.assertAlmostEqual(dy, by, delta=2)

    def test_barred_arrows_harpoons_and_spacing_rules_stretch(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            variants = face["MATH"].table.MathVariants
            for axis, chars, extent in (
                ("Horiz", "↞↠↤↦↼↽⇀⇁⥊⥋⥎⥐⥒⥓⥖⥗⥚⥛⥞⥟_ˉ‾", 6500),
                ("Vert", "↟↡↥↧↾↿⇂⇃⥌⥍⥏⥑⥔⥕⥘⥙⥜⥝⥠⥡", 5200),
            ):
                coverage = getattr(variants, axis + "GlyphCoverage").glyphs
                constructions = getattr(variants, axis + "GlyphConstruction")
                for char in chars:
                    with self.subTest(char=char, face=face):
                        name = cmap[ord(char)]
                        records = constructions[
                            coverage.index(name)
                        ].MathGlyphVariantRecord
                        self.assertEqual(records[0].VariantGlyph, name)
                        self.assertEqual(face["hmtx"][name][0], 600)
                        # The vertical ink bounds include rounded pen endpoints.
                        self.assertAlmostEqual(
                            records[-1].AdvanceMeasurement, extent, delta=1
                        )
                        self.assertEqual(
                            face["hmtx"][records[-1].VariantGlyph][0],
                            extent if axis == "Horiz" else 600,
                        )

    def test_long_squiggle_arrows_extend_only_the_straight_shaft(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            glyphs = face.getGlyphSet(location={"wght": 800})
            variants = face["MATH"].table.MathVariants
            for char in "⟿⬳":
                name = cmap[ord(char)]
                index = variants.HorizGlyphCoverage.glyphs.index(name)
                records = variants.HorizGlyphConstruction[index].MathGlyphVariantRecord
                previous = None
                for record in records:
                    outline = master_glyph(glyphs, record.VariantGlyph)
                    coords = cast("list[tuple[int, int]]", outline.coordinates)
                    ends = set(outline.endPtsOfContours)
                    # Both edges of the horizontal rail grow. Every diagonal
                    # and every rounded join in the teeth and head is rigid.
                    vectors = [
                        (x2 - x1, y2 - y1)
                        for i, ((x1, y1), (x2, y2)) in enumerate(pairwise(coords))
                        if i not in ends and y1 != y2
                    ]
                    if previous is not None:
                        for a, b in zip(previous, vectors, strict=True):
                            self.assertAlmostEqual(a[0], b[0], delta=2)
                            self.assertAlmostEqual(a[1], b[1], delta=2)
                    previous = vectors
                    pen = BoundsPen(glyphs)
                    glyphs[record.VariantGlyph].draw(pen)
                    assert pen.bounds is not None
                    left, _, right, _ = pen.bounds
                    self.assertGreaterEqual(left, -1)
                    self.assertLessEqual(right, glyphs[record.VariantGlyph].width + 1)
                self.assertEqual(records[-1].AdvanceMeasurement, 6500)

    def test_horizontal_arrows_extend_without_changing_height(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            variants = face["MATH"].table.MathVariants
            for weight, half_pen in ((100, 15), (400, 32), (800, 46)):
                glyphs = face.getGlyphSet(location={"wght": weight})
                extender = glyphs[cmap[ord("⎯")]]
                pen = BoundsPen(glyphs)
                extender.draw(pen)
                self.assertEqual(extender.width, 600)
                self.assertEqual(pen.bounds, (0, 330 - half_pen, 600, 330 + half_pen))
            for char in "↔⇐⇒⇔⟵⟶⟷⟸⟹⟺⟻⟼⟽⟾⟿⬳":
                index = variants.HorizGlyphCoverage.glyphs.index(cmap[ord(char)])
                construction = variants.HorizGlyphConstruction[index]
                records = construction.MathGlyphVariantRecord
                self.assertEqual(
                    [record.AdvanceMeasurement for record in records[1:]],
                    [600, 900, 1350, 2000, 3000, 4500, 6500],
                )
                for weight in (100, 400, 800):
                    glyphs = face.getGlyphSet(location={"wght": weight})
                    bounds = []
                    for record in records:
                        pen = BoundsPen(glyphs)
                        glyphs[record.VariantGlyph].draw(pen)
                        assert pen.bounds is not None
                        bounds.append(pen.bounds)
                    with self.subTest(char=char, weight=weight, face=face):
                        self.assertGreater(bounds[-1][2] - bounds[-1][0], 6400)
                        for record, (left, bottom, right, top) in zip(
                            records[1:], bounds[1:], strict=True
                        ):
                            self.assertGreaterEqual(left, -1)
                            self.assertLessEqual(right, record.AdvanceMeasurement + 1)
                            self.assertAlmostEqual(bottom, bounds[0][1], delta=1)
                            self.assertAlmostEqual(top, bounds[0][3], delta=1)

    def test_integrals_align_at_every_optical_size(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            variants = face["MATH"].table.MathVariants
            constructions = dict(
                zip(
                    variants.VertGlyphCoverage.glyphs,
                    variants.VertGlyphConstruction,
                    strict=True,
                )
            )
            for weight in (100, 400, 525, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                for char in INTEGRALS:
                    sizes = constructions[cmap[ord(char)]].MathGlyphVariantRecord
                    for height, record in zip(INTEGRAL_HEIGHTS, sizes, strict=True):
                        bottom, top = ink_bounds(glyphs[record.VariantGlyph])[1::2]
                        diameter = 72 * (
                            0.47 + 0.53 * (weight - 100) / 300
                            if weight <= 400
                            else 1 + 0.45 * (weight - 400) / 400
                        )
                        half = height / 2
                        if height in INTEGRAL_OPTICAL_HEIGHTS:
                            half += (diameter - 72) / 2
                        if record.VariantGlyph != cmap[ord(char)]:
                            half *= 0.8
                        with self.subTest(char=char, weight=weight, height=height):
                            self.assertEqual(record.AdvanceMeasurement, height)
                            self.assertAlmostEqual(bottom, 330 - half, delta=2)
                            self.assertAlmostEqual(top, 330 + half, delta=2)

    def test_double_struck_and_weierstrass_heights(self):
        capital = "\N{DOUBLE-STRUCK CAPITAL H}"
        references = {
            "ℾ": capital,
            "ℿ": capital,
            "⅀": capital,
            "ℼ": "\N{MATHEMATICAL DOUBLE-STRUCK SMALL O}",
            "℘": "\N{MATHEMATICAL ITALIC SMALL P}",
            "\N{DOUBLE-STRUCK SMALL GAMMA}": "\N{MATHEMATICAL DOUBLE-STRUCK SMALL Y}",
        }
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            for weight in (100, 400, 637, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                for char, reference in references.items():
                    actual = BoundsPen(glyphs)
                    expected = BoundsPen(glyphs)
                    glyph = glyphs[cmap[ord(char)]]
                    glyph.draw(actual)
                    glyphs[cmap[ord(reference)]].draw(expected)
                    assert actual.bounds is not None and expected.bounds is not None
                    left, bottom, right, top = actual.bounds
                    with self.subTest(char=char, weight=weight):
                        self.assertEqual(glyph.width, 600)
                        self.assertGreaterEqual(left, 0)
                        self.assertLessEqual(right, 600)
                        self.assertAlmostEqual(top, expected.bounds[3], delta=1)
                        if char == "\N{DOUBLE-STRUCK SMALL GAMMA}":
                            self.assertLess(bottom, -150)
                        else:
                            self.assertAlmostEqual(bottom, expected.bounds[1], delta=1)

    def test_summation_terminals_and_double_struck_pen(self):
        encoded, display = operator_drawings(SOURCE)
        for char in "∑⅀⨊⨋":
            paths, width = encoded[char]
            self.assertEqual(width, 46 if char == "⅀" else 72)
            for drawing in (paths, *display[char]):
                # The sigma is the only open four-segment zigzag.
                (sigma,) = [
                    curve
                    for curve in drawing
                    if not curve.closed
                    and len(curve.segments) == 4
                    and all(len(seg) == 2 for seg in curve.segments)
                ]
                for a, b in (sigma.segments[0], sigma.segments[-1]):
                    self.assertEqual(a.imag, b.imag)
        for weight, diameter in ((100, 22), (400, 46), (800, 67)):
            glyphs = self.font.getGlyphSet(location={"wght": weight})
            sigma = glyphs[self.cmap[ord("⅀")]]
            ink = []
            for y in range(600, 740):
                pen = PointInsidePen(glyphs, (430, y))
                sigma.draw(pen)
                ink.append(pen.getResult())
            self.assertAlmostEqual(sum(ink), diameter, delta=1)

    def test_tall_operator_ink_fills_eighty_percent_of_its_layout_height(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            variants = face["MATH"].table.MathVariants
            masters = [face.getGlyphSet(location={"wght": w}) for w in (100, 400, 800)]
            for char in TALL_OPERATORS:
                index = variants.VertGlyphCoverage.glyphs.index(cmap[ord(char)])
                records = variants.VertGlyphConstruction[index].MathGlyphVariantRecord
                heights = [r.AdvanceMeasurement for r in records]
                with self.subTest(face=face, char=char):
                    self.assertEqual(heights, sorted(set(heights)))
                    self.assertIn(8000, heights)
                    self.assertEqual(heights[-1], 12000)
                    for glyphs in masters:
                        for record in records[2:]:
                            glyph = glyphs[record.VariantGlyph]
                            self.assertEqual(glyph.width, 1200)
                            bottom, top = ink_bounds(glyph)[1::2]
                            self.assertAlmostEqual(
                                top - bottom, record.AdvanceMeasurement * 0.8, delta=2
                            )
                            self.assertAlmostEqual((top + bottom) / 2, 330, delta=1)
                            bounds = BoundsPen(glyphs)
                            glyph.draw(bounds)
                            assert bounds.bounds is not None
                            layout_bottom, layout_top = bounds.bounds[1::2]
                            self.assertAlmostEqual(
                                layout_top - layout_bottom,
                                record.AdvanceMeasurement,
                                delta=2,
                            )

    def test_display_operator_widths(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            variants = face["MATH"].table.MathVariants
            for weight in (100, 400, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                cell = glyphs[cmap[ord(" ")]].width
                for char in "∑∏∐⅀∫∯⋂⨌⫿(√↑":
                    name = cmap[ord(char)]
                    index = variants.VertGlyphCoverage.glyphs.index(name)
                    sizes = variants.VertGlyphConstruction[index].MathGlyphVariantRecord
                    with self.subTest(char=char, weight=weight, face=face):
                        self.assertEqual(glyphs[name].width, cell)
                        if char == "√":
                            self.assertEqual(len(sizes), 1)
                        else:
                            self.assertGreater(len(sizes), 1)
                        for size in sizes[1:]:
                            glyph = glyphs[size.VariantGlyph]
                            self.assertEqual(
                                glyph.width, cell if char in "(√↑" else 2 * cell
                            )
                            if char == "∑":
                                pen = BoundsPen(glyphs)
                                glyph.draw(pen)
                                assert pen.bounds is not None
                                self.assertGreater(pen.bounds[2] - pen.bounds[0], cell)
                                self.assertAlmostEqual(
                                    (pen.bounds[0] + pen.bounds[2]) / 2, cell, delta=5
                                )

    def test_fixed_shape_display_operators_grow_by_cells(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            table = face["MATH"].table.MathVariants
            for char in WIDE_DISPLAY_OPERATORS:
                index = table.VertGlyphCoverage.glyphs.index(cmap[ord(char)])
                records = table.VertGlyphConstruction[index].MathGlyphVariantRecord
                with self.subTest(char=char, face=face):
                    heights = [r.AdvanceMeasurement for r in records]
                    self.assertEqual(heights, sorted(set(heights)))
                    for weight in (100, 400, 800):
                        glyphs = face.getGlyphSet(location={"wght": weight})
                        space = glyphs[cmap[ord(" ")]].width
                        shapes = [glyphs[r.VariantGlyph] for r in records]
                        self.assertEqual(
                            [g.width for g in shapes], [n * space for n in (1, 2, 3, 4)]
                        )
                        left, _, right, _ = ink_bounds(shapes[1])
                        for cells, shape in enumerate(shapes[2:], 3):
                            x_min, bottom, x_max, top = ink_bounds(shape)
                            self.assertGreater(x_max - x_min, right - left)
                            self.assertAlmostEqual(
                                (x_min + x_max) / 2, (left + right) * cells / 4, delta=2
                            )
                            self.assertAlmostEqual(
                                top - bottom, 0.8 * heights[cells - 1], delta=2
                            )

    def test_stretched_white_brackets_keep_two_rails(self):
        variants = self.font["MATH"].table.MathVariants
        glyphs = self.font.getGlyphSet(location={"wght": 800})
        for char in "⟦⟧":
            name = self.cmap[ord(char)]
            record = variants.VertGlyphConstruction[
                variants.VertGlyphCoverage.glyphs.index(name)
            ]
            names = [r.VariantGlyph for r in record.MathGlyphVariantRecord[1:]]
            names.extend(r.glyph for r in record.GlyphAssembly.PartRecords)
            for glyph_name in names:
                glyph = glyphs[glyph_name]
                bounds = BoundsPen(glyphs)
                glyph.draw(bounds)
                assert bounds.bounds is not None
                y = (bounds.bounds[1] + bounds.bounds[3]) / 2
                for x, ink in ((195, True), (260, False), (315, False), (380, True)):
                    probe = PointInsidePen(glyphs, (x if char == "⟦" else 600 - x, y))
                    glyph.draw(probe)
                    self.assertEqual(probe.getResult(), ink, glyph_name)

    def test_radical_assembly_and_wide_accents(self):
        variants = self.font["MATH"].table.MathVariants
        for char in "√∛∜{(":
            index = variants.VertGlyphCoverage.glyphs.index(self.cmap[ord(char)])
            record = variants.VertGlyphConstruction[index]
            if char == "√":
                self.assertEqual(len(record.MathGlyphVariantRecord), 1)
                # A shaper may look up stretch data after applying ccmp.
                text_name = self.cmap[ord(char)] + ".text"
                text_index = variants.VertGlyphCoverage.glyphs.index(text_name)
                text_record = variants.VertGlyphConstruction[text_index]
                self.assertEqual(text_record.GlyphAssembly, record.GlyphAssembly)
                self.assertEqual(
                    text_record.MathGlyphVariantRecord, record.MathGlyphVariantRecord
                )
                text = self.font["glyf"][text_name]
                self.assertEqual(text.yMax - text.yMin, 750)
            else:
                self.assertGreater(len(record.MathGlyphVariantRecord), 2)
            self.assertTrue(
                any(p.PartFlags & 1 for p in record.GlyphAssembly.PartRecords)
            )
        for code in (0x302, 0x303):
            name = self.cmap[code]
            self.assertEqual(self.font.table("hmtx")[name][0], 0)
            index = variants.HorizGlyphCoverage.glyphs.index(name)
            sizes = variants.HorizGlyphConstruction[index].MathGlyphVariantRecord
            self.assertGreater(sizes[-1].AdvanceMeasurement, 6000)

    def test_character_variants_removed_from_math_family(self):
        for font in (self.font, self.italic):
            tags = {r.FeatureTag for r in font["GSUB"].table.FeatureList.FeatureRecord}
            self.assertFalse(any(tag.startswith("cv") for tag in tags))
            self.assertTrue({"calt", "frac", "locl"} <= tags)

    def test_default_text_book_forms_and_native_c_bowl(self):
        for face, source, a_tag, g_tag, u_tag in (
            (self.font, BASE, "cv02", "cv05", "cv12"),
            (self.italic, ITALIC_BASE, "cv31", "cv38", "cv45"),
        ):
            with load_font(source) as base:
                for weight in (100, 400, 800):
                    glyphs = face.getGlyphSet(location={"wght": weight})
                    originals = base.getGlyphSet(location={"wght": weight})
                    for letter, tag in (("a", a_tag), ("g", g_tag), ("u", u_tag)):
                        for char, name in (
                            (letter, letter),
                            (letter + "\u0301", letter + "acute"),
                        ):
                            code = ord(unicodedata.normalize("NFC", char))
                            with self.subTest(source=source, weight=weight, char=char):
                                expected = master_glyph(originals, f"{name}.{tag}")
                                actual = master_glyph(
                                    glyphs, (face.getBestCmap() or {})[code]
                                )
                                self.assertEqual(
                                    actual.coordinates, expected.coordinates
                                )
                                self.assertEqual(
                                    actual.endPtsOfContours, expected.endPtsOfContours
                                )

                    original = master_glyph(originals, "c")
                    actual = master_glyph(glyphs, "c")
                    self.assertEqual(
                        actual.numberOfContours, original.numberOfContours + 2
                    )
                    # Decomposing the drawing may omit the redundant closing point.
                    end = min(original.endPtsOfContours[0], actual.endPtsOfContours[0])
                    # Only the lower terminal rises to clear its baseline serif.
                    last = 15 + int(face is self.italic)
                    self.assertEqual(actual.coordinates[:6], original.coordinates[:6])
                    self.assertEqual(
                        actual.coordinates[last : end + 1],
                        original.coordinates[last : end + 1],
                    )

    def test_text_c_has_round_caps_matching_the_bowl_weight(self):
        for face in (self.font, self.italic):
            shift = int(face is self.italic)
            for weight in (100, 250, 400, 637, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                glyph = master_glyph(glyphs, "c")
                coords = cast("list[tuple[int, int]]", glyph.coordinates[:])
                thickness = coords[36 + shift][1] - coords[23 + shift][1]
                axis_intercepts = []
                for start, end in pairwise(glyph.endPtsOfContours):
                    # Between the two straight sides are four quadratic arcs.
                    cap = [complex(*p) for p in coords[start + 2 : end]]
                    flags = glyph.flags[start + 2 : end]
                    center = (cap[0] + cap[-1]) / 2
                    axis_intercepts.append(center.real - 0.177 * shift * center.imag)
                    with self.subTest(italic=bool(shift), weight=weight, end=end):
                        self.assertEqual(list(flags), [1, 0] * 4 + [1])
                        if end == glyph.endPtsOfContours[-1]:
                            self.assertEqual(min(p.imag for p in cap), 0)
                            self.assertEqual(min(p.imag for p in cap[::2]), 0)
                        self.assertAlmostEqual(
                            abs(cap[-1] - cap[0]), thickness, delta=1.5
                        )
                        for point in cap[::2]:
                            self.assertAlmostEqual(
                                abs(point - center), thickness / 2, delta=1.5
                            )
                with self.subTest(italic=bool(shift), weight=weight):
                    self.assertAlmostEqual(
                        axis_intercepts[0], axis_intercepts[1], delta=1.5
                    )

    def test_source_fences_and_curved_alphabets(self):
        with load_font(BASE) as base:
            for char in "()[]{}<>":
                name = self.cmap[ord(char)]
                self.assertEqual(
                    base["glyf"][name].getCoordinates(base["glyf"])[0],
                    self.font["glyf"][name].getCoordinates(self.font["glyf"])[0],
                )
        for code in (0x1D4C1, 0x1D4F5, 0x1D504, 0x1D538, 0x1D6FC):
            glyph = self.font["glyf"][self.cmap[code]]
            self.assertTrue(any(not flag & 1 for flag in glyph.flags))

    def test_math_italic_equals_text_italic(self):
        text_cmap = self.italic.getBestCmap() or {}
        for weight in (100, 400, 525, 800):
            text = self.italic.getGlyphSet(location={"wght": weight})
            for face in (self.font, self.italic):
                math = face.getGlyphSet(location={"wght": weight})
                for code, name in (face.getBestCmap() or {}).items():
                    char = chr(code)
                    if code == 0x210E:
                        base = ord("h")
                    elif unicodedata.name(char, "").startswith("MATHEMATICAL ITALIC "):
                        base = int(unicodedata.decomposition(char).split()[1], 16)
                    else:
                        continue
                    original = text[text_cmap[base]]
                    expected = DecomposingRecordingPen(text)
                    original.draw(expected)
                    actual = DecomposingRecordingPen(math)
                    math[name].draw(actual)
                    with self.subTest(code=hex(code), weight=weight):
                        self.assertEqual(math[name].width, original.width)
                        self.assertEqual(actual.value, expected.value)

    def test_italic_and_script_use_distinct_maple_outlines(self):
        def outline(glyphs, name):
            pen = DecomposingRecordingPen(glyphs)
            glyphs[name].draw(pen)
            return pen.value

        with load_font(ITALIC_BASE) as source:
            for weight in (100, 400, 800):
                originals = source.getGlyphSet(location={"wght": weight})
                built = self.font.getGlyphSet(location={"wght": weight})
                text = self.italic.getGlyphSet(location={"wght": weight})
                for letter, glyph in (
                    ("k", "k.cv34"),
                    ("l", "l.cv35"),
                    ("f", "f.cv32"),
                    ("á", "aacute.cv31"),
                    ("u", "u.cv45"),
                ):
                    name = (self.italic.getBestCmap() or {})[ord(letter)]
                    self.assertEqual(outline(text, name), outline(originals, glyph))
                self.assertEqual(
                    outline(built, self.cmap[0x1D458]), outline(originals, "k.cv34")
                )

            edited = set("bdeopqrsvwz")
            for weight in (100, 400, 800):
                originals = source.getGlyphSet(location={"wght": weight})
                for i, letter in enumerate(ascii_lowercase):
                    code = {"e": 0x212F, "g": 0x210A, "o": 0x2134}.get(
                        letter, 0x1D4B6 + i
                    )
                    # The script masters are decomposed and rounded to font units.
                    recording = DecomposingRecordingPen(originals)
                    originals[letter].draw(recording)
                    pen = TTGlyphPen(None, outputImpliedClosingLine=True)
                    recording.replay(pen)
                    expected = DecomposingRecordingPen({})
                    source_glyph = pen.glyph()
                    fit_letter_cell(source_glyph, 600)
                    source_glyph.draw(expected, source["glyf"])
                    faces = []
                    for font in (self.font, self.italic):
                        glyphs = font.getGlyphSet(location={"wght": weight})
                        name = (font.getBestCmap() or {})[code]
                        faces.append(outline(glyphs, name))
                    with self.subTest(letter=letter, weight=weight):
                        self.assertEqual(faces[0], faces[1])
                        self.assertEqual(faces[0] != expected.value, letter in edited)

    def test_book_m_and_n_arches(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            for code, arches in (
                (ord("m"), 2),
                (ord("n"), 1),
                (0x1D48E, 2),
                (0x1D48F, 1),
            ):
                for weight in (100, 400, 800):
                    glyphs = face.getGlyphSet(location={"wght": weight})
                    pen = TTGlyphPen(None)
                    glyphs[cmap[code]].draw(pen)
                    glyph = pen.glyph()
                    # A separate left-hand entry would add another crown.
                    tops = sum(
                        glyph.coordinates[i][1] == 560 and flag & 1
                        for i, flag in enumerate(glyph.flags)
                    )
                    with self.subTest(code=hex(code), weight=weight):
                        self.assertEqual(tops, arches)

    def test_entry_serifs(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            for weight in (100, 400, 637, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                l_bounds = BoundsPen(glyphs)
                glyphs[cmap[ord("l")]].draw(l_bounds)
                assert l_bounds.bounds is not None
                ascender = l_bounds.bounds[3]
                for code, top in (
                    (ord("t"), ascender),
                    (ord("h"), 740),
                    (0x1D461, ascender),
                    (0x1D489, 740),
                    (0x1D495, ascender),
                ):
                    glyph = glyphs[cmap[code]]
                    pen = DecomposingRecordingPen(glyphs)
                    glyph.draw(pen)
                    # Like italic l, each entry has a horizontal upper edge.
                    with self.subTest(code=hex(code), weight=weight):
                        self.assertTrue(
                            any(
                                op == "lineTo"
                                and start[-1][1] == end[0][1] == top
                                and start[-1][0] - end[0][0] > 50
                                for (_, start), (op, end) in pairwise(pen.value)
                            )
                        )

    def test_handwritten_script_ink_heights(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            for weight in (100, 250, 400, 637, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                for code, name in cmap.items():
                    char = chr(code)
                    if "SCRIPT" not in unicodedata.name(char, "").split():
                        continue
                    mapping = unicodedata.decomposition(char).split()
                    if mapping[:1] != ["<font>"]:
                        continue
                    base = chr(int(mapping[1], 16))
                    if not (base.isupper() or base in "bdrsvw"):
                        continue
                    pen = BoundsPen(glyphs)
                    glyphs[name].draw(pen)
                    assert pen.bounds is not None
                    bottom, top = pen.bounds[1::2]
                    with self.subTest(code=hex(code), weight=weight):
                        self.assertAlmostEqual(
                            top, 740 if base.isupper() or base in "bd" else 560, delta=1
                        )
                        if base in "GJQY":
                            self.assertLess(bottom, -30)
                        else:
                            self.assertAlmostEqual(bottom, -10, delta=1)

    def test_hebrew_letterlike_symbols(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            names = [cmap[code] for code in range(0x2135, 0x2139)]
            self.assertEqual(len(set(names)), 4)
            for weight in (100, 250, 400, 637, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                for name in names:
                    with self.subTest(name=name, weight=weight):
                        pen = BoundsPen(glyphs)
                        glyphs[name].draw(pen)
                        assert pen.bounds is not None
                        left, bottom, right, top = pen.bounds
                        self.assertGreaterEqual(left, 12)
                        self.assertLessEqual(right, 588)
                        self.assertAlmostEqual(bottom, -10, delta=1)
                        self.assertAlmostEqual(top, 740, delta=1)
                        self.assertEqual(glyphs[name].width, 600)
                        self.assertTrue(face["gvar"].variations[name])

    def test_handwritten_script_and_fraktur_stem_diameters(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            for weight, regular in ((100, 50), (250, 72), (400, 90), (800, 125)):
                glyphs = face.getGlyphSet(location={"wght": weight})
                for char, expected in (
                    ("\N{MATHEMATICAL SCRIPT SMALL B}", regular),
                    ("\N{MATHEMATICAL BOLD SCRIPT SMALL B}", 114),
                    ("\N{MATHEMATICAL FRAKTUR SMALL B}", regular),
                    ("\N{MATHEMATICAL BOLD FRAKTUR SMALL B}", 116),
                ):
                    pen = DecomposingRecordingPen(glyphs)
                    glyphs[cmap[ord(char)]].draw(pen)
                    # At y=600 only the two straight sides of the ascender cross.
                    edges = []
                    for (_, prev), (op, end) in pairwise(pen.value):
                        if op != "lineTo":
                            continue
                        a, b = complex(*prev[-1]), complex(*end[0])
                        if min(a.imag, b.imag) < 600 < max(a.imag, b.imag):
                            edges.append((a, b))
                    with self.subTest(char=char, weight=weight):
                        self.assertEqual(len(edges), 2)
                        a, b = edges[0]
                        normal = 1j * (b - a) / abs(b - a)
                        diameter = abs(((edges[1][0] - a) * normal.conjugate()).real)
                        self.assertAlmostEqual(diameter, expected, delta=1.5)

    def test_script_and_fraktur_stay_inside_their_cells(self):
        for font in (self.font, self.italic):
            cmap = font.getBestCmap() or {}
            for weight in (100, 250, 400, 637, 800):
                glyphs = font.getGlyphSet(location={"wght": weight})
                for code, name in cmap.items():
                    style = unicodedata.name(chr(code), "")
                    if not any(
                        family in style
                        for family in ("SCRIPT", "FRAKTUR", "BLACK-LETTER")
                    ) or not unicodedata.decomposition(chr(code)).startswith("<font>"):
                        continue
                    glyph = glyphs[name]
                    pen = BoundsPen(glyphs)
                    glyph.draw(pen)
                    assert pen.bounds is not None
                    with self.subTest(code=hex(code), weight=weight):
                        self.assertEqual(glyph.width, 600)
                        self.assertGreaterEqual(pen.bounds[0], 12)
                        self.assertLessEqual(pen.bounds[2], 588)

    def test_double_struck_m_and_w_keep_open_channels(self):
        for face in (self.font, self.italic):
            cmap = face.getBestCmap() or {}
            glyphs = face.getGlyphSet(location={"wght": 800})
            for char, right_channel in (
                ("\N{MATHEMATICAL DOUBLE-STRUCK CAPITAL M}", 5),
                ("\N{MATHEMATICAL DOUBLE-STRUCK CAPITAL W}", 7),
            ):
                pen = DecomposingRecordingPen(glyphs)
                glyphs[cmap[ord(char)]].draw(pen)
                # A slice through the lower stems crosses both pairs of strokes.
                y = 175
                edges = []
                for (_, prev), (op, end) in pairwise(pen.value):
                    if op != "lineTo":
                        continue
                    x0, y0 = prev[-1]
                    x1, y1 = end[0]
                    if min(y0, y1) < y < max(y0, y1):
                        edges.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
                edges.sort()
                with self.subTest(char=char, face=face):
                    self.assertGreaterEqual(edges[2] - edges[1], 45)
                    self.assertGreaterEqual(
                        edges[right_channel + 1] - edges[right_channel], 45
                    )

    def test_fourth_root_degree_counter_at_heavy_weight(self):
        for font in (self.font, self.italic):
            glyphs = font.getGlyphSet(location={"wght": 800})
            cmap = font.getBestCmap() or {}
            glyph = glyphs[cmap[ord("∜")]]
            # The crossbar and upright frame an open triangle in the degree.
            for x, y, ink in ((135, 533, False), (135, 507, True), (160, 533, True)):
                probe = PointInsidePen(glyphs, (x, y))
                glyph.draw(probe)
                self.assertEqual(probe.getResult(), ink)

    def test_encoded_root_bodies_and_degrees(self):
        def contours(glyph):
            outline = pathops.Path()
            glyph.draw(outline.getPen())
            return list(outline.contours)

        for face in (self.font, self.italic):
            variants = face["MATH"].table.MathVariants
            for weight in (100, 400, 637, 800):
                glyphs = face.getGlyphSet(location={"wght": weight})
                (square,) = contours(glyphs[self.cmap[ord("√")] + ".text"])
                for char in "∛∜":
                    name = self.cmap[ord(char)]
                    body, *degree = contours(glyphs[name])
                    self.assertEqual(body, square)
                    self.assertTrue(degree)
                    record = variants.VertGlyphConstruction[
                        variants.VertGlyphCoverage.glyphs.index(name)
                    ]
                    names = [r.VariantGlyph for r in record.MathGlyphVariantRecord]
                    bottom, extender, top = record.GlyphAssembly.PartRecords
                    for glyph_name in [*names, bottom.glyph]:
                        with self.subTest(char=char, glyph=glyph_name, weight=weight):
                            body, *marks = contours(glyphs[glyph_name])
                            self.assertEqual(len(marks), len(degree))
                            for mark in marks:
                                self.assertEqual(
                                    pathops.op(
                                        body, mark, pathops.PathOp.INTERSECTION
                                    ).area,
                                    0,
                                )
                    for part in (extender, top):
                        self.assertEqual(len(contours(glyphs[part.glyph])), 1)

    def test_square_root_lower_turn_and_tail(self):
        for face in (self.font, self.italic):
            for weight, half in ((100, 24), (400, 32), (800, 40)):
                glyphs = face.getGlyphSet(location={"wght": weight})
                glyph = glyphs[self.cmap[ord("√")] + ".bottom"]
                outline = pathops.Path()
                glyph.draw(outline.getPen())
                radius = 50
                center = complex(432 - radius, SQRT_FLOOR + half + radius)
                for degrees in (-139, -125, -105, -90, -60, -45, -20, -5):
                    for distance, ink in (
                        (radius - half - 2, False),
                        (radius - half + 2, True),
                        (radius + half - 2, True),
                        (radius + half + 2, False),
                    ):
                        point = center + rect(distance, radians(degrees))
                        self.assertEqual(
                            outline.contains((point.real, point.imag)), ink
                        )
                pen = DecomposingRecordingPen(glyphs)
                glyph.draw(pen)
                start, flat_end = (complex(*points[0]) for _, points in pen.value[:2])
                self.assertEqual(pen.value[1][0], "lineTo")
                self.assertEqual(flat_end - start, 48)
                # The entry blends into a long diagonal before the lower turn.
                for (_, prev), (op, end) in pairwise(pen.value[1:]):
                    if op == "lineTo":
                        direction = complex(*end[0]) - complex(*prev[-1])
                        break
                else:
                    self.fail("Missing straight diagonal after the horizontal entry")
                self.assertGreater(abs(direction), 280)
                self.assertLess(
                    abs(direction / abs(direction) - rect(1, radians(-50))), 0.02
                )

    def test_radical_heights_on_variable_axis(self):
        def check_round_contact(glyphs, glyph, thickness, shoulder_x):
            pen = DecomposingRecordingPen(glyphs)
            glyph.draw(pen)
            segments = [
                tuple(complex(*p) for p in (prev[-1], *end))
                for (_, prev), (op, end) in pairwise(pen.value)
                if op in ("lineTo", "qCurveTo")
            ]
            top_y = max(b.imag for *_, b in segments)
            outer_end = next(
                i
                for i, s in enumerate(segments)
                if len(s) == 3 and s[-1] == complex(shoulder_x, top_y)
            )
            inner_start = next(
                i
                for i, s in enumerate(segments)
                if len(s) == 3 and s[0] == complex(shoulder_x, top_y - rule.Value)
            )
            outer = segments[outer_end - 1 : outer_end + 1]
            inner = segments[inner_start : inner_start + 2]
            left, right = outer_end - 2, inner_start + 2
            shoulder = outer[-1][-1]
            self.assertEqual(shoulder.real, shoulder_x)
            self.assertEqual(inner[0][0].real, shoulder.real)

            def check_tangent(incoming, outgoing):
                cosine = (incoming.conjugate() * outgoing).real / (
                    abs(incoming) * abs(outgoing)
                )
                self.assertGreater(cosine, 0.995)

            check_tangent(
                segments[left][-1] - segments[left][0], outer[0][1] - outer[0][0]
            )
            check_tangent(
                inner[-1][-1] - inner[-1][1], segments[right][-1] - segments[right][0]
            )
            check_tangent(1, shoulder - outer[-1][1])
            check_tangent(-1, inner[0][1] - inner[0][0])
            # The inner arc transitions from the varying shaft to the fixed bar.
            radius = shoulder.real - outer[0][0].real
            center = shoulder - 1j * radius
            self.assertAlmostEqual(shoulder.imag - inner[0][0].imag, rule.Value)
            for arc, rx, ry in (
                (outer, radius, radius),
                (inner, radius - thickness, radius - rule.Value),
            ):
                for a, control, b in arc:
                    for point in (a, (a + 2 * control + b) / 4, b):
                        offset = point - center
                        self.assertAlmostEqual(
                            abs(complex(offset.real, offset.imag * rx / ry)),
                            rx,
                            delta=2,
                        )

        def check_vertical(glyphs, glyph, stem_x):
            pen = DecomposingRecordingPen(glyphs)
            glyph.draw(pen)
            stems = []
            for (_, prev), (op, end) in pairwise(pen.value):
                if op == "lineTo":
                    a, b = complex(*prev[-1]), complex(*end[0])
                    if (
                        a.real == b.real
                        and abs(a.real - stem_x) <= 40
                        and abs(b.imag - a.imag) > 10
                    ):
                        stems.append(a.real)
            self.assertEqual(len(set(stems)), 2)
            self.assertAlmostEqual(sum(set(stems)) / 2, stem_x, delta=1)

        variants = self.font["MATH"].table.MathVariants
        rule = self.font["MATH"].table.MathConstants.RadicalRuleThickness
        self.assertEqual(rule.Value, ROOT_BAR)
        self.assertIsNone(rule.DeviceTable)
        for char in "√∛∜":
            record = variants.VertGlyphConstruction[
                variants.VertGlyphCoverage.glyphs.index(self.cmap[ord(char)])
            ]
            heights = [
                variant.AdvanceMeasurement for variant in record.MathGlyphVariantRecord
            ]
            if char == "√":
                self.assertEqual(heights, [440])
            else:
                self.assertEqual(len(heights), 20)
            for shorter, taller in pairwise(heights):
                self.assertGreater(taller, shorter)
                self.assertLessEqual(taller - shorter, 125)
            bottom, extender, top = record.GlyphAssembly.PartRecords
            end_height = bottom.FullAdvance + top.FullAdvance
            overlap = min(
                bottom.EndConnectorLength,
                extender.StartConnectorLength,
                extender.EndConnectorLength,
                top.StartConnectorLength,
            )
            self.assertLessEqual(
                end_height - overlap - SQRT_FLOOR,
                800 if char == "√" else heights[-1],
            )
            self.assertLessEqual(
                end_height + extender.FullAdvance - 2 * overlap,
                end_height - variants.MinConnectorOverlap,
            )
            for weight in (100, 300, 400, 637, 700, 800):
                glyphs = self.font.getGlyphSet(location={"wght": weight})
                thickness = (
                    64 + 16 * self.font.normalizeLocation({"wght": weight})["wght"]
                )
                if weight in (100, 400, 800):
                    self.assertEqual(thickness, {100: 48, 400: 64, 800: 80}[weight])
                space_width = glyphs[self.cmap[ord(" ")]].width
                for size in record.MathGlyphVariantRecord:
                    pen = BoundsPen(glyphs)
                    glyphs[size.VariantGlyph].draw(pen)
                    assert pen.bounds is not None
                    self.assertEqual(
                        pen.bounds[3] - pen.bounds[1], size.AdvanceMeasurement
                    )
                    if size.VariantGlyph != self.cmap[ord(char)]:
                        self.assertEqual(
                            pen.bounds[3], self.font.table("head").unitsPerEm
                        )
                    glyph = glyphs[size.VariantGlyph]
                    self.assertEqual(glyph.width, space_width)
                    self.assertGreaterEqual(pen.bounds[0], 0)
                    tip = glyph.width + (rule.Value // 2 if char == "√" else 0)
                    self.assertEqual(pen.bounds[2], tip)
                    check_round_contact(glyphs, glyph, thickness, tip)
                    radius = SQRT_COMPACT_RADIUS if char == "√" else SQRT_TURN_RADIUS
                    check_vertical(glyphs, glyph, tip - radius)
                    for offset, ink in ((-64, False), (-8, True), (8, False)):
                        probe = PointInsidePen(
                            glyphs, (tip + offset, pen.bounds[3] - 1)
                        )
                        glyph.draw(probe)
                        self.assertEqual(probe.getResult(), ink)
                stem_x = space_width + SQRT_BEARING - SQRT_TURN_RADIUS
                for part in record.GlyphAssembly.PartRecords:
                    pen = BoundsPen(glyphs)
                    self.assertEqual(glyphs[part.glyph].width, space_width)
                    glyphs[part.glyph].draw(pen)
                    assert pen.bounds is not None
                    self.assertGreaterEqual(pen.bounds[0], 0)
                    self.assertLessEqual(pen.bounds[2], space_width + SQRT_BEARING)
                    self.assertEqual(pen.bounds[3], part.FullAdvance)
                    if not part.EndConnectorLength:
                        self.assertEqual(pen.bounds[2], space_width + SQRT_BEARING)
                        x = pen.bounds[2] - 1
                        check_round_contact(
                            glyphs, glyphs[part.glyph], thickness, pen.bounds[2]
                        )
                        for depth, ink in (
                            (1, True),
                            (rule.Value - 1, True),
                            (rule.Value + 1, False),
                        ):
                            probe = PointInsidePen(
                                glyphs, (x, part.FullAdvance - depth)
                            )
                            glyphs[part.glyph].draw(probe)
                            self.assertEqual(probe.getResult(), ink)
                    self.assertAlmostEqual(
                        pen.bounds[1],
                        0 if part.StartConnectorLength else SQRT_FLOOR,
                        delta=1,
                    )
                    if part.PartFlags & 1:
                        self.assertAlmostEqual(
                            pen.bounds[0], stem_x - thickness / 2, delta=1
                        )
                        self.assertAlmostEqual(
                            pen.bounds[2], stem_x + thickness / 2, delta=1
                        )
                    if not part.StartConnectorLength:
                        check_vertical(glyphs, glyphs[part.glyph], stem_x)
                    for length, origin, direction in (
                        (part.StartConnectorLength, 0, 1),
                        (part.EndConnectorLength, part.FullAdvance, -1),
                    ):
                        if not length:
                            continue
                        for distance in (2, length - 2):
                            y = origin + direction * distance
                            for side in (-1, 1):
                                for offset, ink in ((-2, True), (2, False)):
                                    x = stem_x + side * (thickness / 2 + offset)
                                    probe = PointInsidePen(glyphs, (x, y))
                                    glyphs[part.glyph].draw(probe)
                                    self.assertEqual(probe.getResult(), ink)
