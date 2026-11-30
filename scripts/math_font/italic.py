"""Source mathematical italic and cursive letters from Maple's italic masters."""

import unicodedata
from array import array
from collections.abc import Callable
from copy import deepcopy
from functools import cache
from math import cos, hypot, pi, sin
from string import ascii_lowercase
from typing import cast

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates

from scripts.feature.compiler import generate_fea_string
from scripts.math_font.cursive import fit_letter_cell, shape_cursive
from scripts.math_font.pen import path_bounds, stroke, stroke_plan, transform

# Maple uses different CV tags for the same upright and italic forms.
BOOK_FEATURE_PAIRS = (
    ("cv02", "cv31"),  # Double-storey a
    ("cv05", "cv38"),  # Double-storey g
    ("cv12", "cv45"),  # Tailless u
)
UPRIGHT_BOOK_FEATURES = {upright for upright, _ in BOOK_FEATURE_PAIRS}
# The upright defaults already have the book forms of f, i/j, k, l, x and y.
ITALIC_BOOK_FEATURES = {italic for _, italic in BOOK_FEATURE_PAIRS} | {
    "cv32",
    "cv33",
    "cv34",
    "cv35",
    "cv36",
    "cv37",
}


def book_substitutions(font, tags=ITALIC_BOOK_FEATURES):
    # In Maple these features select the plain outline from a cursive default.
    table = font["GSUB"].table
    return {
        source: target
        for feature in table.FeatureList.FeatureRecord
        if feature.FeatureTag in tags
        for index in feature.Feature.LookupListIndex
        for subtable in table.LookupList.Lookup[index].SubTable
        for source, target in subtable.mapping.items()
    }


def freeze_book_forms(font, tags=ITALIC_BOOK_FEATURES):
    # Freeze the complete mapping, including accented letters and composites.
    variations = font["gvar"].variations
    for source, target in book_substitutions(font, tags).items():
        font["glyf"][source] = font["glyf"][target]
        font["hmtx"][source] = font["hmtx"][target]
        variations[source] = variations[target]


def prepare_text_italic(font):
    freeze_book_forms(font)
    features = generate_fea_string(is_italic=True, remove_italic_calt=True)
    addOpenTypeFeaturesFromString(font, features, tables=["GSUB"])


def math_italic_bases():
    codes = {0x210E: ord("h")}
    for code in range(0x1D400, 0x1D800):
        char = chr(code)
        if unicodedata.name(char, "").startswith("MATHEMATICAL ITALIC "):
            codes[code] = int(unicodedata.decomposition(char).split()[1], 16)
    return codes


def copy_text_glyphs(source, target, order, bases, prefix):
    # Keep the native component graph and its per-point deltas at every weight.
    # A separate namespace keeps components local to the copied face.
    cmap = source.getBestCmap()

    def copy_glyph(name):
        dest = f"{prefix}.{name}"
        if dest not in target["glyf"]:
            glyph = deepcopy(source["glyf"][name])
            if glyph.isComposite():
                for component in glyph.components:
                    component.glyphName = copy_glyph(component.glyphName)
            target["glyf"][dest] = glyph
            target["gvar"].variations[dest] = source["gvar"].variations[name]
            target["hmtx"][dest] = source["hmtx"][name]
            order.append(dest)
        return dest

    return {
        code: copy_glyph(cmap[base]) for code, base in bases.items() if base in cmap
    }


def is_accented_letter(char: str) -> bool:
    return unicodedata.category(char).startswith("L") and any(
        unicodedata.category(part).startswith("M")
        for part in unicodedata.normalize("NFD", char)
    )


def preserve_accented_letters(font) -> Callable[[list[str]], None]:
    glyf = font["glyf"]
    variations = font["gvar"].variations
    metrics = font["hmtx"].metrics
    original_glyphs = glyf.glyphs.copy()
    original_variations = variations.copy()
    original_metrics = metrics.copy()
    accented = {
        name
        for code, name in font.getBestCmap().items()
        if is_accented_letter(chr(code))
    }

    def restore(order: list[str]) -> None:
        @cache
        def original_component(name):
            glyph = original_outline(name)
            if glyph is glyf[name]:
                return name
            alias = f"mathText.{name}"
            install(alias, name, glyph)
            order.append(alias)
            return alias

        def original_outline(name):
            glyph = original_glyphs[name]
            glyph.expand(glyf)
            components = glyph.getComponentNames(glyf)
            restored = [original_component(component) for component in components]
            if components != restored:
                glyph = deepcopy(glyph)
                for component, alias in zip(glyph.components, restored, strict=True):
                    component.glyphName = alias
            return glyph

        def install(destination, source, glyph):
            glyf[destination] = glyph
            variations[destination] = original_variations.get(source, [])
            metrics[destination] = original_metrics[source]

        # Keep the encoded glyph names for GSUB and GPOS. Only duplicate
        # components whose outlines were replaced by the math generator.
        outlines = {name: original_outline(name) for name in sorted(accented)}
        for name, glyph in outlines.items():
            if glyph is not glyf[name]:
                install(name, name, glyph)

    return restore


def master_glyph(glyphs, name):
    recording = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(recording)
    pen = TTGlyphPen(None, outputImpliedClosingLine=True)
    recording.replay(pen)
    return pen.glyph()


def round_first_arch(glyph, letter, italic):
    # Keep the baseline terminals, inner counters and right arch of Maple m.
    # Replace the left stem's protruding cap with a tangent from the first crown.
    foot, crown, spring = {
        ("m", False): (53, 42, 4),
        ("n", False): (29, 19, 0),
        ("m", True): (0, 45, 7),
        ("n", True): (6, 30, 11),
    }[letter, italic]
    coords = list(glyph.coordinates)
    flags = list(glyph.flags)
    if coords[-1] == coords[0]:
        coords.pop()
        flags.pop()
    slant = 0.177 if italic else 0
    top_x, top_y = coords[crown]
    foot_x, foot_y = coords[foot]
    spring_y = coords[spring][1]
    radius_x = top_x - foot_x - slant * (top_y - foot_y)
    radius_y = top_y - spring_y

    def point(angle, scale=1):
        y = spring_y + radius_y * cos(angle) * scale
        x = top_x - radius_x * sin(angle) * scale + slant * (y - top_y)
        return round(x), round(y)

    body = (
        list(range(foot, crown + 1))
        if foot <= crown
        else [*range(foot, len(coords)), *range(crown + 1)]
    )
    outline = [coords[i] for i in body]
    flags = [flags[i] for i in body]
    for i in range(2):
        outline.extend(
            (point((i + 0.5) * pi / 4, 1 / cos(pi / 8)), point((i + 1) * pi / 4))
        )
        flags.extend((0, 1))
    glyph.coordinates = GlyphCoordinates(outline)
    glyph.flags = array("B", flags)
    glyph.endPtsOfContours = [len(outline) - 1]


def add_entry_serif(glyph, letter, donor, italic):
    # Transplant the l terminal from the same face and weight, keeping t's
    # crossbar as a separate contour. The two l outlines have distinct topology.
    first, last = (23, 28) if letter == "h" else ((35, 39) if italic else (21, 25))
    cap_end = 12 if italic else 10
    cap = donor.coordinates[: cap_end + 1]
    stem_slant = (0.177 if letter == "h" else 0.2) if italic else 0
    next_x, next_y = donor.coordinates[cap_end + 1]
    donor_slant = (cap[-1][0] - next_x) / (cap[-1][1] - next_y)

    def upright(point, slant):
        return point[0] - slant * point[1]

    coords = list(glyph.coordinates)
    right, left = (upright(coords[i], stem_slant) for i in (first, last))
    donor_right, donor_left = (upright(p, donor_slant) for p in (cap[0], cap[-1]))
    scale = (right - left) / (donor_right - donor_left)
    # t shares l's ascender line. Keep h at its native ascender height.
    height_delta = 0
    if letter == "h":
        height_delta = max(y for _, y in coords[first : last + 1]) - max(
            y for _, y in cap
        )
    serif = []
    for x, y in cap:
        offset = upright((x, y), donor_slant) - donor_left
        y += height_delta
        serif.append((round(left + offset * scale + stem_slant * y), y))
    cap_flags = donor.flags[: cap_end + 1]
    if letter == "h":
        # Reflect across the stem centerline, then restore the contour winding.
        serif = [
            (round(left + right + 2 * stem_slant * y - x), y)
            for x, y in reversed(serif)
        ]
        cap_flags = cap_flags[::-1]
    coords[first : last + 1] = serif
    glyph.coordinates = GlyphCoordinates(coords)
    glyph.flags[first : last + 1] = cap_flags
    added = len(serif) - (last - first + 1)
    glyph.endPtsOfContours = [
        i + added if i >= last else i for i in glyph.endPtsOfContours
    ]
    fit_letter_cell(glyph, 600)


def add_c_serifs(glyph, italic):
    # Attach straight strokes to the round terminals of the bowl.
    coords = glyph.coordinates
    shift = int(italic)
    slant = 0.177 if italic else 0
    thickness = coords[36 + shift][1] - coords[23 + shift][1]
    # Anchor both serifs to the same line through the upper terminal.
    axis = complex(slant, 1)
    upper = sum(complex(*p) for p in coords[30 + shift : 32 + shift]) / 2
    lower = sum(complex(*p) for p in coords[8 + shift : 10 + shift]) / 2
    width = round(thickness * hypot(1, slant))
    center = upper - 3 - width / 2

    # Move the lower terminal onto that line as it rises, keeping the
    # horizontal tangents at the bottom of the bowl on their native overshoot.
    lift = round(26 + thickness / 4)
    dx = upper.real - lower.real + slant * (lower.imag + lift - upper.imag)
    for i in range(6, 15 + shift):
        x, y = coords[i]
        scale = 0.5 if italic and i == 6 else 1
        coords[i] = (x + round(dx * scale), y + int(lift * scale))

    upper_tip = max(
        coords[32 + shift][1] + round(15 + 0.58 * thickness),
        coords[36 + shift][1] + 8,
    )
    for base, tip, sign in ((upper.imag, upper_tip, 1), (lower.imag + lift, 0, -1)):
        # Place the cap center one radius inside the original tip height.
        start_y = base + sign * 0.12 * thickness
        end_y = tip - sign * thickness / 2
        start = center + (start_y - upper.imag) * axis
        end = center + (end_y - upper.imag) * axis
        serif = stroke(
            stroke_plan(
                [[start, end]],
                thickness / 2,
                flat_start=True,
                end_cap_midpoint=-1j if sign < 0 else None,
            ),
            thickness,
        )
        # Maple's outer contours wind counterclockwise.
        coords.extend(serif.coordinates[::-1])
        glyph.flags.extend(flag & 1 for flag in reversed(serif.flags))
        glyph.endPtsOfContours.append(len(coords) - 1)
        glyph.numberOfContours += 1
    glyph.flags[0] |= 0x40  # OVERLAP_SIMPLE


def shape_book_letter(glyphs, source, letter, donor, italic):
    glyph = master_glyph(glyphs, source)
    if letter == "c":
        add_c_serifs(glyph, italic)
    elif letter in "mn":
        round_first_arch(glyph, letter, italic)
    else:
        add_entry_serif(glyph, letter, master_glyph(glyphs, donor), italic)
    return glyph


def handwritten_script(paths, base, glyphs, diameter):
    # G and Q have a separate tail. J and Y pass through the baseline on
    # their way to the descender, with no on-curve point at the baseline.
    body = paths[:1] if base in "GQ" else paths
    low, high = path_bounds(body)[1::2]
    low = 30 if base in "JY" else low
    reference = BoundsPen(glyphs)
    glyphs["H" if base.isupper() else base].draw(reference)
    assert reference.bounds is not None
    bottom, top = reference.bounds[1::2]
    scale = (top - bottom - diameter) / (high - low)
    fitted = transform(
        paths,
        lambda p: complex(p.real, bottom + diameter / 2 + (p.imag - low) * scale),
    )
    return stroke(stroke_plan(fitted, diameter / 2, fixed=True), diameter)


def alphabet_masters(font, handwritten, fraktur):
    cmap = font.getBestCmap()
    book = book_substitutions(font)
    masters = {
        weight: font.getGlyphSet(location={"wght": weight})
        for weight in (100, 400, 800)
    }
    diameters = {}
    for weight, glyphs in masters.items():
        bowl = master_glyph(glyphs, "o")
        # The two horizontal lower tangents measure the native round stroke.
        outer_end = bowl.endPtsOfContours[0] + 1
        ys = [cast("tuple[float, float]", point)[1] for point in bowl.coordinates]
        diameters[weight] = min(ys[outer_end:]) - min(ys[:outer_end])
    custom_italics = {
        code for code, base in math_italic_bases().items() if chr(base) in "chmnt"
    }
    for code in (*range(0x2100, 0x2150), *range(0x1D400, 0x1D800)):
        char = chr(code)
        if char in handwritten:
            # Weierstrass p follows the italic descender. The Hebrew
            # letterlike symbols stand on the baseline at capital height.
            reference = "p" if char == "℘" else "H"
            yield (
                f"{code:04X}",
                [
                    handwritten_script(
                        handwritten[char], reference, masters[w], diameters[w]
                    )
                    for w in masters
                ],
            )
            continue
        mapping = unicodedata.decomposition(char).split()
        if mapping[:1] != ["<font>"]:
            continue
        base = chr(int(mapping[1], 16))
        name = unicodedata.name(char)
        script = "SCRIPT" in name and base in ascii_lowercase
        if "BOLD" in name:
            continue
        if ("FRAKTUR" in name or "BLACK-LETTER" in name) and base in fraktur:
            plan = stroke_plan(fraktur[base], diameters[800] / 2)
            yield f"{code:04X}", [stroke(plan, diameters[w]) for w in masters]
            continue
        if "SCRIPT" in name and base in handwritten:
            yield (
                f"{code:04X}",
                [
                    handwritten_script(
                        handwritten[base], base, masters[w], diameters[w]
                    )
                    for w in masters
                ],
            )
            continue
        if script:
            source = cmap[ord("p" if base == "o" else base)]
        elif code in custom_italics:
            source = book.get(cmap[ord(base)], cmap[ord(base)])
        else:
            continue
        outlines = []
        for weight in masters:
            glyphs = masters[weight]
            if not script and base in "chmnt":
                glyph = shape_book_letter(glyphs, source, base, book["l"], italic=True)
            else:
                glyph = master_glyph(glyphs, source)
                if script:
                    shape_cursive(glyph, base)
            outlines.append(glyph)
        yield f"{code:04X}", outlines
