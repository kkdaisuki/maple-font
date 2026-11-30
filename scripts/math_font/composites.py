"""Build text-derived symbols from the companion's variable glyphs."""

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import ROUND_XY_TO_GRID, UNSCALED_COMPONENT_OFFSET

from scripts.math_font.layout import AXIS, CELL

APL_LETTERS = {0x2373: 0x03B9, 0x2374: 0x03C1, 0x2375: 0x03C9, 0x237A: 0x03B1}
APL_UNDERBARS = {0x2376: 0x03B1, 0x2377: 0x03F5, 0x2378: 0x03B9, 0x2379: 0x03C9}
COMPOSED_SYMBOLS = (
    set(map(ord, "Ƶ⁇ℏ⑴⑵⨧⦞⧌⫡⩻⩼")) | APL_LETTERS.keys() | APL_UNDERBARS.keys()
)


def add_composed_symbols(font, order, cmap, extra, upright, accents):
    glyf = font["glyf"]

    def compose(char, *components):
        name = f"math{ord(char):04X}"
        pen = TTGlyphPen(glyf)
        for source, matrix in components:
            pen.addComponent(source, matrix)
        glyph = pen.glyph(componentFlags=ROUND_XY_TO_GRID | UNSCALED_COMPONENT_OFFSET)
        if name not in glyf:
            order.append(name)
        glyf[name] = glyph
        glyph.recalcBounds(glyf)
        font["hmtx"][name] = (CELL, glyph.xMin)
        font["gvar"].variations[name] = []
        extra[ord(char)] = name
        accents[name] = CELL // 2

    def centered(source, x, y, sx, sy):
        glyph = glyf[source]
        dx = round(x - sx * (glyph.xMax + glyph.xMin) / 2)
        dy = round(y - sy * (glyph.yMax + glyph.yMin) / 2)
        return source, (sx, 0, 0, sy, dx, dy)

    identity = (1, 0, 0, 1, 0, 0)
    minus = extra.get(0x2212) or cmap[0x2212]
    # Reflect crossing rules to match Maple's native contour winding.
    # Opposite windings erase the ink where a rule intersects a letter.
    compose(
        "Ƶ",
        centered(cmap[ord("Z")], CELL / 2, 365, 0.97, 1),
        centered(minus, CELL / 2, 365, 0.78, -1),
    )
    question = cmap[ord("?")]
    compose(
        "⁇",
        centered(question, 156, AXIS, 0.58, 0.58),
        centered(question, 444, AXIS, 0.58, 0.58),
    )
    for char, sign, sign_x, sign_y, size, text_x, text_y, text_size in (
        ("⦞", "∠", 300, 330, 0.94, 450, 288, 0.22),
        ("⧌", "∆", 300, 330, 0.88, 300, 230, 0.22),
        ("⫡", "⊥", 300, 330, 0.94, 450, 310, 0.28),
        ("⩻", "<", 300, 250, 0.88, 133, 525, 0.37),
        ("⩼", ">", 300, 250, 0.88, 467, 525, 0.37),
    ):
        letter = upright[ord("?" if char in "⩻⩼" else "S")]
        source = upright.get(ord(sign)) or extra.get(ord(sign)) or cmap[ord(sign)]
        compose(
            char,
            centered(source, sign_x, sign_y, size, size),
            centered(letter, text_x, text_y, text_size, text_size),
        )
    compose(
        "ℏ",
        (extra[ord("\N{MATHEMATICAL SCRIPT SMALL H}")], identity),
        centered(minus, 180, 582, 0.47, -0.69),
    )

    for code, base in APL_LETTERS.items():
        extra[code] = upright[base]
    for code, base in APL_UNDERBARS.items():
        source = upright[base]
        compose(chr(code), (source, identity), centered(minus, CELL / 2, -131, 1, 1))

    left, right = cmap[ord("(")], cmap[ord(")")]
    for char, digit in (("⑴", "1"), ("⑵", "2")):
        compose(
            char,
            centered(left, 116, AXIS, 0.46, 0.66),
            centered(upright[ord(digit)], CELL / 2, AXIS, 0.50, 0.50),
            centered(right, 483, AXIS, 0.46, 0.66),
        )

    plus = extra.get(ord("+")) or cmap[ord("+")]
    compose(
        "⨧",
        (plus, (0.81, 0, 0, 0.81, 8, 63)),
        (upright[ord("2")], (0.37, 0, 0, 0.37, 365, -76)),
    )
