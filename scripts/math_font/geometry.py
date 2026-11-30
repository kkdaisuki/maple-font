"""Compass-and-straightedge drawings for the geometric symbol families."""

from cmath import rect
from math import pi

from scripts.math_font.layout import AXIS
from scripts.math_font.letters import read_path

CENTER = complex(300, AXIS)


def is_pictorial_symbol(code: int) -> bool:
    return (
        code == 0x23CF  # Eject symbol
        or 0x23E9 <= code <= 0x23FE  # Media controls, timers and power symbols
        or 0x25A0 <= code <= 0x25FF  # Geometric Shapes
        or 0x2600 <= code <= 0x266C  # Weather, chess pieces, card suits and notes
        or 0x2670 <= code <= 0x26FF  # Miscellaneous Symbols after musical accidentals
        or 0x2700 <= code <= 0x2767  # Dingbats before brackets, numerals and arrows
        or 0x2B12 <= code <= 0x2B2F  # Squares, diamonds and ellipses
        or 0x2B50 <= code <= 0x2B59  # Stars, pentagons and circles
        or 0x1F780 <= code <= 0x1F7FF  # Geometric Shapes Extended
    )


def ring(sides, radius, *, inner=None, angle=pi / 2, center=CENTER):
    """Clockwise regular polygon, or star with alternating outer and inner vertices."""
    vertices = []
    for i in range(sides):
        a = angle - 2 * pi * i / sides
        vertices.append(center + rect(radius, a))
        if inner is not None:
            vertices.append(center + rect(inner, a - pi / sides))
    return [*vertices, vertices[0]]


def ellipse(rx, ry, *, clockwise=True, center=CENTER):
    x, y = center.real, center.imag
    sweep = int(not clockwise)
    return read_path(
        f"M{x + rx} {y} a{rx} {ry} 0 1 {sweep} {-2 * rx} 0 "
        f"a{rx} {ry} 0 1 {sweep} {2 * rx} 0 Z",
        scale=1,
    )[0]


def geometric_drawings():
    outlines = {}
    filled = {}

    def add(code, paths, width=54, solid=False):
        dest = filled if solid else outlines
        dest[f"{code:04X}"] = paths, width

    def square(r):
        return ring(4, r * 2**0.5, angle=pi / 4)

    for code, radius in ((0x25FB, 185), (0x25FD, 132), (0x2B1C, 237), (0x2B1E, 82)):
        add(code, [square(radius)], min(60, radius * 0.36))
    for code, radius in ((0x26AA, 187), (0x26AC, 132)):
        add(code, [ellipse(radius, radius)], 56)
    for code, shape in (
        (0x2B20, ring(5, 233)),
        (0x2B21, ring(6, 232)),
        (0x2B26, ring(4, 185)),
        (0x2B50, ring(5, 215, inner=91)),
        (0x2B51, ring(5, 134, inner=56)),
        (0x2B52, ring(5, 134, inner=56)),
    ):
        add(code, [shape], 30 if code >= 0x2B50 else 54, solid=code == 0x2B51)
    for code, radius in (
        (0x2B28, 192),
        (0x2B2B, 124),
        (0x1F79D, 57),
        (0x1F79E, 90),
        (0x1F79F, 144),
    ):
        r = radius * 0.63
        add(
            code,
            [
                [
                    CENTER + radius * 1j,
                    CENTER + r,
                    CENTER - radius * 1j,
                    CENTER - r,
                    CENTER + radius * 1j,
                ]
            ],
            min(45, r / 2),
            solid=code >= 0x1F79D,
        )
    for code, rx, ry in ((0x2B2D, 218, 134), (0x2B2F, 134, 218)):
        add(code, [ellipse(rx, ry)])
    for i in range(6):
        xs = (175, 425)
        pips = []
        if i in (0, 2, 4):
            pips.append(CENTER)
        if i >= 1:
            pips.extend([xs[0] + 455j, xs[1] + 205j])
        if i >= 3:
            pips.extend([xs[1] + 455j, xs[0] + 205j])
        if i == 5:
            pips.extend(x + AXIS * 1j for x in xs)
        add(0x2680 + i, [square(210), *[[p] for p in pips]], 58)
    # Discrete Unicode weights must remain distinguishable at any wght value.
    for first, spokes in ((0x1F7AF, 5), (0x1F7B5, 6), (0x1F7BB, 8)):
        for level, tip_width in enumerate((27, 51, 82, 112, 141, 170)):
            blades = []
            radius = 218 - level * 2
            # The wider spokes flare towards their flat terminals. Scale
            # their tips to the angular space available in an eight-spoke star.
            half_tip = tip_width / 2 * (6 / spokes) ** 0.5
            for i in range(spokes):
                radial = rect(1, pi / 2 - i * 2 * pi / spokes)
                normal = radial * 1j
                tip = CENTER + radius * radial
                root = normal * 7
                blades.append(
                    [
                        CENTER + root,
                        tip + normal * half_tip,
                        tip - normal * half_tip,
                        CENTER - root,
                        CENTER + root,
                    ]
                )
            add(first + level, blades, 17, True)
    for code, sides, hub in (
        (0x1F7C0, 3, 21),
        (0x1F7C1, 3, 39),
        (0x1F7C2, 3, 66),
        (0x1F7C3, 3, 60),
        (0x1F7C4, 4, 26),
        (0x1F7C5, 4, 53),
        (0x1F7C6, 4, 81),
        (0x1F7C7, 4, 66),
        (0x1F7C8, 4, 38),
        (0x1F7C9, 5, 59),
        (0x1F7CA, 5, 105),
        (0x1F7CB, 6, 82),
        (0x1F7CC, 6, 119),
        (0x1F7CD, 6, 111),
        (0x1F7CE, 8, 90),
        (0x1F7CF, 8, 123),
        (0x1F7D1, 8, 115),
        (0x1F7D2, 12, 116),
        (0x1F7D3, 12, 153),
        (0x1F7D4, 12, 143),
    ):
        pinwheel = code in (0x1F7C3, 0x1F7C7, 0x1F7C8, 0x1F7CD, 0x1F7D1, 0x1F7D4)
        shape = ring(sides, 213, inner=hub)
        if pinwheel:
            # Enclose a triangular counter in each arm. The reverse
            # pinwheel cuts out the opposite side of the same star.
            holes = []
            for i in range(sides):
                tip = shape[i * 2]
                index = i * 2 + (-1 if code == 0x1F7C8 else 1)
                root = shape[index % (2 * sides)]
                hub_point = CENTER + (root - CENTER) * 0.22
                edge = root + (tip - root) * 0.07
                point = tip + (root - tip) * 0.23
                hole = [hub_point, edge, point, hub_point]
                holes.append(hole[::-1] if code == 0x1F7C8 else hole)
            add(code, [shape, *holes], 11, True)
        else:
            add(code, [shape], 24, True)

    for code, contour, size in (
        (0x25A3, square, 110),
        (0x1F794, square, 51),
        (0x1F795, square, 100),
        (0x1F796, square, None),
        (0x1F79A, lambda r: ring(4, r), 63),
        (0x1F79B, lambda r: ring(4, r), 105),
        (0x1F79C, lambda r: ring(4, r), None),
    ):
        # A reversed inner boundary cuts the white channel from the field.
        paths = [contour(215), contour(179)[::-1]]
        if size:
            paths.append(contour(size))
        else:
            paths.extend([contour(102), contour(62)[::-1]])
        add(code, paths, 22, True)
    for code in (0x1F78A, 0x1F78B):
        paths = [ellipse(217, 217), ellipse(173, 173, clockwise=False), ellipse(99, 99)]
        if code == 0x1F78B:
            paths.append(ellipse(52, 52, clockwise=False))
        add(code, paths, 24, True)
    for code in range(0x1F7D5, 0x1F7D9):
        shape = ring(3, 136) if code < 0x1F7D7 else square(100)
        if code % 2 == 0:
            add(code, [ellipse(214, 214), shape[::-1]], 42, True)
        else:
            add(code, [ellipse(214, 214), shape], 46)
    return outlines, filled


def solid_symbol(name):
    """Draw named solid shapes with a single clockwise boundary."""
    if name.endswith(" SALTIRE"):
        weights = (
            "THIN",
            "LIGHT",
            "MEDIUM",
            "BOLD",
            "HEAVY",
            "VERY HEAVY",
            "EXTREMELY HEAVY",
        )
        width = 30 + 18 * weights.index(name.removesuffix(" SALTIRE"))
        return [[110 + 140j, 490 + 520j], [110 + 520j, 490 + 140j]], width
    shape = name.split()[-1]
    if shape not in ("SQUARE", "DIAMOND", "CIRCLE") or not (
        name.startswith("BLACK ") or name == "MEDIUM BLACK CIRCLE"
    ):
        return None
    sizes = (
        ("TINY", 110),
        ("VERY SMALL", 165),
        ("MEDIUM SMALL", 265),
        ("SLIGHTLY SMALL", 315),
        ("SMALL", 210),
        ("MEDIUM", 375),
        ("LARGE", 475),
    )
    size = next((diameter for label, diameter in sizes if label in name), 375)
    width = min(70, size / 3)
    radius = (size - width) / 2
    if shape == "CIRCLE":
        contour = ellipse(radius, radius)
    elif shape == "SQUARE":
        contour = ring(4, radius * 2**0.5, angle=pi / 4)
    else:
        contour = ring(4, radius)
    return [contour], width
