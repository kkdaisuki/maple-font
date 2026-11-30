"""Build the variable Maple Mono Math companion from the bundled pen drawings."""

import argparse
import json
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Protocol, cast

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.otlLib.builder import (
    buildLookup,
    buildMathTable,
    buildSingleSubstSubtable,
)
from fontTools.subset import Options
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.builder import buildVarDevTable
from fontTools.varLib.varStore import OnlineVarStoreBuilder

from scripts.font_ops.fonttools import load_font
from scripts.math_font.apl import apl_drawings
from scripts.math_font.arrows import (
    HORIZONTAL_ARROWS,
    ITALIC_ARROW_DINGBATS,
    SANS_SERIF_ARROW_BASES,
    VERTICAL_ARROWS,
    arrow_extender,
    stretch_arrow,
)
from scripts.math_font.composites import COMPOSED_SYMBOLS, add_composed_symbols
from scripts.math_font.cursive import fit_letter_cell
from scripts.math_font.geometry import (
    geometric_drawings,
    is_pictorial_symbol,
    solid_symbol,
)
from scripts.math_font.italic import (
    UPRIGHT_BOOK_FEATURES,
    alphabet_masters,
    copy_text_glyphs,
    freeze_book_forms,
    master_glyph,
    math_italic_bases,
    prepare_text_italic,
    shape_book_letter,
)
from scripts.math_font.layout import (
    AXIS,
    CELL,
    FENCES,
    ROOT_BAR,
    ROOT_HEIGHTS,
    ROOT_OVERLAP,
    ROOT_PARTS,
    ROOT_RULES,
    ROOTS,
    SQRT_BASE_HEIGHT,
    SQRT_OVERLAP,
    SQRT_PARTS,
    fence,
    radical_glyph,
)
from scripts.math_font.letters import (
    add_fraktur_dots,
    bold_math_bases,
    letters,
    normal_text_bases,
    read_alphabet,
    read_path,
    read_symbols,
)
from scripts.math_font.operators import (
    INTEGRAL_HEIGHTS,
    INTEGRAL_OPTICAL_HEIGHTS,
    INTEGRALS,
    TALL_OPERATOR_HEIGHTS,
    TALL_OPERATORS,
    display_variants,
    inset_display_ink,
    operator_drawings,
    tall_operator_drawing,
)
from scripts.math_font.pen import (
    Paths,
    path_bounds,
    points,
    stroke,
    stroke_plan,
    traced_curve,
    transform,
)
from scripts.math_font.relations import relation_drawings
from scripts.math_font.specimen import write_specimen_data
from scripts.math_font.turned import TURNED_BASES, add_turned_glyphs

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "sources/math"
BASE = ROOT / "woff2/variable/MapleMono[wght]-VF.woff2"
ITALIC_BASE = BASE.with_name("MapleMono-Italic[wght]-VF.woff2")
OUTPUT = ROOT / "fonts/Math/MapleMonoMath[wght].ttf"


def fit(raw, char):
    paths = [[complex(*p) for p in line] for line in raw]
    xs = [p.real for p in points(paths)]
    span = max(xs) - min(xs)
    sx = min(1, 462 / max(1, span))
    mid = (min(xs) + max(xs)) / 2
    mark = unicodedata.category(char).startswith("M")
    name = unicodedata.name(char, "")
    # Reserve counters in narrow double rails and dense ornamental capitals.
    width = 84 * min(1, max(0.49, sx))
    if "DOUBLE-STRUCK" in name:
        width = min(45, width * 0.72)
    elif any(s in name for s in ("SCRIPT", "BLACK-LETTER", "FRAKTUR")):
        width *= 0.79
    elif "PINWHEEL STAR" in name:
        width = min(width, 36 if "LIGHT" in name else 44)
    if mark:
        width = min(width, 64)
    center = -300 if mark else 300

    def place(p):
        return complex(center + (p.real - mid) * sx, p.imag * 1.02)

    return [traced_curve([place(p) for p in path]) for path in paths], width


def resized(paths: Paths, extent, horizontal, width, *, arrow=False):
    values = [p.real if horizontal else p.imag for p in points(paths)]
    low, high = min(values), max(values)

    if arrow:
        return stretch_arrow(paths, extent, horizontal, width, low, high)

    def move(p):
        if horizontal:
            x = width / 2 + (p.real - low) * (extent - width) / max(1, high - low)
            return complex(x, p.imag)
        y = (
            AXIS
            - extent / 2
            + width / 2
            + (p.imag - low) * (extent - width) / max(1, high - low)
        )
        return complex(p.real, y)

    return transform(paths, move)


def variable_rules(font, constants):
    builder = OnlineVarStoreBuilder(["wght"])
    builder.setSupports([{"wght": (-1, -1, 0)}, {"wght": (0, 1, 1)}])
    rule_idx = builder.storeDeltas([-29, 27])
    marks = sorted(
        {
            name
            for code, name in font.getBestCmap().items()
            if unicodedata.category(chr(code)).startswith("M")
        }
    )
    addOpenTypeFeaturesFromString(
        font,
        "table GDEF { GlyphClassDef , , [" + " ".join(marks) + "], ; } GDEF;",
        tables=["GDEF"],
    )
    table = font["GDEF"].table
    table.Version = 0x00010003
    table.VarStore = builder.finish()
    for key in constants:
        if key.endswith("RuleThickness") and key != "RadicalRuleThickness":
            record = getattr(font["MATH"].table.MathConstants, key)
            record.DeviceTable = buildVarDevTable(rule_idx)


class SubsetLayoutTable(Protocol):
    """Methods installed on GSUB by fontTools.subset."""

    def prune_pre_subset(self, font, options: Options) -> bool: ...
    def prune_lookups(self) -> None: ...


def build(output: Path, *, text_italic=False):
    font = load_font(ITALIC_BASE if text_italic else BASE)
    if text_italic:
        prepare_text_italic(font)
    else:
        freeze_book_forms(font, UPRIGHT_BOOK_FEATURES)
    font.flavor = None
    keep_features = tuple(
        r.FeatureTag
        for r in font["GSUB"].table.FeatureList.FeatureRecord
        if not r.FeatureTag.startswith("cv")
    )
    gsub = cast("SubsetLayoutTable", font["GSUB"])
    gsub.prune_pre_subset(font, Options(layout_features=keep_features))
    gsub.prune_lookups()
    font["name"].removeUnusedNames(font)
    glyf = font["glyf"]
    variations = font["gvar"].variations
    metrics = font["hmtx"]
    order = font.getGlyphOrder().copy()
    cmap = dict(font.getBestCmap() or {})
    extra = {}
    vertical, horizontal, assemblies, accents, corrections = {}, {}, {}, {}, {}

    def add(
        name,
        paths,
        width,
        advance=CELL,
        part_height=None,
        root_spec: tuple[str, int, str] | None = None,
        fill_closed=False,
        fixed_ink_height=None,
        display_operator=False,
    ):
        if root_spec is not None:
            return install(
                name,
                radical_glyph(*root_spec, ROOT_RULES[0]),
                radical_glyph(*root_spec, ROOT_RULES[1]),
                radical_glyph(*root_spec, ROOT_RULES[2]),
                advance,
            )
        plan = stroke_plan(paths, width * 0.725, fill_closed=fill_closed)

        def draw(diameter):
            master_plan = plan
            if fixed_ink_height is not None and diameter != width:
                # Browsers can skip a MATH size when a lighter pen makes its
                # ink shorter than the target. Fit the spine before stroking.
                scale = (fixed_ink_height - diameter) / (fixed_ink_height - width)
                master_plan = [
                    (
                        op,
                        [
                            (complex(p.real, AXIS + (p.imag - AXIS) * scale), n)
                            for p, n in pairs
                        ],
                    )
                    for op, pairs in plan
                ]
            glyph = stroke(master_plan, diameter)
            if part_height is not None:
                for i in range(len(glyph.coordinates)):
                    x, y = cast("tuple[float,float]", glyph.coordinates[i])
                    glyph.coordinates[i] = (x, max(0, min(part_height, y)))
            return glyph

        thin, regular, heavy = draw(width * 0.47), draw(width), draw(width * 1.45)
        if display_operator:
            if fixed_ink_height is None:
                bottom, top = regular.coordinates.calcIntBounds()[1::2]
            else:
                bottom = AXIS - fixed_ink_height // 2
                top = bottom + fixed_ink_height
            for master in (thin, regular, heavy):
                inset_display_ink(master, advance, bottom, top)
        return install(name, thin, regular, heavy, advance)

    def install(name, thin, center, heavy, advance, fit_cell=False):
        if fit_cell:
            for master in (thin, center, heavy):
                fit_letter_cell(master, advance)
        if name not in glyf:
            order.append(name)
        glyf[name] = center
        center.recalcBounds(glyf)
        metrics[name] = (advance, center.xMin)
        variations[name] = []
        for master, support in ((thin, (-1, -1, 0)), (heavy, (0, 1, 1))):
            if (
                master.endPtsOfContours != center.endPtsOfContours
                or master.flags != center.flags
            ):
                raise ValueError(f"Incompatible stroke topology for {name}")
            difference = master.coordinates - center.coordinates
            if difference is NotImplemented:
                raise ValueError(f"Incompatible stroke masters for {name}")
            delta = [difference[i] for i in range(len(difference))]
            variations[name].append(
                TupleVariation({"wght": support}, delta + [(0, 0)] * 4)
            )
        return name

    def install_upright_letters(source, names):
        upright_masters = [
            source.getGlyphSet(location={"wght": w}) for w in (100, 400, 800)
        ]
        for letter in "chmnt":
            thin, center, heavy = [
                shape_book_letter(glyphs, letter, letter, "l", italic=False)
                for glyphs in upright_masters
            ]
            install(names[ord(letter)], thin, center, heavy, CELL)

    if not text_italic:
        install_upright_letters(font, cmap)
    else:
        masters = [font.getGlyphSet(location={"wght": w}) for w in (100, 400, 800)]
        for char in ITALIC_ARROW_DINGBATS:
            name = cmap[ord(char)]
            thin, center, heavy = [master_glyph(glyphs, name) for glyphs in masters]
            install(name, thin, center, heavy, CELL, fit_cell=True)

    drawings = json.loads((SOURCE / "strokes.json").read_text())
    lettering = letters(SOURCE)
    arrow_drawings = read_symbols(SOURCE / "arrows.txt", scale=1)
    arrow_drawings.update(read_symbols(SOURCE / "arrow-heads.txt", scale=1))
    arrow_keys = arrow_drawings.keys()
    lettering.update(read_symbols(SOURCE / "symbols.txt", scale=10))
    filled_symbols = read_symbols(SOURCE / "filled-symbols.txt", scale=10)
    symbols, solid_geometry = geometric_drawings()
    symbols.update(apl_drawings())
    symbols.update(read_symbols(SOURCE / "technical-symbols.txt", scale=10))
    symbols.update(read_symbols(SOURCE / "misc-symbols.txt", scale=10))
    symbols.update(relation_drawings())
    filled_symbols.update(solid_geometry)
    symbols.update(filled_symbols)
    lettering.update(symbols)
    lettering.update(arrow_drawings)
    operators, display_drawings = operator_drawings(SOURCE)
    aliases = Counter(cmap.values())
    for char, drawing in operators.items():
        key = f"{ord(char):04X}"
        lettering[key] = drawing
        drawings.setdefault(key, {"v": False, "h": False})
        if char in display_drawings:
            drawings[key]["v"] = True
    for key in lettering:
        if int(key, 16) not in cmap or int(key, 16) >= 0x2100:
            drawings.setdefault(key, {"v": False, "h": False})
    # The divisibility operators share the scalable single and double bars.
    for char in FENCES:
        drawings.setdefault(
            f"{ord(char):04X}",
            {"paths": [[[300, 0], [300, 700]]], "v": True, "h": False},
        )
    bold_bases = bold_math_bases()
    normal_bases = normal_text_bases()
    italic_bases = math_italic_bases()
    handwritten = read_alphabet(SOURCE / "script.txt")
    fraktur = read_alphabet(SOURCE / "fraktur.txt")
    with load_font(ITALIC_BASE) as italic:
        native = dict(alphabet_masters(italic, handwritten, fraktur))
        freeze_book_forms(italic)
        text_forms = copy_text_glyphs(italic, font, order, italic_bases, "mathItalic")
    for key in native:
        drawings.setdefault(key, {})
    for key, entry in sorted(drawings.items()):
        code = int(key, 16)
        if (
            code in (0xFF5B, 0xFF5D)
            or code in COMPOSED_SYMBOLS
            or code in normal_bases
            or code in bold_bases
            or chr(code) in TURNED_BASES
        ):
            continue
        if code in italic_bases:
            if key in native:
                thin, center, heavy = native[key]
                install(text_forms[code], thin, center, heavy, CELL)
                if text_italic:
                    install(cmap[italic_bases[code]], thin, center, heavy, CELL)
            continue
        char = chr(code)
        name = cmap.get(code, f"math{key}")
        if aliases[name] > 1 and (
            char in operators or key in symbols or key in arrow_keys
        ):
            name = f"math{key}"
        if key in native:
            thin, center, heavy = native[key]
            mapping = unicodedata.decomposition(char).split()
            base = chr(int(mapping[1], 16)) if mapping else char
            style = unicodedata.name(char)
            script = "SCRIPT" in style
            blackletter = "FRAKTUR" in style or "BLACK-LETTER" in style
            install(
                name,
                thin,
                center,
                heavy,
                CELL,
                script or blackletter or char in handwritten,
            )
            extra[code] = name
            if (
                0x2135 <= code <= 0x2138
                or blackletter
                or (script and base in handwritten)
            ):
                accents[name] = CELL // 2
            else:
                accents[name] = 325
                corrections[name] = max(26, center.xMax - CELL)
            continue
        mark = unicodedata.category(char).startswith("M")
        paths, width = lettering[key] if key in lettering else fit(entry["paths"], char)
        solid = solid_symbol(unicodedata.name(char, ""))
        if solid is not None:
            paths, width = solid
        fill_closed = key in filled_symbols or solid is not None
        root = char in ROOTS
        constructed = char in FENCES or root
        height = 750 if root else 1040
        if char == "√":
            height = SQRT_BASE_HEIGHT
        if constructed:
            width = ROOT_RULES[1] if root else 68 if char in "⟦⟧" else 90
            if not root:
                paths = transform(
                    fence(char, height),
                    lambda p, height=height: p + 1j * (AXIS - height / 2),
                )
        if char == "⎯":
            # Some layout engines use this encoded rule for arrow assemblies.
            install(
                name, arrow_extender(30), arrow_extender(64), arrow_extender(92), CELL
            )
            extra[code] = name
        elif (
            code not in cmap
            or key in arrow_keys
            or key in symbols
            or char in operators
            or root
            or (
                0x2100 <= code <= 0x214F
                and unicodedata.decomposition(char).startswith("<font>")
            )
        ):
            add(
                name,
                paths,
                width,
                0 if mark else CELL,
                root_spec=(char, height, "whole") if root else None,
                fill_closed=fill_closed,
            )
            extra[code] = name
        if char == "√":
            # Text shaping uses the axis-centred sign. Native radical layout
            # starts from the cmap glyph and stretches its MATH assembly.
            text_name = add(
                f"{name}.text", paths, width, root_spec=(char, 750, "whole")
            )
            gsub_table = font["GSUB"].table
            lookup = buildLookup([buildSingleSubstSubtable({name: text_name})])
            lookups = gsub_table.LookupList
            for feature in gsub_table.FeatureList.FeatureRecord:
                if feature.FeatureTag == "ccmp":
                    feature.Feature.LookupListIndex.append(len(lookups.Lookup))
                    feature.Feature.LookupCount = len(feature.Feature.LookupListIndex)
            lookups.Lookup.append(lookup)
            lookups.LookupCount = len(lookups.Lookup)
        if entry["v"] or constructed or char in VERTICAL_ARROWS:
            g = glyf[name]
            # Integral records use ink extents. TrueType control points can
            # extend past a hook and otherwise change MathML size selection.
            integral = char in INTEGRALS
            sizes = [(name, INTEGRAL_HEIGHTS[0] if integral else g.yMax - g.yMin)]
            variants = display_variants(char, display_drawings.get(char, ()))
            for index, (advance, drawing) in enumerate(variants, start=1):
                fixed_height = None
                if advance > 2 * CELL:
                    low, high = path_bounds(drawing)[1::2]
                    fixed_height = round(high - low + width)
                elif integral and index >= len(INTEGRAL_OPTICAL_HEIGHTS):
                    fixed_height = INTEGRAL_HEIGHTS[index]
                variant = add(
                    f"{name}.display{index}",
                    drawing,
                    width,
                    advance=advance,
                    fill_closed=fill_closed,
                    display_operator=True,
                    fixed_ink_height=fixed_height,
                )
                g = glyf[variant]
                sizes.append(
                    (variant, INTEGRAL_HEIGHTS[index] if integral else g.yMax - g.yMin)
                )
            heights = ROOT_HEIGHTS if root else (1200, 1600, 2100, 2800, 3800, 5200)
            tall_operator = char in TALL_OPERATORS
            if tall_operator:
                heights = TALL_OPERATOR_HEIGHTS
            elif char in display_drawings or char == "√":
                heights = ()
            for h in heights:
                if h <= sizes[-1][1]:
                    continue
                if tall_operator:
                    drawing = tall_operator_drawing(
                        char, display_drawings[char][-1], h, width
                    )
                elif root:
                    drawing = paths
                elif constructed:
                    drawing = transform(
                        fence(char, h), lambda p, h=h: p + 1j * (AXIS - h / 2)
                    )
                else:
                    drawing = resized(paths, h, False, width, arrow=key in arrow_keys)
                variant = add(
                    f"{name}.v{h}",
                    drawing,
                    width,
                    advance=2 * CELL if tall_operator else CELL,
                    root_spec=(char, h, "whole") if root else None,
                    fill_closed=fill_closed,
                    fixed_ink_height=h if tall_operator else None,
                    display_operator=tall_operator,
                )
                g = glyf[variant]
                sizes.append((variant, h if tall_operator else g.yMax - g.yMin))
            vertical[name] = sizes
            if constructed and char not in "<>⟨⟩":
                pieces = (
                    ("bottom", "ext", "middle", "ext", "top")
                    if char in "{}"
                    else ("bottom", "ext", "top")
                )
                records = []
                for part in pieces:
                    gn = f"{name}.{part}"
                    if char == "√":
                        length, overlap = SQRT_PARTS[part], SQRT_OVERLAP
                    elif root:
                        length, overlap = ROOT_PARTS[part], ROOT_OVERLAP
                    else:
                        length, overlap = 600, 130
                    if gn not in glyf:
                        drawing = paths if root else fence(char, length, part)
                        add(
                            gn,
                            drawing,
                            width,
                            part_height=length,
                            root_spec=(char, length, part) if root else None,
                        )
                    records.append(
                        (
                            gn,
                            int(part == "ext"),
                            0 if part == "bottom" else overlap,
                            0 if part == "top" else overlap,
                            length,
                        )
                    )
                assemblies[name] = (records, 0)
                if char == "√":
                    # Some engines shape the base before querying MATH.
                    vertical[f"{name}.text"] = sizes
                    assemblies[f"{name}.text"] = assemblies[name]
        if entry["h"] or char in HORIZONTAL_ARROWS:
            if code in (0x302, 0x30C):
                sign = 1 if code == 0x302 else -1
                paths = [[-510 + 650j, -300 + 1j * (650 + sign * 145), -90 + 650j]]
                width = 58
            elif code in (0x303, 0x330):
                paths = read_path("M5 65 Q16 81 30 69 Q45 57 55 73")
                if code == 0x330:
                    paths = transform(paths, lambda p: p - 860j)
                width = 58
            sizes = [(name, min(CELL, max(1, glyf[name].xMax - glyf[name].xMin)))]
            widths = (
                (2 * CELL,)
                if char in operators
                else (600, 900, 1350, 2000, 3000, 4500, 6500)
            )
            for w in widths:
                inset_diameter = width
                if char in operators:
                    inset_diameter = width * 1.45 + 24
                elif key in arrow_keys:
                    inset_diameter = width * 1.45
                variant = add(
                    f"{name}.h{w}",
                    resized(paths, w, True, inset_diameter, arrow=key in arrow_keys),
                    width,
                    w,
                    fill_closed=fill_closed,
                )
                accents[variant] = w / 2
                ink_width = glyf[variant].xMax - glyf[variant].xMin
                sizes.append((variant, ink_width if char in operators else w))
            horizontal[name] = sizes
        if not mark:
            accents[name] = 325 if "ITALIC" in unicodedata.name(char, "") else 300
            if "ITALIC" in unicodedata.name(char, ""):
                corrections[name] = 26
        elif name in horizontal:
            accents[name] = (glyf[name].xMin + glyf[name].xMax) / 2

    # Resolve generated Greek variants and upright nabla before assigning
    # the italic text cmap. All styles of sans-serif share these same bases.
    upright_bases = set(normal_bases.values())
    upright_bases.update(map(ord, "<>?"))
    upright_bases.update(
        base
        for base in bold_bases.values()
        if not unicodedata.decomposition(chr(base)).startswith("<font>")
    )
    plain_names = {base: extra.get(base) or cmap[base] for base in upright_bases}
    with load_font(BASE) as upright:
        add_fraktur_dots(font, upright, order, extra)
        if text_italic:
            freeze_book_forms(upright, UPRIGHT_BOOK_FEATURES)
            native_bases = {base: base for base in plain_names if base not in extra}
            plain_names.update(
                copy_text_glyphs(upright, font, order, native_bases, "mathUpright")
            )
            install_upright_letters(upright, plain_names)
            # Native geometric siblings of the constructed operators use the
            # same upright forms in both faces. Fences retain their own variants.
            native_operators = {
                code: code
                for code in range(0x2208, 0x2300)
                if code in cmap and code not in extra and chr(code) not in FENCES
            }
            extra.update(
                copy_text_glyphs(upright, font, order, native_operators, "mathUpright")
            )
    extra.update({code: plain_names[base] for code, base in normal_bases.items()})

    # Some Greek symbols are drawn by the companion itself. Their math and
    # text code points share that generated glyph in both faces.
    for code, base in italic_bases.items():
        name = text_forms.get(code) or extra.get(base) or cmap[base]
        if chr(base) in operators:
            # Mathematical italic nabla follows the text italic face at every weight.
            paths, width = operators[chr(base)]
            # Anchor at the top bar so both ends stay inside the italic cell.
            top = max(p.imag for p in points(paths))
            slanted = transform(paths, lambda p, top=top: p + 0.177 * (p.imag - top))
            add(name, slanted, width)
            if text_italic:
                extra[base] = name
        extra[code] = name
        accents[name] = 325
        corrections[name] = max(26, glyf[name].xMax - CELL)

    add_composed_symbols(font, order, cmap, extra, plain_names, accents)
    add_turned_glyphs(font, order, cmap, extra, accents)

    # This base has an empty advance variation store. Phantom points carry
    # the fixed advances, including the wider, unencoded horizontal variants.
    if all(
        not any(row)
        for block in font["HVAR"].table.VarStore.VarData
        for row in block.Item
    ):
        del font["HVAR"]
    font.setGlyphOrder(order.copy())
    # Flatten composites at Bold so their component outlines also stay fixed.
    bold_glyphs = font.getGlyphSet(location={"wght": 700})
    frozen_names = {}
    for code, base in bold_bases.items():
        source = plain_names.get(base) or extra.get(base) or cmap[base]
        if source in frozen_names:
            extra[code] = frozen_names[source]
            continue
        name = f"math{code:04X}"
        frozen_names[source] = name
        glyph = master_glyph(bold_glyphs, source)
        glyph.recalcBounds(glyf)
        glyf[name] = glyph
        metrics[name] = (metrics[source][0], glyph.xMin)
        variations[name] = []
        order.append(name)
        extra[code] = name
        accents[name] = accents.get(source, CELL // 2)
        if source in corrections:
            corrections[name] = max(26, glyph.xMax - CELL)

    # Keep bold italic h in the text alphabet. The Planck symbol uses script h.
    extra[0x210E] = extra[ord("\N{MATHEMATICAL SCRIPT SMALL H}")]

    for combining, spacing in (
        ("\u0302", "^\u02c6"),
        ("\u0303", "~\u02dc"),
        ("\u030c", "ˇ"),
        ("\u0305", "¯ˉ‾"),
        ("\u0332", "_"),
    ):
        base = extra.get(ord(combining)) or cmap.get(ord(combining))
        for alias in spacing:
            glyph = extra.get(ord(alias)) or cmap.get(ord(alias))
            if glyph and base in horizontal:
                horizontal[glyph] = [
                    (glyph, glyf[glyph].xMax - glyf[glyph].xMin),
                    *horizontal[base][1:],
                ]
    # Mathematical format controls are invisible. Width-compatibility
    # characters share the corresponding Maple cell in this monospace family.
    for code in range(0x2061, 0x2065):
        extra[code] = cmap[0x200B]
    for alias, base in SANS_SERIF_ARROW_BASES.items():
        extra[ord(alias)] = extra.get(ord(base)) or cmap[ord(base)]
    for code in range(0xFF00, 0xFFF0):
        mapping = unicodedata.decomposition(chr(code)).split()
        if len(mapping) == 2 and mapping[0] in ("<wide>", "<narrow>"):
            plain = int(mapping[1], 16)
            if (
                unicodedata.category(chr(plain)) == "Sm" or code in (0xFF5B, 0xFF5D)
            ) and plain in cmap:
                extra.setdefault(code, extra.get(plain, cmap[plain]))
    font.setGlyphOrder(order)
    for table in font["cmap"].tables:
        if table.isUnicode() and table.format in (4, 12):
            table.cmap.update(
                {c: n for c, n in extra.items() if table.format == 12 or c < 65536}
            )
    regular = font.getGlyphSet()
    for code, name in (font.getBestCmap() or {}).items():
        if is_pictorial_symbol(code):
            # A composite can inherit weight changes from its components.
            if glyf[name].isComposite():
                glyf[name] = master_glyph(regular, name)
            variations[name] = []

    constants = json.loads((SOURCE / "constants.json").read_text())
    constants.update(
        AxisHeight=AXIS,
        AccentBaseHeight=550,
        FlattenedAccentBaseHeight=730,
        DisplayOperatorMinHeight=1250,
        DelimitedSubFormulaMinHeight=1350,
        RadicalExtraAscender=64,
        RadicalKernAfterDegree=-150,
        ScriptPercentScaleDown=72,
        ScriptScriptPercentScaleDown=56,
    )
    for key in constants:
        if key.endswith("RuleThickness"):
            constants[key] = ROOT_BAR if key == "RadicalRuleThickness" else 56
    buildMathTable(
        font,
        constants,
        corrections,
        accents,
        set(vertical),
        minConnectorOverlap=75,
        vertGlyphVariants=vertical,
        horizGlyphVariants=horizontal,
        vertGlyphAssembly=assemblies,
    )
    variable_rules(font, constants)
    names = font["name"]
    family_ids = {1, 3, 4, 6, 16, 21, 25}
    family_ids.update(instance.postscriptNameID for instance in font["fvar"].instances)
    for rec in names.names:
        value = rec.toUnicode()
        if rec.nameID in family_ids:
            rec.string = value.replace("Maple Mono", "Maple Mono Math").replace(
                "MapleMono", "MapleMonoMath"
            )
        elif rec.nameID == 0:
            rec.string = (
                value + "; Math stroke references copyright 2022 Google LLC. "
                "GFS Neohellenic Math copyright 2016 George D. Matthiopoulos - GFS. "
                "MATH table and spacing copyright 2016 Antonis Tsolomitis, "
                "University of the Aegean, Department of Mathematics."
            )
    font["OS/2"].recalcUnicodeRanges(font)
    output.parent.mkdir(parents=True, exist_ok=True)
    font.save(output)
    write_specimen_data(font, output.with_suffix(".specimen.json"))
    font.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--italic-output", type=Path)
    args = parser.parse_args()
    build(args.output)
    italic_output = args.italic_output or args.output.with_name(
        args.output.stem.replace("[wght]", "") + "-Italic[wght]" + args.output.suffix
    )
    build(italic_output, text_italic=True)
