# /// script
# requires-python = ">=3.12"
# dependencies = ["fonttools[woff]==4.63.0", "pillow==13.0.0", "scikit-image==0.26.0", "scipy==1.18.1", "numpy>=2,<3"]
# ///
"""Refresh the editable pen drawings from Noto Sans Math 3.000 and Maple Mono."""

import argparse
import json
import tempfile
import unicodedata
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from fontTools.unicodedata import block
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, find_objects, gaussian_filter1d, label
from skimage.measure import approximate_polygon
from skimage.morphology import skeletonize

HERE = Path(__file__).resolve().parent
PPEM = 200


def traces(mask, *, round_terminals=False):
    """Walk each edge once, keeping detached dots, cycles and branch junctions."""
    distances = distance_transform_edt(mask)
    if round_terminals:
        # Round off the corners of the reference nib before skeletonization.
        # Keep thin details (arrowheads and secondary strokes) at their own radius.
        medial = skeletonize(mask)
        radius = max(1, int(np.quantile(distances[medial], 0.22) * 0.78))
        core = distances > radius
        if core.any():
            mask = mask & (distance_transform_edt(~core) <= radius + 0.5)
    pixels = set(map(tuple, np.argwhere(skeletonize(mask)).tolist()))
    edges = {}
    for y, x in pixels:
        edges[y, x] = sorted(
            (y + dy, x + dx)
            for dy in (-1, 0, 1)
            for dx in (-1, 0, 1)
            if (dy or dx)
            and (y + dy, x + dx) in pixels
            and not (dy and dx and ((y + dy, x) in pixels or (y, x + dx) in pixels))
        )
    seen = set()
    for start in sorted(pixels, key=lambda p: (len(edges[p]) == 2, p)):
        if not edges[start]:
            yield np.array([start])
        for end in edges[start]:
            if (start, end) in seen:
                continue
            line = [start, end]
            seen.update(((start, end), (end, start)))
            while len(edges[end]) == 2:
                other = next(p for p in edges[end] if p != line[-2])
                if (end, other) in seen:
                    break
                line.append(other)
                seen.update(((end, other), (other, end)))
                end = other
            # Ignore raster corner spurs but keep an isolated short stroke or dot.
            if (
                len(line)
                < max(distances[start], distances[end])
                * (1.8 if round_terminals else 1.25)
                and min(len(edges[start]), len(edges[end])) == 1
                and max(len(edges[start]), len(edges[end])) > 2
            ):
                continue
            smooth = gaussian_filter1d(
                np.array(line, dtype=float), 1.4, axis=0, mode="nearest"
            )
            smooth[[0, -1]] = line[0], line[-1]
            yield approximate_polygon(smooth, tolerance=0.45)


def drawing(font, char):
    x0, y0, x1, y1 = font.getbbox(char, anchor="ls")
    raster = Image.new("L", (x1 - x0 + 8, y1 - y0 + 8))
    ImageDraw.Draw(raster).text(
        (4 - x0, 4 - y0), char, anchor="ls", font=font, fill=255
    )
    return [
        np.rint((p[:, ::-1] + [x0 - 4, y0 - 4]) * [1000 / PPEM, -1000 / PPEM])
        .astype(int)
        .tolist()
        for p in traces(np.asarray(raster) > 100)
    ]


def refresh(reference):
    with tempfile.TemporaryDirectory() as temp:
        sources = [reference]
        for style in ("", "-Italic"):
            font = TTFont(
                HERE.parents[1] / f"woff2/variable/MapleMono{style}[wght]-VF.woff2"
            )
            font.flavor = None
            target = Path(temp) / f"Maple{style}.ttf"
            font.save(target)
            sources.append(target)
        fonts = [TTFont(path) for path in sources]
        faces = [
            ImageFont.truetype(str(path), PPEM, layout_engine=ImageFont.Layout.BASIC)
            for path in sources
        ]
        noto, maple, italic = [f.getBestCmap() for f in fonts]
        variants = fonts[0]["MATH"].table.MathVariants
        vertical = set(variants.VertGlyphCoverage.glyphs)
        horizontal = set(variants.HorizGlyphCoverage.glyphs)
        data = {}
        for code, glyph in sorted(noto.items()):
            char = chr(code)
            if code == 0x01B5 or block(char).startswith("Arabic"):
                continue
            name = unicodedata.name(char, "")
            if not name or unicodedata.category(char)[0] in "CZ":
                continue
            if (
                code in maple
                and glyph not in vertical | horizontal
                and not (
                    0x2100 <= code <= 0x214F
                    and unicodedata.decomposition(char).startswith("<font>")
                )
            ):
                continue
            style = unicodedata.decomposition(char).split()
            if (
                style[:1] == ["<font>"]
                and chr(int(style[1], 16)).isascii()
                and any(
                    tag in name
                    for tag in ("SCRIPT", "FRAKTUR", "BLACK-LETTER", "DOUBLE-STRUCK")
                )
            ):
                continue  # Supplied by vector drawings or the native Maple italic outlines.
            face, letter = (1 if code in maple else 0), char
            if (
                style[:1] == ["<font>"]
                and "SCRIPT" not in name
                and "FRAKTUR" not in name
                and "DOUBLE-STRUCK" not in name
                and "BLACK-LETTER" not in name
                and "SANS-SERIF" not in name
            ):
                plain = int(style[1], 16)
                idx = 2 if "ITALIC" in name or code == 0x210E else 1
                if plain in (italic if idx == 2 else maple):
                    face, letter = idx, chr(plain)
            paths = drawing(faces[face], letter)
            if paths:
                data[f"{code:04X}"] = {
                    "paths": paths,
                    "v": glyph in vertical,
                    "h": glyph in horizontal,
                }
        constants = fonts[0]["MATH"].table.MathConstants
        (HERE / "constants.json").write_text(
            json.dumps(
                {k: getattr(v, "Value", v) for k, v in vars(constants).items()},
                indent=2,
            )
            + "\n"
        )
        # One drawing per line keeps individual glyph revisions easy to review.
        (HERE / "strokes.json").write_text(
            "{\n"
            + ",\n".join(
                f'  "{k}": ' + json.dumps(v, separators=(",", ":"))
                for k, v in data.items()
            )
            + "\n}\n"
        )


# Operator coverage of the companion for which GFS supplies outlines.
SMALL_OPERATORS = (
    "+=±×÷∀∃∄∅∆∇∈∉∋∌−∓∔∕∖∗∘∙∞∟∠∧∨∩∪∴∵∶∷∼∾∿≁≈≉≠≡≢≤≥≪≫"  # noqa: RUF001
    "⊂⊃⊄⊅⊆⊇⊍⊎⊓⊔⊕⊖⊗⊙⊞⊟⊠⊡⊢⊣⊤⊥⊻⊼⊽⋄⋅⋆⋈⋮⋯⋰⋱"  # noqa: RUF001
)
LARGE_OPERATORS = "∏∐∑∫∬∭∮∯∰∱∲∳⋀⋁⋂⋃⨀⨁⨂⨃⨄⨅⨆⨇⨈⨉⨊⨋⨌⨍⨎⨏⨐⨑⨒⨓⨔⨕⨖⨗⨘⨙⨚⨛⨜⨝⨞⨠⫼⫿"  # noqa: RUF001


# Straight-sided glyphs retain their corners when the pen changes direction.
ANGULAR_OPERATORS = (
    "+=±×÷∀∃∄∆∇−∓∔∕∖∗∟∠≠≡≢≤≥≪≫⊢⊣⊤⊥⊻⊼⊽⋄⋆⋈"  # noqa: RUF001
    "⊓⊔⊞⊟⊠⊡∧∨∏∐∑⋀⋁⨅⨆⨇⨈⨉⨝⨞⨠⫼⫿"  # noqa: RUF001
)


def star_spines(component):
    # The five long tips of a solid star taper to zero. Thinning its thick
    # hub would prune real arms along with the nib's incidental corner spurs.
    pixels = np.argwhere(component)
    center = pixels.mean(axis=0)
    radii = np.linalg.norm(pixels - center, axis=1)
    tips = np.zeros_like(component)
    tips[tuple(pixels[radii > radii.max() * 0.85].T)] = True
    groups, count = label(tips, structure=np.ones((3, 3)))
    if count != 5:
        raise ValueError("Expected five distinct tips in the GFS star")
    lines = []
    for i in range(1, count + 1):
        arm = np.argwhere(groups == i)
        tip = arm[np.linalg.norm(arm - center, axis=1).argmax()]
        lines.append(np.array([center, tip]))
    return lines


def product_spines(component, inverted):
    # Read the rail at its midpoint and the two stems halfway down. This also
    # retains the short overhangs that thinning can discard as terminal spurs.
    ink = component[::-1] if inverted else component
    h, w = ink.shape
    rail = np.flatnonzero(ink[:, w // 2])
    y = rail.mean()
    row = np.flatnonzero(ink[round(y)])
    radius = len(rail) / 2
    paths = [[[y, row[0] + radius], [y, row[-1] - radius]]]
    stems = np.flatnonzero(ink[h // 2])
    for stem in np.split(stems, np.flatnonzero(np.diff(stems) > 1) + 1):
        x = stem.mean()
        paths.append([[y, x], [h - len(stem) / 2, x]])
    lines = np.array(paths)
    if inverted:
        lines[:, :, 0] = h - 1 - lines[:, :, 0]
    return lines


def operator_mask(face, slot):
    mask, _ = face.getmask2(chr(slot), mode="L")
    return np.array(mask).reshape(mask.size[::-1]) > 127


def integral_times(face, raster):
    # GFS adds two diagonals to the exact outline of its ordinary integral.
    # Subtract that stem and measure opposite tips across the crossing.
    mark = np.argwhere(raster & ~operator_mask(face, ord("∫")))
    center = (mark.min(axis=0) + mark.max(axis=0)) / 2
    tips = []
    for below in (False, True):
        for right in (False, True):
            arm = mark[
                ((mark[:, 0] > center[0]) == below)
                & ((mark[:, 1] > center[1]) == right)
            ]
            radii = np.linalg.norm(arm - center, axis=1)
            tips.append(arm[radii >= np.quantile(radii, 0.92)].mean(axis=0))
    stem = operator_spines(face, ord("∫"), "∫")
    for a, b in ((tips[0], tips[3]), (tips[1], tips[2])):
        stem.append(
            np.rint(np.array([a, b])[:, ::-1] * [1000 / face.size, -1000 / face.size])
            .astype(int)
            .tolist()
        )
    return stem


def operator_spines(face, slot, char):
    raster = operator_mask(face, slot)
    if char == "⨘":
        return integral_times(face, raster)
    components, _ = label(raster, structure=np.ones((3, 3)))
    paths = []
    for index, region in enumerate(find_objects(components), start=1):
        component = components[region] == index
        h, w = component.shape
        if char in "∏∐":
            lines = product_spines(component, char == "∐")
        elif char == "⋆":
            lines = star_spines(component)
        elif component.all() or (max(w, h) > 3 * min(w, h) and component.mean() > 0.70):
            half = min(w, h) / 2
            lines = [np.array([[half, half], [h - half, w - half]])]
        elif (
            min(h, w) >= 0.85 * max(h, w)
            and component.sum() >= 0.68 * w * h
            and component[h // 2, w // 2]
            and distance_transform_edt(np.pad(component, 1)).max() >= 0.44 * min(h, w)
        ):
            lines = [np.array([[(h - 1) / 2, (w - 1) / 2]])]
        else:
            lines = (
                line - 1 for line in traces(np.pad(component, 1), round_terminals=True)
            )
        for line in lines:
            if char in ANGULAR_OPERATORS and len(line) > 2:
                line = approximate_polygon(line, tolerance=6)
            coordinates = np.rint(
                ((line + np.array([region[0].start, region[1].start]))[:, ::-1])
                * [1000 / face.size, -1000 / face.size]
            ).astype(int)
            paths.append(
                [
                    p
                    for j, p in enumerate(coordinates.tolist())
                    if not j or list(coordinates[j - 1]) != p
                ]
            )
    return paths


def refresh_operators(reference):
    with TTFont(reference) as font:
        if font["name"].getDebugName(6) != "GFSNeohellenicMath":
            raise ValueError("Expected GFS Neohellenic Math")
        cmap = font.getBestCmap()
        table = font["MATH"].table.MathVariants
        constructions = dict(
            zip(
                table.VertGlyphCoverage.glyphs, table.VertGlyphConstruction, strict=True
            )
        )
        records = {}
        for char in sorted(SMALL_OPERATORS + LARGE_OPERATORS):
            glyph = cmap[ord(char)]
            sizes = [glyph]
            if char in LARGE_OPERATORS and glyph in constructions:
                sizes.extend(
                    v.VariantGlyph
                    for v in constructions[glyph].MathGlyphVariantRecord
                    if v.VariantGlyph != glyph
                )
            records[char] = sizes
        # Address unencoded MATH variants by glyph name and bypass shaping.
        glyphs = {name: char for char, sizes in records.items() for name in sizes}
        slots = {name: 0xE000 + i for i, name in enumerate(glyphs)}
        for subtable in font["cmap"].tables:
            if subtable.isUnicode() and subtable.format in (4, 12):
                subtable.cmap.update({slot: name for name, slot in slots.items()})
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "reference.otf"
            font.flavor = None
            font.save(target)
            face = ImageFont.truetype(
                str(target), 420, layout_engine=ImageFont.Layout.BASIC
            )
            spines = {
                name: operator_spines(face, slot, glyphs[name])
                for name, slot in slots.items()
            }
    data = {}
    for char, sizes in records.items():
        entry = {"glyph": sizes[0], "paths": spines[sizes[0]]}
        if char in ANGULAR_OPERATORS:
            entry["linear"] = True
        if char in LARGE_OPERATORS:
            entry["display"] = [
                {"glyph": name, "paths": spines[name]} for name in sizes[1:]
            ]
        data[f"{ord(char):04X}"] = entry
    (HERE / "operator-spines.json").write_text(
        "{\n"
        + ",\n".join(
            f'  "{key}": ' + json.dumps(entry, separators=(",", ":"))
            for key, entry in data.items()
        )
        + "\n}\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument(
        "--operators",
        action="store_true",
        help="Trace operator spines from GFS Neohellenic Math.",
    )
    args = parser.parse_args()
    if args.operators:
        refresh_operators(args.reference)
    else:
        refresh(args.reference)
