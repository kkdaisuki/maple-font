"""Derive turned characters from the companion's variable glyphs."""

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import ROUND_XY_TO_GRID, UNSCALED_COMPONENT_OFFSET

from scripts.math_font.layout import AXIS

# The reversed L belongs to the same sans-serif set as the turned capitals.
TURNED_BASES = {
    "ǝ": "e",
    "Ʌ": "V",
    "ɒ": "\N{LATIN SMALL LETTER ALPHA}",
    "ɹ": "r",
    "ʌ": "v",
    "\u0312": ",",
    "ᵆ": "æ",
    "℩": "\N{GREEK SMALL LETTER IOTA}",
    "Ⅎ": "F",
    "⅁": "\N{MATHEMATICAL SANS-SERIF CAPITAL G}",
    "⅂": "\N{MATHEMATICAL SANS-SERIF CAPITAL L}",
    "⅃": "\N{MATHEMATICAL SANS-SERIF CAPITAL L}",
    "⅄": "\N{MATHEMATICAL SANS-SERIF CAPITAL Y}",
    "⅋": "&",
    "↊": "2",
    "↋": "3",
    "⌙": "¬",
    "⦢": "∠",
}


def add_turned_glyphs(font, order, cmap, extra, accents):
    glyf = font["glyf"]
    metrics = font["hmtx"]
    os2 = font.table("OS/2")

    def component(name, source, sx, sy, dx, dy, advance):
        pen = TTGlyphPen(glyf)
        pen.addComponent(source, (sx, 0, 0, sy, round(dx), round(dy)))
        glyph = pen.glyph(componentFlags=ROUND_XY_TO_GRID | UNSCALED_COMPONENT_OFFSET)
        if name not in glyf:
            order.append(name)
        glyf[name] = glyph
        glyph.recalcBounds(glyf)
        metrics[name] = (advance, glyph.xMin)
        font["gvar"].variations[name] = []

    def fit_half_turn(name, source, target, center_x, advance):
        original = glyf[source]
        scale = (target.yMax - target.yMin) / (original.yMax - original.yMin)
        dx = center_x + scale * (original.xMin + original.xMax) / 2
        dy = target.yMax + scale * original.yMin
        component(name, source, -scale, -scale, dx, dy, advance)

    for char, base in TURNED_BASES.items():
        code = ord(char)
        source = extra.get(ord(base)) or cmap[ord(base)]
        advance = metrics[source][0]
        name = cmap.get(code, f"math{code:04X}")
        # Preserve native half-turns and their weight-dependent optical offsets.
        if name in glyf and glyf[name].isComposite():
            parts = glyf[name].components
            if len(parts) == 1:
                ref, matrix = parts[0].getComponentInfo()
                if ref == source and matrix[:4] == (-1, 0, 0, -1):
                    continue
        if char == "\u0312":
            # Keep the mark centered at its native anchor in both case forms.
            for mark in (name, name + ".case"):
                target = glyf[mark]
                fit_half_turn(mark, source, target, (target.xMin + target.xMax) / 2, 0)
            continue
        if char == "ᵆ":
            fit_half_turn(name, source, glyf["n.superior"], advance / 2, advance)
        else:
            height = os2.sxHeight if base.islower() else os2.sCapHeight
            if char in "⌙⦢":
                height = 2 * AXIS
            if char == "ǝ":
                # The italic base shares its original drawing with U+0259.
                name = f"math{code:04X}"
            sy, dy = (1, 0) if char == "⅃" else (-1, height)
            component(name, source, -1, sy, advance, dy, advance)
        extra[code] = name
        accents[name] = advance // 2
