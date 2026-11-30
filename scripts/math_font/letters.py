"""Read the hand-lettered alphabets. Coordinates are ten font units per grid step."""

import unicodedata
from copy import deepcopy

from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path

from scripts.math_font.pen import Curve, Paths, transform

DOUBLE_STRUCK_WIDTH = 46


def read_path(source, scale=10):
    pen = RecordingPen()
    parse_path(source, pen)
    paths: list[Curve] = []
    cursor = 0j
    for op, args in pen.value:
        pts = tuple(complex(*p) * scale for p in args)
        if op == "moveTo":
            cursor = pts[0]
            paths.append(Curve(cursor, []))
        elif op in ("lineTo", "qCurveTo", "curveTo"):
            if any(p != cursor for p in pts):
                paths[-1].segments.append((cursor, *pts))
            cursor = pts[-1]
        elif op == "closePath":
            if cursor != paths[-1].start:
                paths[-1].segments.append((cursor, paths[-1].start))
            paths[-1].closed = True
        elif op != "endPath":
            raise ValueError(f"Unsupported pen command {op}")
    return paths


def read_symbols(source, scale):
    drawings = {}
    for line in source.read_text().splitlines():
        key, width, path = line.split(" ", 2)
        drawings[key] = (read_path(path, scale=scale), int(width))
    return drawings


def read_alphabet(path):
    alphabet = {}
    for line in path.read_text().splitlines():
        letter, drawing = line.split(" ", 1)
        alphabet[letter] = read_path(drawing)
    return alphabet


def normal_text_bases():
    """Unicode mathematical alphabets that use the regular upright text face."""
    return {
        code: int(unicodedata.decomposition(chr(code)).split()[1], 16)
        for code in range(0x1D400, 0x1D800)
        if unicodedata.name(chr(code), "").startswith(
            ("MATHEMATICAL MONOSPACE ", "MATHEMATICAL SANS-SERIF ")
        )
    }


def bold_math_bases():
    """Pair encoded bold characters with their regular text or math alphabet."""
    # Unicode places some script, Fraktur and italic letters in Letterlike Symbols.
    regular = {"ITALIC SMALL H": 0x210E}
    bold = {}
    for code in (*range(0x2100, 0x2150), *range(0x1D400, 0x1D800)):
        name = unicodedata.name(chr(code), "").removeprefix("MATHEMATICAL ")
        if "BOLD" in name:
            bold[code] = name
        elif name:
            regular[name.replace("BLACK-LETTER", "FRAKTUR")] = code

    result = {}
    for code, name in bold.items():
        style = name.replace("BOLD ", "")
        if style.startswith(("SCRIPT ", "FRAKTUR ", "ITALIC ")):
            result[code] = regular[style]
        else:
            # All sans-serif styles use the companion's upright text forms.
            result[code] = int(unicodedata.decomposition(chr(code)).split()[1], 16)
    return result


def letters(source):
    alphabets = {
        style: read_alphabet(source / f"{style}.txt") for style in ("double", "greek")
    }
    result: dict[str, tuple[Paths, float]] = {
        f"{ord(char):04X}": (paths, 77) for char, paths in alphabets["greek"].items()
    }
    for code in (*range(0x2100, 0x2150), *range(0x1D400, 0x1D800)):
        char = chr(code)
        mapping = unicodedata.decomposition(char).split()
        if mapping[:1] != ["<font>"]:
            continue
        name = unicodedata.name(char)
        if "SANS-SERIF" in name or "BOLD" in name:
            continue
        letter = chr(int(mapping[1], 16))
        if letter in alphabets["greek"] and code >= 0x1D6A8:
            style = "greek"
        elif "DOUBLE-STRUCK" in name:
            style = "double"
        else:
            continue
        if letter in alphabets[style]:
            paths = alphabets[style][letter]
            if style == "greek" and "ITALIC" in name:
                paths = transform(paths, lambda p: p + 0.15 * (p.imag - 270))
            elif "ITALIC" in name:
                paths = transform(
                    paths, lambda p: complex(45 + 0.85 * p.real + 0.12 * p.imag, p.imag)
                )
            width = {"double": DOUBLE_STRUCK_WIDTH, "greek": 77}[style]
            if style == "double" and letter in "MW":
                width = 42
            result[f"{code:04X}"] = (paths, width)
    return result


def add_fraktur_dots(font, upright, order, cmap):
    """Combine the Fraktur stems with Maple's upright, variable tittle."""
    glyf = font["glyf"]
    metrics = font["hmtx"]
    variations = font["gvar"].variations
    for code, base in ((0x1D526, "i"), (0x1D527, "j")):
        name = cmap[code]
        stem = name + ".stem"
        glyf[stem] = glyf[name]
        metrics[stem] = metrics[name]
        variations[stem] = variations[name]
        order.append(stem)

        composite = deepcopy(upright["glyf"][base])
        body, dot = composite.components
        body.glyphName = stem
        source_dot = dot.glyphName
        dot.glyphName = "fraktur." + source_dot
        if dot.glyphName not in glyf:
            glyf[dot.glyphName] = upright["glyf"][source_dot]
            metrics[dot.glyphName] = upright["hmtx"][source_dot]
            variations[dot.glyphName] = upright["gvar"].variations[source_dot]
            order.append(dot.glyphName)
        glyf[name] = composite
        composite.recalcBounds(glyf)
        metrics[name] = (metrics[stem][0], composite.xMin)
        variations[name] = upright["gvar"].variations[base]
