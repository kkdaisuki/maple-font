"""Fit reference stroke centerlines to Maple's inline and display cells."""

import json
from math import sqrt

from fontTools.misc.bezierTools import splitCubic, splitLine

from scripts.math_font.layout import AXIS, CELL
from scripts.math_font.letters import DOUBLE_STRUCK_WIDTH, read_path, read_symbols
from scripts.math_font.pen import (
    Curve,
    path_bounds,
    points,
    traced_curve,
    transform,
    unit,
)

# These operators have no glyph in GFS Neohellenic Math 1.02.
FALLBACKS = {
    "⅀": "M52 69 H8 L32 37 L8 4 H52 M20 69 L44 37 L20 4",
    "⨟": "M40 52 A10 10 0 1 1 20 52 A10 10 0 1 1 40 52 Z M40 21 A10 10 0 1 1 20 21 A10 10 0 1 1 40 21 Z M40 21 Q42 4 24 -3",
}
PEN_WIDTH = 72
DISPLAY_INK_SCALE = 0.8


TALL_HEIGHTS = (5200, 6500, 8000, 10000, 12000)
TALL_OPERATOR_HEIGHTS = (1600, 2100, 2800, 3800, *TALL_HEIGHTS)
TALL_OPERATORS = "⅀∏∐∑⋀⋁⋂⋃⨃⨄⨅⨆⨇⨈⨉⨊⨝⨞⫼⫿"  # noqa: RUF001
# Keep the integral family's original optical steps before the tall sizes.
INTEGRAL_OPTICAL_HEIGHTS = (900, 2040, 2840, 3400, 4080, 4290)
INTEGRAL_HEIGHTS = (*INTEGRAL_OPTICAL_HEIGHTS, *TALL_HEIGHTS)
INTEGRALS = "∫∬∭∮∯∰∱∲∳⨋⨌⨍⨎⨏⨐⨑⨒⨓⨔⨕⨖⨗⨘⨙⨚⨛⨜"

# Keep the GFS joint and terminal positions, with level, open-ended bars.
SUMMATIONS = {
    "summation": "M731 -40 H110 L548 -445 L110 -888 H774",
    "summation.v1": "M1031 -44 H155 L819 -643 L145 -1253 H1124",
}

# The nearly parallel arms must still read as two chevrons at weight 800.
DOUBLE_CHEVRON = "M280 130 L74 0 L280 -130 M526 130 L320 0 L526 -130"


# Centered inline spines, in font units. A move alone is a round pen dot.
UNION = "M-232 296 V-64 A232 232 0 0 1 232 -64 V296"
LARGE_SPINES = {
    "⨃": UNION + " M0 0",
    "⨄": UNION + " M-116 0 H116 M0 -116 V116",
    "⨅": "M-232 -296 V296 H232 V-296",
    "⨆": "M-232 296 V-296 H232 V296",
    "⨇": "M-232 -234 L-64 234 L104 -234 M-104 -234 L64 234 L232 -234",
    "⨈": "M-232 234 L-64 -234 L104 234 M-104 234 L64 -234 L232 234",
    "⨉": "M-232 240 L232 -240 M-232 -240 L232 240",
    "⨊": "M213 268 H-213 L16 0 L-213 -268 H213",
    "⫼": "M-155 355 V-355 M0 355 V-355 M155 355 V-355",
    "⫿": "M-104 475 H104 V-475 H-104 Z",
}

# Decorations in font units, anchored where the plain stem crosses the math axis.
STEM_MARKS = {
    "⨋": "M170 222 H-172 L85 0 L-172 -222 H170",
    "⨍": "M-136 0 H136",
    "⨎": "M-136 79 H136 M-136 -79 H136",
    "⨏": "M-130 -72 L130 72",
    "⨐": "M123 121 A173 173 0 1 1 123 -121",
    "⨖": "M-146 146 H146 V-146 H-146 Z",
    "⨘": "M-137 -137 L137 137 M-137 137 L137 -137",
    "⨙": "M-148 -158 V10 A148 148 0 0 0 148 10 V-158",
    "⨚": "M-148 158 V-10 A148 148 0 0 1 148 -10 V158",
}
ARROW_SPINES = {
    "∱": "M-208 -46 A211 211 0 0 0 200 0",
    "∲": "M-90 -175 A198 198 0 1 0 138 -138",
    "∳": "M-62 187 A198 198 0 1 1 168 100",
    "⨑": "M-199 85 A207 207 0 0 1 199 85",
    "⨗": "M116 -134 C244 -112 244 85 112 85 H-196",
}
POLE_RADII = {"⨒": 156, "⨓": 160, "⨔": 120, "⨕": 160}
STEM_COUNTS = {"∬": 2, "∯": 2, "∭": 3, "∰": 3, "⨌": 4}


def split_stem(stem: Curve, y: float) -> tuple[Curve, Curve]:
    """Split the descending reference spine at a horizontal attachment line."""
    for i, segment in enumerate(stem.segments):
        if segment[0].imag >= y > segment[-1].imag:
            before, after = stem.segments[:i], stem.segments[i:]
            if segment[0].imag != y:
                coords = [(p.real, p.imag) for p in segment]
                if len(coords) == 2:
                    a, b = coords
                    left, right = splitLine(a, b, y, True)
                else:
                    a, b, c, d = coords
                    left, right = splitCubic(a, b, c, d, y, True)
                before.append(tuple(complex(x, y) for x, y in left))
                after[0] = tuple(complex(x, y) for x, y in right)
            return Curve(stem.start, before), Curve(after[0][0], after)
    raise ValueError(f"Integral spine does not cross y={y}")


def circle(center: complex, radius: complex) -> Curve:
    # Exact shared quadrant endpoints avoid a tiny closing edge at the seam.
    handle = 4 * (sqrt(2) - 1) / 3
    segments: list[tuple[complex, ...]] = []
    for _ in range(4):
        end = radius * 1j
        segments.append(
            (
                center + radius,
                center + radius + handle * end,
                center + end + handle * radius,
                center + end,
            )
        )
        radius = end
    return Curve(segments[0][0], segments, closed=True)


def pole_integral(char, stem, scale):
    half = POLE_RADII[char] * scale
    upper, rest = split_stem(stem, AXIS + half)
    _, lower = split_stem(rest, AXIS - half)
    top, bottom = upper.segments[-1][-1], lower.start
    center, radius = (top + bottom) / 2, (top - bottom) / 2
    if char == "⨕":
        mark = [circle(center, radius), Curve(center, [])]
    elif char == "⨒":
        right = center.real + 169 * scale
        a, b = complex(right, top.imag), complex(right, bottom.imag)
        mark = [Curve(top, [(top, a), (a, b), (b, bottom)]), Curve(center, [])]
    else:
        # Rotate and scale the chord onto the two cuts. The pole follows the
        # same similarity transform and stays at the center of the arc.
        path = (
            "M0 120 A150 150 0 1 0 0 -120 M90 0"
            if char == "⨔"
            else "M0 120 A120 120 0 0 0 0 -120 M0 0"
        )
        mark = transform(read_path(path, scale=1), lambda z: center + radius / 120j * z)
    return [upper, lower, *mark]


def multiple_integral(char, stem, scale):
    count = STEM_COUNTS[char]
    # Keep the full height and distribute the cell width between stems and gaps.
    if scale == 1:
        pitch, span = {2: (235, 246), 3: (154, 91), 4: (144, 56)}[count]
    else:
        pitch = {2: 340, 3: 264, 4: 230}[count]
        span = 1056 - pitch * (count - 1)
    left, _, right, _ = path_bounds([stem])
    middle = (left + right) / 2
    cell_center = (CELL / 2) * scale
    stems = [
        stem.mapped(
            lambda z, x=cell_center + (i - (count - 1) / 2) * pitch: complex(
                x + (z.real - middle) * span / (right - left), z.imag
            )
        )
        for i in range(count)
    ]
    if char in "∯∰":
        _, lower = split_stem(stem, AXIS)
        x = cell_center + (lower.start.real - middle) * span / (right - left)
        ring = circle(0j, 1).mapped(
            lambda z: complex(x + 237 * scale * z.real, AXIS + 151 * scale * z.imag)
        )
        stems.append(ring)
    return stems


def barred_integral(char, stem, scale):
    # Reserve clearance at the terminal while keeping the complete glyph at
    # the same ink height and math-axis alignment as the plain integral.
    _, low, _, high = path_bounds([stem])
    above = char == "⨛"
    gap = 157 * scale
    factor = 1 - gap / (high - low)
    fixed = low if above else high
    body = stem.mapped(lambda z: complex(z.real, fixed + (z.imag - fixed) * factor))
    tip = stem.start if above else stem.segments[-1][-1]
    width = 190 * scale
    left = max(64, min(tip.real - width / 2, CELL * scale - 64 - width))
    start = complex(left, high if above else low)
    return [body, Curve(start, [(start, start + width)])]


def decorate_stem(char, stem, scale):
    if char in POLE_RADII:
        return pole_integral(char, stem, scale)
    if char in STEM_COUNTS:
        return multiple_integral(char, stem, scale)
    if char in "⨛⨜":
        return barred_integral(char, stem, scale)
    _, lower = split_stem(stem, AXIS)
    if char == "∮":
        mark = [circle(0j, 160)]
    elif char in ARROW_SPINES:
        shaft = read_path(ARROW_SPINES[char], scale=1)[0]
        head = arrow_head(shaft, {"⨑": 112, "∱": 95}.get(char, 76))
        mark = [shaft, head]
    else:
        mark = read_path(STEM_MARKS[char], scale=1)
    return [stem, *transform(mark, lambda z: lower.start + scale * z)]


def reference_curves(record, linear):
    lines = [[complex(x, y) for x, y in line] for line in record["paths"]]
    return (
        lines if linear else [traced_curve(line, local_handles=True) for line in lines]
    )


def arrow_head(shaft, length):
    control, tip = shaft.segments[-1][-2:]
    direction = length * unit(tip - control)
    upper = tip + direction * (-1 + 0.72j)
    lower = tip + direction * (-1 - 0.72j)
    return Curve(upper, [(upper, tip), (tip, lower)])


def operator_curves(record):
    if record["glyph"] in SUMMATIONS:
        return read_path(SUMMATIONS[record["glyph"]], scale=1)
    return reference_curves(record, record.get("linear", False))


def fit_ink_height(paths, ink_height, pen_width):
    low, high = path_bounds(paths)[1::2]
    scale = (ink_height - pen_width) / (high - low)
    middle = (low + high) / 2
    return transform(paths, lambda z: complex(z.real, AXIS + (z.imag - middle) * scale))


def extend_stems(paths, height, pen_width):
    # Only the stems cross the axis. Move each hook or bowl as a unit.
    low, high = path_bounds(paths)[1::2]
    shift = (height - pen_width - (high - low)) / 2
    return transform(paths, lambda z: z + 1j * (shift if z.imag > AXIS else -shift))


def tall_operator_drawing(char, display, height, pen_width):
    # The dot, plus and modulo-two ring retain their display-size geometry.
    body, marks = (display[:1], display[1:]) if char in "⨃⨄⨊" else (display, [])
    stretch = extend_stems if char in "⋂⋃⨃⨄" else fit_ink_height  # noqa: RUF001
    return [*stretch(body, height, pen_width), *marks]


def display_variants(char, drawings):
    for drawing in drawings:
        yield 2 * CELL, drawing
    if drawings and char not in TALL_OPERATORS and char not in INTEGRALS:
        # Enlarge the two-cell spine in both dimensions, keeping the pen width.
        for cells in (3, 4):
            scale = cells / 2
            yield (
                cells * CELL,
                transform(
                    drawings[-1],
                    lambda p, scale=scale: complex(
                        p.real * scale, AXIS + (p.imag - AXIS) * scale
                    ),
                ),
            )


def inset_display_ink(glyph, advance, bottom, top):
    center = advance // 2
    coords = glyph.coordinates
    coords.translate((-center, -AXIS))
    coords.scale((DISPLAY_INK_SCALE, DISPLAY_INK_SCALE))
    coords.translate((center, AXIS))
    coords.toInt()
    # Some MathML engines select by outline bounds. Two zero-area contours
    # mark the original layout extent without painting above or below the ink.
    for y in (bottom, top):
        coords.extend([(center, y), (center + 1, y)])
        glyph.endPtsOfContours.append(len(coords) - 1)
        glyph.flags.extend((1, 1))
        glyph.numberOfContours += 1


def fit_operator(paths, advance, scale_limit):
    coords = list(points(paths))
    left, right = min(z.real for z in coords), max(z.real for z in coords)
    low, high = min(z.imag for z in coords), max(z.imag for z in coords)
    center = complex((right + left) / 2, (low + high) / 2)
    # Reserve room for the heavy master's pen and sidebearings.
    scale = min(scale_limit, (advance - 128) / max(1, right - left))
    return transform(paths, lambda p: complex(advance / 2, AXIS) + (p - center) * scale)


def membership_drawings():
    # Membership and containment have the same bowl, including in reduced forms.
    # Reflect the bowl and its bars, keeping the direction of a negating slash.
    bowl = "M50 55 H31 A22 22 0 0 1 31 11 H50"
    for family, bar in (
        ("∈∋∉∌∊∍", "M9 33 H50"),
        ("⋲⋺", "M-2 33 H50"),
        ("⋳⋴⋻⋼", "M9 33 H50 M50 24 V42"),
        ("⋵", "M9 33 H50 M33 69"),
        ("⋶⋷⋽⋾", "M9 33 H50 M9 69 H50"),
        ("⋸", "M9 33 H50 M9 -3 H50"),
        ("⋹", "M10.5 41 H50 M10.5 25 H50"),
    ):
        base = read_path(bowl + " " + bar)
        for symbol in family:
            scale = 0.68 if symbol in "∊∍⋴⋷⋼⋾" else 1
            flip = -1 if symbol in "∋∌∍⋺⋻⋼⋽⋾" else 1
            stretch = 0.86 if symbol in "⋲⋺" else 1
            center_x = 240 if symbol in "⋲⋺" else 300
            paths = transform(
                base,
                lambda z, scale=scale, flip=flip, stretch=stretch, center_x=center_x: (
                    complex(300, AXIS)
                    + scale
                    * complex((z.real - center_x) * flip * stretch, z.imag - AXIS)
                ),
            )
            if symbol in "∉∌":
                paths = [*paths, *read_path("M17 0 L43 66")]
            width = {"⋴": 48, "⋼": 48, "⋹": 62}.get(
                symbol, 58 if scale < 1 else PEN_WIDTH
            )
            yield symbol, (paths, width)


def operator_drawings(source):
    encoded, display = {}, {}
    encoded.update(membership_drawings())
    records = json.loads((source / "operator-spines.json").read_text())
    for filename in ("basic-operators.txt", "supplemental-operators.txt"):
        for code, (paths, width) in read_symbols(source / filename, scale=10).items():
            char = chr(int(code, 16))
            encoded[char] = (paths, width)
            if "display" in records.get(code, {}):
                display[char] = [fit_operator(paths, 2 * CELL, 2)]
    for code, record in records.items():
        char = chr(int(code, 16))
        if char == "⋆":
            # Its solid five-point outline is in filled-symbols.txt.
            continue
        if char in encoded or (char in INTEGRALS and char != "∫"):
            continue
        if char in "≪≫⨠":
            paths = read_path(DOUBLE_CHEVRON, scale=1)
            sign = 1 if char == "≪" else -1
            rise = 0.78 if char == "⨠" else 1
            centered = transform(
                paths,
                lambda z, sign=sign, rise=rise: complex(
                    sign * (z.real - CELL / 2), rise * z.imag
                ),
            )
            width = 62 if char == "⨠" else PEN_WIDTH
            encoded[char] = (
                transform(centered, lambda z: z + complex(CELL / 2, AXIS)),
                width,
            )
            if "display" in record:
                display[char] = [fit_operator(centered, 2 * CELL, 2)]
            continue
        if char in LARGE_SPINES:
            paths = read_path(LARGE_SPINES[char], scale=1)
            if char == "⨊":
                paths.append(circle(16, 151))
            encoded[char] = (fit_operator(paths, CELL, 1), PEN_WIDTH)
            display[char] = [fit_operator(paths, 2 * CELL, 2)]
            continue
        base = operator_curves(record)
        inline = fit_operator(base, CELL, 0.86)
        if char == "∫":
            inline = fit_ink_height(inline, INTEGRAL_HEIGHTS[0], PEN_WIDTH)
        encoded[char] = (inline, PEN_WIDTH)
        if "display" in record:
            sizes = [
                fit_operator(operator_curves(size), 2 * CELL, 1)
                for size in record["display"]
            ] or [fit_operator(base, 2 * CELL, 1.65)]
            if char == "∫":
                sizes = [
                    fit_ink_height(sizes[min(index, len(sizes) - 1)], height, PEN_WIDTH)
                    for index, height in enumerate(INTEGRAL_OPTICAL_HEIGHTS[1:])
                ]
                largest = sizes[-1]
                sizes.extend(
                    extend_stems(largest, height, PEN_WIDTH) for height in TALL_HEIGHTS
                )
            display[char] = sizes
    (stem,), width = encoded["∫"]
    for char in INTEGRALS.replace("∫", ""):
        encoded[char] = (decorate_stem(char, stem, 1), width)
        display[char] = [decorate_stem(char, variant, 2) for (variant,) in display["∫"]]
    for char, drawing in FALLBACKS.items():
        paths = read_path(drawing)
        encoded[char] = (paths, DOUBLE_STRUCK_WIDTH if char == "⅀" else PEN_WIDTH)
        display[char] = [fit_operator(paths, 2 * CELL, 2)]
    return encoded, display
