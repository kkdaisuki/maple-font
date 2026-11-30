"""Build supplemental relation families from shared mathematical signs."""

from scripts.math_font.letters import read_path

# Components use a 60-unit grid and sit on y=0 before stacking. The height
# measures the ink centerline, leaving an additional gap for the variable pen.
PARTS = {
    "<": ("M50 11 L10 0 L50 -11", 22),
    ">": ("M10 11 L50 0 L10 -11", 22),
    "prec": ("M50 12 Q47 2 10 0 Q47 -2 50 -12", 24),
    "subset": ("M49 12 H23 A12 12 0 0 1 23 -12 H49", 24),
    "closed subset": ("M49 12 H23 A12 12 0 0 1 23 -12 H49 Z", 24),
    "supset": ("M11 12 H37 A12 12 0 0 0 37 -12 H11", 24),
    "closed <": ("M49 14 L10 0 L49 -14 Q60 0 49 14 Z", 28),
    "smaller": ("M50 12 L10 0 L50 -12 M10 0 H50", 24),
    "slant": ("M10 5.5 L50 -5.5", 11),
    "≤ slanted": ("M50 16 L10 6 L50 -4 M10 -6 L50 -16", 32),
    "≥ slanted": ("M10 16 L50 6 L10 -4 M50 -6 L10 -16", 32),
    "rising": ("M10 -5.5 L50 5.5", 11),
    "tilde": ("M10 -3 C21 12 37 -12 50 3", 9),
    "bar": ("M10 0 H50", 0),
    "+": ("M20 0 H40 M30 -10 V10", 20),
    "times": ("M23 7 L37 -7 M23 -7 L37 7", 14),
    "star": ("M30 -8 V8 M23 -4 L37 4 M23 4 L37 -4", 16),
    "dot": ("M30 0", 0),
    "two dots": ("M22 0 M38 0", 0),
    "hat": ("M19 -3 L30 3 L41 -3", 6),
    "bump": ("M10 -3 H22 A8 8 0 0 0 38 -3 H50", 8),
}

# Slash only the comparison stroke specified by Unicode. The slash keeps its
# positive slope in both members of a reflected pair.
NEGATED = {
    "not bar": ("bar", "M26 -7 L34 7", 14),
    "not equal": ("equal", "M23 -12 L37 12", 24),
}
PARTS["equal"] = ("M10 6 H50 M10 -6 H50", 12)
PARTS["approx"] = (
    "M10 4 C21 19 37 -5 50 10 M10 -10 C21 5 37 -19 50 -4",
    23,
)
# The relative ordering is top to bottom. Reuse the components across all
# decorations so their curvature, opening angle and separation stay matched.
SINGLE_STACKS = {
    0x2A66: ("equal", "dot"),
    0x2A67: ("dot", "bar", "equal"),
    0x2A6A: ("dot", "tilde"),
    0x2A6C: ("tilde", "bar", "tilde"),
    0x2A6D: ("dot", "tilde", "equal"),
    0x2A6E: ("star", "equal"),
    0x2A6F: ("hat", "approx"),
    0x2A71: ("equal", "+"),
    0x2A72: ("+", "equal"),
    0x2A73: ("equal", "tilde"),
    0x2A77: ("two dots", "equal", "two dots"),
    0x2AAE: ("bump", "equal"),
}

PAIRED_STACKS = {
    0x2A79: ("< circle inside",),
    0x2A7D: ("<", "slant"),
    0x2A7F: ("< dot inside", "slant"),
    0x2A81: ("< dot above", "slant"),
    0x2A83: ("< dot above right", "slant"),
    0x2A85: ("<", "approx"),
    0x2A87: ("<", "not bar"),
    0x2A8B: ("<", "equal", ">"),
    0x2A8D: ("<", "tilde", "bar"),
    0x2A8F: ("<", "tilde", ">"),
    0x2A91: ("<", ">", "equal"),
    0x2A93: ("≤ slanted", "≥ slanted"),
    0x2A95: ("rising", "<"),
    0x2A97: ("rising", "< dot inside"),
    0x2A99: ("equal", "<"),
    0x2A9B: ("rising", "rising", "<"),
    0x2A9D: ("tilde", "<"),
    0x2A9F: ("tilde", "<", "equal"),
    0x2AA6: ("closed <",),
    0x2AA8: ("closed <", "slant"),
    0x2AAA: ("smaller",),
    0x2AAC: ("smaller", "bar"),
    0x2AAF: ("prec", "bar"),
    0x2AB1: ("prec", "not bar"),
    0x2AB3: ("prec", "equal"),
    0x2AB5: ("prec", "not equal"),
    0x2AB7: ("prec", "approx"),
    0x2ABD: ("subset dot",),
    0x2ABF: ("subset", "+"),
    0x2AC1: ("subset", "times"),
    0x2AC3: ("dot", "subset", "bar"),
    0x2AC5: ("subset", "equal"),
    0x2AC7: ("subset", "tilde"),
    0x2AC9: ("subset", "approx"),
    0x2ACB: ("subset", "not equal"),
    0x2ACF: ("closed subset",),
    0x2AD1: ("closed subset", "bar"),
    0x2AD3: ("subset", "supset"),
    0x2AD5: ("subset", "subset"),
    0x2AF9: ("<", "slant", "slant"),
}
PARTS["subset dot"] = (PARTS["subset"][0] + " M32 0", 24)
PARTS["< circle inside"] = (
    "M50 19 L8 0 L50 -19 M51 0 A6.5 6.5 0 1 1 38 0 A6.5 6.5 0 1 1 51 0 Z",
    38,
)
PARTS["< dot inside"] = ("M50 15 L10 0 L50 -15 M45 0", 30)
PARTS["< dot above"] = ("M50 13 L10 -2 L50 -17 M20 15", 34)
PARTS["< dot above right"] = ("M50 10 L10 -5 L50 -20 M48 21", 42)
DIRECTIONAL = {
    "<",
    ">",
    "prec",
    "subset",
    "supset",
    "closed subset",
    "smaller",
    "closed <",
    "rising",
    "≤ slanted",
    "≥ slanted",
    "slant",
    "subset dot",
    "< circle inside",
    "< dot inside",
    "< dot above",
    "< dot above right",
}


def stack(components, reflected):
    paths = []
    top = 0
    for name in components:
        part, slash, mark_height = NEGATED.get(name, (name, "", 0))
        source, height = PARTS[part]
        height = max(height, mark_height)
        center = top - height / 2
        for stroke in read_path(source + " " + slash):
            flip = reflected and part in DIRECTIONAL
            paths.append(
                stroke.mapped(
                    lambda z, flip=flip, center=center: complex(
                        600 - z.real if flip else z.real, z.imag + 10 * center
                    )
                )
            )
        top -= height + 13
    # Bring the complete centerline stack to the math axis.
    shift = (33 - (top + 13) / 2) * 10j
    width = 56 if len(components) > 2 else 62
    return [p.mapped(lambda z: z + shift) for p in paths], width


def relation_drawings():
    result = {
        f"{code:04X}": stack(parts, False) for code, parts in SINGLE_STACKS.items()
    }
    for left, parts in PAIRED_STACKS.items():
        for offset in (0, 1):
            result[f"{left + offset:04X}"] = stack(parts, bool(offset))
    return result
