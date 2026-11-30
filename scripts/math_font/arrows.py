"""Build shaft extenders and stretch authored arrow centerlines."""

from itertools import pairwise
from operator import attrgetter

from fontTools.pens.ttGlyphPen import TTGlyphPen

from scripts.math_font.layout import AXIS, CELL
from scripts.math_font.pen import Curve, points, transform

HORIZONTAL_ARROWS = frozenset("↔↞↠↤↦↼↽⇀⇁⇐⇒⇔⥊⥋⥎⥐⥒⥓⥖⥗⥚⥛⥞⥟⟵⟶⟷⟸⟹⟺⟻⟼⟽⟾⟿⬳")
VERTICAL_ARROWS = frozenset("↟↡↥↧↾↿⇂⇃⥌⥍⥏⥑⥔⥕⥘⥙⥜⥝⥠⥡")
SANS_SERIF_ARROW_BASES = dict(zip("🡐🡑🡒🡓🡔🡕🡖🡗🡘🡙", "←↑→↓↖↗↘↙↔↕", strict=True))
ITALIC_ARROW_DINGBATS = "➔➜➝➞➤"


def arrow_extender(diameter):
    # Match the arrow shaft and use square ends so neighboring repeats meet.
    bottom = AXIS - round(diameter / 2)
    top = AXIS + round(diameter / 2)
    pen = TTGlyphPen(None)
    pen.moveTo((0, bottom))
    pen.lineTo((0, top))
    pen.lineTo((CELL, top))
    pen.lineTo((CELL, bottom))
    pen.closePath()
    return pen.glyph()


def stretch_arrow(paths, extent, horizontal, width, low, high):
    """Extend the axial rails and translate each head to the end it follows."""
    along = attrgetter("real" if horizontal else "imag")
    across = attrgetter("imag" if horizontal else "real")
    axis = 1 if horizontal else 1j
    start = width / 2 if horizontal else AXIS - extent / 2 + width / 2
    end = start + extent - width
    # Cut the longest straight rail. A squiggle can occupy most of the cell
    # and must travel intact with its tail as the straight section grows.
    rails = []
    for path in paths:
        segments = path.segments if isinstance(path, Curve) else pairwise(path)
        for segment in segments:
            if len(segment) == 2:
                a, b = segment
                if across(a) == across(b) and along(a) != along(b):
                    rails.append(sorted((along(a), along(b))))
    left, right = max(rails, key=lambda pair: pair[1] - pair[0])
    cut = (left + right) / 2

    def offset(value):
        return axis * (start - low if value < cut else end - high)

    result = []
    for path in paths:
        segments = path.segments if isinstance(path, Curve) else pairwise(path)
        crosses_cut = any(
            len(segment) == 2
            and across(segment[0]) == across(segment[1])
            and min(map(along, segment)) < cut < max(map(along, segment))
            for segment in segments
        )
        if crosses_cut:
            result.extend(transform([path], lambda p: p + offset(along(p))))
        else:
            coords = list(points([path]))
            center = (min(map(along, coords)) + max(map(along, coords))) / 2
            shift = offset(center)
            result.extend(transform([path], lambda p, shift=shift: p + shift))
    return result
