"""Shape the marked terminals of Maple's lowercase mathematical script masters."""

from array import array
from math import atan, cos, pi, sin

from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates

from scripts.math_font.letters import read_path
from scripts.math_font.pen import stroke, stroke_plan

# First and last on-curve points of the native cap, followed by the horizontal
# reach and vertical drop of its new tip. Negative reach turns a baseline exit.
CAPS = {
    "p": [(3, 8, 114, 106)],
    "q": [(21, 25, -143, 95)],
}

# Short secondary strokes on bowls and the crossed z, in the script drawing grid.
ACCENTS = {
    "e": "M4 45 Q7 39 11 35",
    "z": "M17 33 L36 24",
}
ACCENT_PLANS = {
    letter: stroke_plan(read_path(path), 80) for letter, path in ACCENTS.items()
}


# On-curve points at the outside and inside of each bowl (or the bar of z).
STROKE_EDGES = {"e": (21, 41), "z": (20, 26)}


def rounded_turn(a, b, reach, drop, peak, slant):
    # Work perpendicular to the stem so the two offsets stay a pen diameter
    # apart all the way around the bend, including its semicircular terminal.
    tilt = atan(slant)
    normal = complex(cos(tilt), -sin(tilt))
    right = (a * normal.conjugate()).real
    left = (b * normal.conjugate()).real
    radius = (right - left) / 2
    bend = max(reach / 2, radius + max(18, 0.36 * radius))
    spring = peak - (bend + radius)
    origin = complex(
        (right - bend - radius - spring * normal.imag) / normal.real, spring
    )
    outline = []

    def point(p, on_curve):
        p = origin + normal * p
        outline.append((p.real, p.imag, on_curve))

    def direction(angle):
        return complex(cos(angle), sin(angle))

    def arc(center, r, start, angle):
        # Fixed subdivisions keep corresponding points at every weight.
        step = angle / 4
        for i in range(4):
            point(center + r * direction(start + (i + 0.5) * step) / cos(step / 2), 0)
            point(center + r * direction(start + (i + 1) * step), 1)

    end = direction(pi)
    tip = bend * end
    tip -= (
        1j * max(0, (origin + normal * tip).imag - (peak - drop + radius)) / normal.real
    )
    point(bend + radius, 1)
    arc(0, bend + radius, 0, pi)
    point(tip + radius * end, 1)
    arc(tip, radius, pi, pi)
    point((bend - radius) * end, 1)
    arc(0, bend - radius, pi, -pi)
    return outline


def fit_letter_cell(glyph, advance):
    # A quadratic stays within the hull of its control points. Fitting that
    # hull at each master also bounds every interpolated outline.
    coords = glyph.coordinates
    left, _, right, _ = coords.calcIntBounds()
    margin = 12
    if left >= margin and right <= advance - margin:
        return
    scale = min(1, (advance - 2 * margin) / (right - left))
    offset = (advance - scale * (right + left)) / 2
    for i in range(len(coords)):
        x, y = coords[i]
        coords[i] = (round(x * scale + offset), y)


def shape_cursive(glyph, letter):
    if letter not in CAPS and letter not in ACCENTS and letter != "o":
        return
    coords = list(glyph.coordinates)
    flags = list(glyph.flags)
    if letter == "o":
        # Replace p's descender with a continuous lower-left bowl. Points 11
        # and 20 are the left shoulder and the horizontal tangent at the base.
        x, y = coords[11]
        _, bottom_y = coords[20]
        coords[12:20] = [(x - 32, y - 180), (x - 65, bottom_y)]
        flags[12:20] = [1, 0]
        glyph.endPtsOfContours = [i - 6 for i in glyph.endPtsOfContours]
        letter = "p"  # Keep the original p entry, including its angle.
    for start, end, reach, drop in CAPS.get(letter, ()):
        sign = 1 if reach > 0 else -1
        a, b = (complex(*coords[i]) * sign for i in (start, end))
        peak = max(y * sign for _, y in coords[start : end + 1])
        slant = -0.12 if letter == "p" else 0.177
        outline = rounded_turn(a, b, abs(reach), drop, peak, slant)
        coords[start : end + 1] = [
            (round(sign * x), round(sign * y)) for x, y, _ in outline
        ]
        flags[start : end + 1] = [flag for _, _, flag in outline]
        added = len(outline) - (end - start + 1)
        glyph.endPtsOfContours = [
            i + added if i >= end else i for i in glyph.endPtsOfContours
        ]
    extra = None
    if letter in ACCENT_PLANS:
        outer, inner = STROKE_EDGES[letter]
        diameter = coords[outer][1] - coords[inner][1]
        # Maple italic winds its outer contours counterclockwise.
        pen = TTGlyphPen(None)
        stroke(ACCENT_PLANS[letter], diameter).draw(ReverseContourPen(pen), None)
        extra = pen.glyph()
    if extra is not None:
        glyph.endPtsOfContours.extend(len(coords) + i for i in extra.endPtsOfContours)
        glyph.numberOfContours += extra.numberOfContours
        coords.extend(extra.coordinates[i] for i in range(len(extra.coordinates)))
        flags.extend(flag & 1 for flag in extra.flags)
        flags[0] |= 0x40  # The added stroke intersects the original contour.
    glyph.coordinates = GlyphCoordinates(coords)
    glyph.flags = array("B", flags)
