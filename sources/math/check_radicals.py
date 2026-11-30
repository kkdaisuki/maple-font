# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow==13.0.0", "playwright==1.65.2"]
# ///
"""Measure the join between the surd and the independently painted MathML rule."""

import argparse
import io
import sys
from itertools import product
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

WEIGHTS = (100, 300, 400, 700, 800)
SAMPLES = tuple(
    product(
        WEIGHTS,
        (16, 32, 64, 96),
        (0.15, 0.45, 0.78, 1, 1.3, 1.5, 2.45, 2.6, 2.75, 7, 10),
    )
)


def edges(tile, x, sample):
    rows = [y for y in range(tile.height) if tile.getpixel((x, y)) < 195]
    if not rows:
        raise ValueError(f"Missing ink at {sample}, column {x}")
    return rows[0], rows[-1]


def fraction_examples():
    square = "<msqrt><mfrac><mi>a</mi><mi>b</mi></mfrac></msqrt>"
    cube = "<mroot><mfrac><mi>a</mi><msqrt><mi>b</mi></msqrt></mfrac><mn>3</mn></mroot>"
    return "".join(
        f'<div class="fractions" style="font-weight:{weight};font-size:{size}px">'
        f'<math display="block"><mfrac><mn>1</mn>{square}</mfrac></math>'
        f'<math display="block">{cube}</math></div>'
        for weight, size in product(WEIGHTS, (30, 32, 96))
    )


def fraction_join_profile(tile, seam, size):
    # Use the first ink run in each column, above the radicand.
    def run(offset):
        x = round(seam + size * offset)
        y = 0
        while y < tile.height and tile.getpixel((x, y)) >= 195:
            y += 1
        if y == tile.height:
            raise ValueError(f"Missing fraction root at column {x}")
        end = y + 1
        while end < tile.height and tile.getpixel((x, end)) < 195:
            end += 1
        return y, end

    top, bottom = run(0.25)
    mask = tile.point(lambda value: 255 if value < 220 else 0)
    ImageDraw.floodfill(mask, (round(seam + size * 0.25), top), 128)
    component = mask.point(lambda value: 255 if value == 128 else 0).getbbox()
    if (
        not component
        or component[0] > seam - 0.2 * size
        or component[3] < top + 0.5 * size
    ):
        raise ValueError("Overbar does not connect to the hook in a fraction root")
    return [run(0)[0] - top, run(0.08)[1] - bottom]


def fraction_joins(image, groups, scale):
    specimen_gaps = {("msqrt", 30): [], ("mroot", 32): []}
    for roots in groups:
        profiles = []
        for index, (tag, box, base, size) in enumerate(roots):
            if index < 2 and (tag, size) in specimen_gaps:
                specimen_gaps[tag, size].append(box["height"] - base["height"])
            bounds = tuple(
                round(box[edge] * scale) for edge in ("left", "top", "right", "bottom")
            )
            # Chromium can paint the rounded valley below the MathML box.
            bounds = (*bounds[:3], bounds[3] + round(0.25 * size * scale))
            try:
                profile = fraction_join_profile(
                    image.crop(bounds), base["x"] * scale - bounds[0], size * scale
                )
            except ValueError as error:
                raise ValueError(
                    f"{tag} at {size}px, device scale {scale}: {error}"
                ) from error
            profiles.append(profile)
        # The two outer roots and the square root in the denominator share
        # the same corner even when layout selects different optical heights.
        for depths in zip(*profiles, strict=True):
            if max(depths) - min(depths) > 2 * scale:
                raise ValueError(f"Different fraction root joins: {profiles}")

    # Each ink bound can move a device pixel; an optical-size jump is larger.
    for key, gaps in specimen_gaps.items():
        if round(max(gaps) - min(gaps), 2) > 2:
            raise ValueError(
                f"Radical changes optical size with weight at {key}: excess heights {gaps}"
            )


def proof_page(browser, font, markup, scale, column_width=380):
    html = (
        """<!doctype html><meta charset=utf-8><style>
        @font-face{font-family:Proof;src:url(/proof.ttf);font-weight:100 800}
        body{margin:12px;background:white;display:grid;grid-template-columns:repeat(7,minmax(0,1fr));align-items:start}
        .fractions math{margin:0.5em 0;font-weight:inherit}
        section{padding:4px}math{font-family:Proof;color:black}
        </style>"""
        + markup
    )
    page = browser.new_page(
        viewport={"width": 7 * column_width + 24, "height": 1024},
        device_scale_factor=scale,
    )
    page.route(
        "**/proof.ttf",
        lambda r: r.fulfill(body=font.read_bytes(), content_type="font/ttf"),
    )
    page.route(
        "**/root-check", lambda r: r.fulfill(body=html, content_type="text/html")
    )
    page.goto("http://localhost/root-check")
    page.evaluate("document.fonts.ready")
    if page.evaluate("Array.from(document.fonts)[0].status") != "loaded":
        raise RuntimeError("The proof font failed to load")
    return page


def render_samples(browser, font, samples, scale):
    page = proof_page(browser, font, samples, scale, column_width=180)
    boxes = page.locator("section").evaluate_all(
        """els=>els.map(el=>[el.getBoundingClientRect().toJSON(),
                              el.querySelector('mspace').getBoundingClientRect().x,
                              el.querySelector('msqrt').getBoundingClientRect().x])"""
    )
    image = Image.open(io.BytesIO(page.screenshot(full_page=True))).convert("L")
    page.close()
    return image, boxes


def horizontal_errors(image, boxes, scale):
    errors = []
    for sample, (box, start, _) in zip(SAMPLES, boxes, strict=True):
        _, size, _ = sample
        left, top, right, bottom = (
            round(box[edge] * scale) for edge in ("left", "top", "right", "bottom")
        )
        tile = image.crop((left, top, right, bottom))
        seam = start * scale - left
        em = size * scale
        # The stem can extend below the overbar until the rounded turn ends.
        reference = round(seam + 0.4 * em)
        bar = edges(tile, reference, sample)
        worst = 0
        for x in range(round(seam) + 1, reference):
            upper, lower = edges(tile, x, sample)
            worst = max(worst, abs(upper - bar[0]))
            if x > seam + 0.032 * em + 1:
                worst = max(worst, abs(lower - bar[1]))
        if worst:
            errors.append((worst, sample, scale))
    return errors


def check(font, engine, executable):
    samples = "".join(
        f'<section><math style="font-weight:{weight};font-size:{size}px">'
        f'<msqrt><mspace width="1em" height="{height}em"/></msqrt></math></section>'
        for weight, size, height in SAMPLES
    )
    with sync_playwright() as playwright:
        browser = getattr(playwright, engine).launch(executable_path=executable)
        image, boxes = render_samples(browser, font, samples, 1)
        errors = []
        if engine == "chromium":
            errors = horizontal_errors(image, boxes, 1)
            scaled_image, scaled_boxes = render_samples(browser, font, samples, 2)
            errors.extend(horizontal_errors(scaled_image, scaled_boxes, 2))
        comparisons = 0
        for scale in (1, 2):
            page = proof_page(browser, font, fraction_examples(), scale)
            fractions = page.locator(".fractions").evaluate_all(
                """els=>els.map(el=>Array.from(el.querySelectorAll('msqrt,mroot'),root=>[
                    root.localName, root.getBoundingClientRect().toJSON(),
                    root.firstElementChild.getBoundingClientRect().toJSON(),
                    parseFloat(getComputedStyle(root).fontSize)]))"""
            )
            snapshot = Image.open(io.BytesIO(page.screenshot(full_page=True))).convert(
                "L"
            )
            fraction_joins(snapshot, fractions, scale)
            comparisons += len(fractions)
            page.close()
        browser.close()
    if errors:
        delta, (weight, size, height), scale = max(errors)
        raise ValueError(
            f"Chrome horizontal edges differ in {len(errors)}/{2 * len(SAMPLES)} roots. "
            f"Maximum {delta} device px at weight {weight}, {size}px, "
            f"height {height}em, device scale {scale}."
        )
    worst = 0
    for sample, (box, start, root_start) in zip(SAMPLES, boxes, strict=True):
        _, size, height = sample
        # Assembly ink bounds and the rule origin can snap independently.
        tolerance = 2 if engine == "chromium" else 1
        if abs(start - root_start - 0.6 * size) > tolerance:
            raise ValueError(f"Radical exceeds one-space width tolerance at {sample}")
        left = round(box["x"])
        tile = image.crop(
            (left, round(box["y"]), round(box["right"]), round(box["bottom"]))
        )
        seam = round(start - left)
        inside = int(start - left + 0.4 * size)
        bar = edges(tile, inside, sample)
        # The stem legitimately descends below the bar at the seam. Check the
        # upper edge across the overlap and both edges beyond the stem.
        displacement = 0
        for x in range(seam, inside):
            top, bottom = edges(tile, x, sample)
            displacement = max(displacement, abs(top - bar[0]))
            if x >= seam + size * 0.12:
                displacement = max(displacement, abs(bottom - bar[1]))
        if height > 1.3 and size >= 64:
            row = bar[1] + round(size * 0.30)
            stem = [x for x in range(inside) if tile.getpixel((x, row)) < 195]
            # The upper turn spans one third of the cell from the shaft to the tip.
            expected_center = (root_start - left) + 0.432 * size
            if not stem or abs((stem[0] + stem[-1]) / 2 - expected_center) > 2:
                raise ValueError(f"Incorrect shaft position at {sample}")
            # Both edges must stay on one track, including every assembly join.
            rows = range(row, bar[1] + round(size * (height - 0.65)))
            rails = [
                [x for x in range(inside) if tile.getpixel((x, y)) < 195] for y in rows
            ]
            if any(not rail for rail in rails):
                raise ValueError(f"Broken stem at {sample}")
            for edge in (0, -1):
                positions = [rail[edge] for rail in rails]
                if max(positions) - min(positions) > 1:
                    raise ValueError(
                        f"Misaligned stem at {sample}: {min(positions)}..{max(positions)}"
                    )
        if size >= 64:
            width = bar[1] - bar[0] + 1
            expected = 62 * size / 1000
            if abs(width - expected) > 1:
                raise ValueError(
                    f"Overbar at {sample}: {width} px, expected {expected:.2f} px"
                )
        worst = max(worst, displacement)
        # The connected component of the rule must reach the bottom hook.
        mask = tile.point(lambda value: int(value < 220) * 255)
        ImageDraw.floodfill(mask, (inside, bar[0]), 128)
        component = mask.point(lambda value: 255 if value == 128 else 0).getbbox()
        if (
            height >= 2.45
            and component
            and component[3] - component[1] > size * (height + 0.25) + 1
        ):
            raise ValueError(f"Oversized radical at {sample}")
        if (
            not component
            or component[3] - component[1] < size * 0.3
            or displacement > 1
        ):
            raise ValueError(
                f"Root join failed at {sample}: edge difference {displacement} px"
            )
    sys.stdout.write(
        f"{engine}: {len(SAMPLES)} connected roots, {comparisons} fraction comparisons, maximum edge difference {worst} px\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path)
    parser.add_argument(
        "--browser", choices=("chromium", "firefox"), default="chromium"
    )
    parser.add_argument("--executable", help="Path to an installed browser executable")
    args = parser.parse_args()
    check(args.font, args.browser, args.executable)
