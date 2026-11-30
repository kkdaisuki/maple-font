"""Maple pen centres for fences and radicals, in a 600-unit advance."""

from cmath import rect
from math import pi, radians, tan
from typing import cast

from scripts.math_font.letters import read_path
from scripts.math_font.pen import (
    Curve,
    Segment,
    quadratic_arc,
    stroke,
    stroke_plan,
    transform,
)

AXIS = 330
FENCES = "()[]{}<>⌊⌋⌈⌉⟦⟧⟨⟩|‖\u2223∥"
ROOTS = "√∛∜"
ROOT_RULES = (48, 64, 80)
# The native MathML rule has one thickness across the weight axis.
ROOT_BAR = 62
# Blink reads at most 20 MATH variants including the encoded glyph.
# Leave room above common fraction heights for pixel rounding across weights.
ROOT_HEIGHTS = (
    825,
    900,
    975,
    1050,
    1125,
    1200,
    1275,
    1375,
    1475,
    1575,
    1675,
    1785,
    1895,
    2010,
    2125,
    2250,
    2375,
    2500,
    2625,
)
ROOT_OVERLAP = 300
# The bottom and top alone can reach the last optical size. One extender
# makes the following range overlap, so the assembly can grow continuously.
# Reserve a straight connector below the indexed roots' upper turn.
ROOT_PARTS = {"bottom": ROOT_HEIGHTS[-1] - 350, "ext": 500, "top": 600}
CELL = 600


# At normal formula sizes msqrt and mroot use the U+221A assembly.
# Its ink width sets the rule origin in Blink. Overhang the rule by the
# bottom hook's left bearing so the assembly still measures one cell.
SQRT_BASE_HEIGHT = 440
SQRT_PARTS = {"bottom": 500, "ext": 320, "top": 500}
SQRT_BEARING = 32
ROOT_STRETCH_OVERSHOOT = 12
SQRT_FLOOR = 40 - ROOT_STRETCH_OVERSHOOT
SQRT_TURN_RADIUS = CELL // 3
SQRT_COMPACT_RADIUS = 150
SQRT_LOWER_RADIUS = 50
SQRT_ENTRY_LENGTH = 48
# Keep all assembly joints on the straight shaft.
SQRT_OVERLAP = 220


def fence(char, height, part="whole"):
    lo = 45 if part in ("whole", "bottom") else 0
    hi = height - 45 if part in ("whole", "top") else height
    mid = height / 2
    bottom = part in ("whole", "bottom")
    top = part in ("whole", "top")
    if char in "|‖\u2223∥":
        xs = (300,) if char in "|\u2223" else (205, 395)
        return [[complex(x, lo), complex(x, hi)] for x in xs]
    if char in "{}":
        # Maple's short horizontal nose, inclined stem and cupped terminals.
        path = f"M475 {lo} l-55 5 q-152 12 -140 151" if bottom else f"M282 {lo}"
        if part in ("whole", "middle"):
            path += f" L295 {mid - 152} Q302 {mid - 9} 162 {mid} L130 {mid}"
            path += f" L162 {mid} Q302 {mid + 9} 295 {mid + 152}"
        path += f" L280 {hi - 156} q-12 139 140 151 l55 5" if top else f" L282 {hi}"
    elif char in "()":
        # Reproduce the broad curve and diagonal entry of the original parens.
        depth = (hi - lo) / 2 if part == "whole" else min(hi - lo, 420)
        path = (
            f"M410 {lo} C270 {lo + 0.26 * depth} 185 {lo + 0.64 * depth} 185 {lo + depth}"
            if bottom
            else f"M185 {lo}"
        )
        path += (
            f" L185 {hi - depth} C185 {hi - 0.64 * depth} 270 {hi - 0.26 * depth} 410 {hi}"
            if top
            else f" L185 {hi}"
        )
    elif char in "<>⟨⟩":
        path = f"M468 {lo} L170 {mid - 39} Q139 {mid} 170 {mid + 39} L468 {hi}"
    else:
        # The native bracket turns around a rounded inside corner.
        bottom = bottom and char not in "⌈⌉"
        top = top and char not in "⌊⌋"
        lip = 510 if char in "⟦⟧" else 410
        path = f"M{lip} {lo} H258 Q195 {lo} 195 {lo + 63}" if bottom else f"M195 {lo}"
        path += f" V{hi - 63} Q195 {hi} 258 {hi} H{lip}" if top else f" V{hi}"
        if char in "⟦⟧":
            path += f" M380 {lo} V{hi}"
    drawing = read_path(path, scale=1)
    if char in ")]}>⌋⌉⟧⟩":
        return transform(drawing, lambda p: complex(600 - p.real, p.imag))
    return drawing


def rounded_root_join(height, rule, tip_x, turn_radius):
    shoulder = complex(tip_x, height)
    radius = turn_radius + rule / 2
    center = shoulder - 1j * radius

    def arc(start, sweep, y_scale=1):
        def point(z):
            return center + complex(z.real, z.imag * y_scale)

        return tuple(
            (point(control), point(end))
            for control, end in quadratic_arc(start, sweep, 2)
        )

    return (
        center - radius,
        *arc(-radius, -pi / 2),
        shoulder - 1j * ROOT_BAR,
        *arc(1j * (radius - rule), pi / 2, (radius - ROOT_BAR) / (radius - rule)),
    )


def radical_body(height, part, rule, floor):
    compact = part == "whole" and height == SQRT_BASE_HEIGHT
    upper_radius = SQRT_COMPACT_RADIUS if compact else SQRT_TURN_RADIUS
    tip_x = (
        CELL + SQRT_BEARING
        if part != "whole"
        else CELL + (ROOT_BAR // 2 if compact else 0)
    )
    stem_x = tip_x - upper_radius
    half = rule / 2
    upper_tangent_y = height - upper_radius - half

    if part in ("bottom", "whole"):
        # Split the lower circle at its floor so that all weights have an
        # on-curve extremum. The straight tail meets it at a common tangent.
        lower_center = complex(
            stem_x - SQRT_LOWER_RADIUS, floor + half + SQRT_LOWER_RADIUS
        )
        incline = radians(50)
        start_radius = rect(SQRT_LOWER_RADIUS, -pi / 2 - incline)
        tangent = lower_center + start_radius
        tail_x = SQRT_BEARING + half if part == "bottom" else 55
        # Trim equal lengths on either side of the entry corner so its
        # quadratic meets both the horizontal terminal and the diagonal tangentially.
        trim = 24
        corner_x = tail_x + SQRT_ENTRY_LENGTH + trim
        corner = complex(
            corner_x, tangent.imag + (tangent.real - corner_x) * tan(incline)
        )
        flat_end = corner - trim
        start = flat_end - SQRT_ENTRY_LENGTH
        diagonal_start = corner + rect(trim, -incline)
        segments: list[Segment] = [
            (start, flat_end),
            (flat_end, corner, diagonal_start),
            (diagonal_start, tangent),
        ]
        point = tangent
        for vector, sweep, count in (
            (start_radius, incline, 2),
            (-1j * SQRT_LOWER_RADIUS, pi / 2, 2),
        ):
            for control, end in quadratic_arc(vector, sweep, count):
                end += lower_center
                segments.append((point, lower_center + control, end))
                point = end
    else:
        start = point = complex(stem_x, -half)
        segments = []

    if part in ("whole", "top"):
        # End on the stem, before the upper arc's vertical tangent.
        end_y = (upper_tangent_y + point.imag) / 2
        outline = rounded_root_join(height, rule, tip_x, upper_radius)
    else:
        end_y = height + half
        outline = ()
    segments.append((point, complex(stem_x, end_y)))
    return Curve(start, segments), outline


ROOT_DEGREES = {
    "∛": "M48 550 Q94 578 139 551 Q201 513 109 464 Q194 466 170 405 Q148 348 61 372",
    "∜": "M139 555 L48 425 H181 M157 528 V355",
}


def radical_glyph(char, height, part, rule):
    floor = SQRT_FLOOR if part == "bottom" else 0
    if part == "whole" and height >= ROOT_HEIGHTS[0]:
        floor = -ROOT_STRETCH_OVERSHOOT
    body, end_outline = radical_body(height, part, rule, floor)
    baseline = 0
    if part == "whole":
        # Text roots sit on the math axis. Align the top of stretch variants
        # to one em so layout and high-DPI painting round the same ink edge.
        baseline = AXIS - height // 2 if height < ROOT_HEIGHTS[0] else 1000 - height
    plan = stroke_plan(
        [body],
        100,
        fixed=True,
        end_outline=end_outline,
        start_cap_midpoint=-1 if part in ("whole", "bottom") else None,
    )
    # The small degrees need their own clearance and lighter pen.
    degree = ROOT_DEGREES.get(char)
    if degree and part in ("whole", "bottom"):
        for op, pairs in stroke_plan(read_path(degree, scale=1), 100, fixed=True):
            plan.append(
                (
                    op,
                    tuple(
                        (point * 0.64 + 60 + 280j, normal * 0.38)
                        for point, normal in pairs
                    ),
                )
            )
    glyph = stroke(plan, rule)
    for i in range(len(glyph.coordinates)):
        x, y = cast("tuple[float,float]", glyph.coordinates[i])
        # Round into one integer coordinate frame. An off-curve control
        # below the valley would inflate the glyf box used by some shapers.
        y = max(floor, min(height, y))
        glyph.coordinates[i] = (round(x), round(y + baseline))
    return glyph
