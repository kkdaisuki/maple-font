"""Export the OpenType data used by the interactive MathML specimen."""

import json
import unicodedata
from collections import defaultdict

from fontTools.unicodedata import block
from fontTools.varLib.varStore import VarStoreInstancer


def alphabet(char):
    name = unicodedata.name(char, "").removeprefix("MATHEMATICAL ")
    if not (0x1D400 <= ord(char) <= 0x1D7FF or 0x2100 <= ord(char) <= 0x214F):
        return None
    for style in (
        "SANS-SERIF BOLD ITALIC",
        "SANS-SERIF BOLD",
        "SANS-SERIF ITALIC",
        "SANS-SERIF",
        "BOLD ITALIC",
        "BOLD SCRIPT",
        "BOLD FRAKTUR",
        "DOUBLE-STRUCK",
        "MONOSPACE",
        "SCRIPT",
        "FRAKTUR",
        "BLACK-LETTER",
        "BOLD",
        "ITALIC",
    ):
        if name.startswith(style + " "):
            return style.replace("BLACK-LETTER", "FRAKTUR").title()
    return "Italic" if char == "\N{PLANCK CONSTANT}" else None


def write_specimen_data(font, output):
    cmap = font.getBestCmap()
    math = font["MATH"].table
    blocks = defaultdict(list)
    alphabets = defaultdict(list)
    for code in sorted(cmap):
        char = chr(code)
        blocks[block(char)].append(char)
        style = alphabet(char)
        if style:
            alphabets[style].append(char)

    variants = {}
    operators = []
    for direction, prefix in (("vertical", "Vert"), ("horizontal", "Horiz")):
        coverage = getattr(math.MathVariants, prefix + "GlyphCoverage").glyphs
        constructions = getattr(math.MathVariants, prefix + "GlyphConstruction")
        by_glyph = dict(zip(coverage, constructions, strict=True))
        entries = {}
        for code, glyph in sorted(cmap.items()):
            if glyph not in by_glyph:
                continue
            construction = by_glyph[glyph]
            records = construction.MathGlyphVariantRecord
            assembly = construction.GlyphAssembly
            entries[chr(code)] = {
                "sizes": [record.AdvanceMeasurement for record in records],
                "parts": [part.glyph for part in assembly.PartRecords]
                if assembly
                else [],
            }
            # Maple's display operators have two-cell vertical variants.
            if direction == "vertical" and any(
                font["hmtx"][record.VariantGlyph][0] == 2 * font["hmtx"][glyph][0]
                for record in records[1:]
            ):
                operators.append(chr(code))
        variants[direction] = entries

    names = font["name"]
    hhea = font["hhea"]
    os2 = font["OS/2"]
    axis = next(axis for axis in font["fvar"].axes if axis.axisTag == "wght")
    constants = {}
    store = VarStoreInstancer(font["GDEF"].table.VarStore, font["fvar"].axes)
    for key, record in vars(math.MathConstants).items():
        value = getattr(record, "Value", record)
        device = getattr(record, "DeviceTable", None)
        limits = []
        if device and device.DeltaFormat == 0x8000:
            index = (device.StartSize << 16) | device.EndSize
            for location in (-1, 1):
                store.setLocation({"wght": location})
                limits.append(round(record.Value + store[index]))
        constants[key] = {"default": value, "limits": limits}

    data = {
        "info": {
            "Full name": names.getDebugName(4),
            "PostScript name": names.getDebugName(6),
            "Version": names.getDebugName(5),
            "Units per em": font["head"].unitsPerEm,
            "Weight (minimum / default / maximum)": f"{axis.minValue:g} / {axis.defaultValue:g} / {axis.maxValue:g}",
            "hhea ascent / descent / line gap": f"{hhea.ascent} / {hhea.descent} / {hhea.lineGap}",
            "OS/2 typo ascent / descent / line gap": f"{os2.sTypoAscender} / {os2.sTypoDescender} / {os2.sTypoLineGap}",
            "OS/2 Windows ascent / descent": f"{os2.usWinAscent} / {os2.usWinDescent}",
            "Minimum connector overlap": math.MathVariants.MinConnectorOverlap,
            "Encoded code points": len(cmap),
        },
        "constants": constants,
        "variants": variants,
        "operators": "".join(operators),
        "ssty": any(
            record.FeatureTag == "ssty"
            for record in font["GSUB"].table.FeatureList.FeatureRecord
        ),
        "alphabets": {
            style: "".join(
                sorted(chars, key=lambda c: unicodedata.normalize("NFKD", c))
            )
            for style, chars in alphabets.items()
        },
        "characterNames": {
            char: unicodedata.name(char, cmap[ord(char)])
            for chars in blocks.values()
            for char in chars
        },
        "blocks": {name: "".join(chars) for name, chars in blocks.items()},
    }
    output.write_text(json.dumps(data, ensure_ascii=True) + "\n", encoding="utf-8")
