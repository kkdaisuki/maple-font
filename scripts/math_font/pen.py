"""Build compatible quadratic outlines from a round pen following vector curves."""

from __future__ import annotations

from cmath import phase, rect
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import ceil, cos, pi
from typing import TYPE_CHECKING

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

if TYPE_CHECKING:
    from collections.abc import Callable

Segment = tuple[complex, ...]


@dataclass
class Curve:
    start: complex
    segments: list[Segment]
    closed: bool = False

    def mapped(self, move):
        return Curve(
            move(self.start),
            [tuple(move(p) for p in s) for s in self.segments],
            self.closed,
        )


Paths = Sequence[Curve | Sequence[complex]]


def transform(paths: Paths, move: Callable[[complex], complex]) -> Paths:
    return [
        p.mapped(move) if isinstance(p, Curve) else [move(z) for z in p] for p in paths
    ]


def points(paths: Paths):
    for path in paths:
        if isinstance(path, Curve):
            yield path.start
            for segment in path.segments:
                yield from segment
        else:
            yield from path


def path_bounds(paths: Paths):
    """Measure the centerline including extrema between Bézier endpoints."""
    pen = BoundsPen(None)
    for path in paths:
        if isinstance(path, Curve):
            pen.moveTo((path.start.real, path.start.imag))
            for segment in path.segments:
                args = [(z.real, z.imag) for z in segment[1:]]
                if len(args) == 1:
                    pen.lineTo(args[0])
                elif len(args) == 2:
                    pen.qCurveTo(*args)
                else:
                    pen.curveTo(*args)
        else:
            pen.moveTo((path[0].real, path[0].imag))
            for z in path[1:]:
                pen.lineTo((z.real, z.imag))
        pen.endPath()
    assert pen.bounds is not None
    return pen.bounds


def unit(z):
    return z / abs(z) if z else 0j


def traced_curve(raw, *, local_handles=False):
    """Fit smooth tangents through sampled spines, retaining deliberate corners."""
    pts = [p for i, p in enumerate(raw) if not i or raw[i - 1] != p]

    # Remove digitization steps below half a sampling pixel before fitting.
    def simplify(samples):
        if len(samples) < 3:
            return samples
        a, b = samples[0], samples[-1]
        chord = b - a

        def error(p):
            t = (
                max(0, min(1, ((p - a) * chord.conjugate()).real / abs(chord) ** 2))
                if chord
                else 0
            )
            return abs(p - a - t * chord)

        split = max(range(1, len(samples) - 1), key=lambda i: error(samples[i]))
        if error(samples[split]) <= 3.5:
            return [a, b]
        return simplify(samples[: split + 1])[:-1] + simplify(samples[split:])

    if len(pts) > 2:
        reduced = simplify(pts)
        if reduced[0] != reduced[-1] or len(reduced) > 3:
            pts = reduced
    closed = len(pts) > 2 and pts[-1] == pts[0]
    if closed:
        pts.pop()

    def tangent(i):
        if not closed and i in (0, len(pts) - 1):
            return 0j
        before = unit(pts[i] - pts[i - 1])
        after = unit(pts[(i + 1) % len(pts)] - pts[i])
        return unit(before + after) if (after * before.conjugate()).real > 0.48 else 0j

    tangents = [tangent(i) for i in range(len(pts))]
    segments: list[Segment] = []
    for i in range(len(pts) if closed else len(pts) - 1):
        j = (i + 1) % len(pts)
        a, b = pts[i], pts[j]
        v = b - a
        left, right = tangents[i] or unit(v), tangents[j] or unit(v)
        if max(abs(left - unit(v)), abs(right - unit(v))) < 0.026:
            segments.append((a, b))
        else:
            before = after = abs(v) / 3
            if local_handles:
                # A short bend at a junction must not bow the entire next bar.
                before = min(before, abs(a - pts[i - 1]))
                after = min(after, abs(b - pts[(j + 1) % len(pts)]))
            segments.append((a, a + left * before, b - right * after, b))
    return Curve(pts[0], segments, closed)


def sample(segment, t):
    """Return the pen centre and its left unit normal at a Bézier parameter."""
    row = segment
    while len(row) > 2:
        row = tuple(a + (b - a) * t for a, b in pairwise(row))
    a, b = row
    direction = b - a
    if abs(direction) < 1e-8:
        direction = segment[-1] - segment[0]
    return a + (b - a) * t, 1j * unit(direction)


def quadratic_arc(radius, angle, count):
    step = angle / count
    for i in range(count):
        control = radius * rect(1 / cos(step / 2), (i + 0.5) * step)
        end = radius * rect(1, (i + 1) * step)
        yield control, end


def stroke_plan(
    paths: Paths,
    max_radius,
    fixed=False,
    *,
    flat_start=False,
    end_cap_midpoint=None,
    start_cap_midpoint=None,
    end_outline=(),
    fill_closed=False,
):
    # Each point is affine in pen radius. Subdivide once for all masters so
    # variation coordinates interpolate corresponding points and tangents.
    commands = []

    def emit(op, *pairs):
        commands.append((op, pairs))

    def arc(center, normal, angle, count=None):
        if count is None:
            count = max(1, ceil(abs(angle) / (pi / 4)))
        for control, end in quadratic_arc(normal, angle, count):
            emit("Q", (center, control), (center, end))

    def edge(segment):
        if len(segment) == 2:
            emit("L", sample(segment, 1))
            return

        def fit(t0, t1, a, b, depth):
            t = (t0 + t1) / 2
            mid = sample(segment, t)
            control = tuple(
                2 * m - (x + y) / 2 for x, m, y in zip(a, mid, b, strict=True)
            )
            # Compare the quadratic against the true offset at both quarter
            # points. Bounding centre and normal errors covers every weight.
            for u in (0.25, 0.75):
                exact = sample(segment, t0 + (t1 - t0) * u)
                delta = [
                    (1 - u) ** 2 * x + 2 * (1 - u) * u * k + u * u * y - z
                    for x, k, y, z in zip(a, control, b, exact, strict=True)
                ]
                if (
                    depth < 3
                    if fixed
                    else abs(delta[0]) + max_radius * abs(delta[1]) > 0.65 and depth < 8
                ):
                    fit(t0, t, a, mid, depth + 1)
                    fit(t, t1, mid, b, depth + 1)
                    return
            emit("Q", control, b)

        fit(0, 1, sample(segment, 0), sample(segment, 1), 0)

    def join(center, n1, n2):
        turn = phase(n2 * n1.conjugate())
        if abs(abs(turn) - pi) < 1e-6:
            arc(center, n1, -pi)
        elif turn < -1e-6:
            arc(center, n1, turn)
        elif turn > 1e-6:
            emit("L", (center, n2))

    for raw in paths:
        if isinstance(raw, Curve):
            curve = raw
        else:
            lines: list[Segment] = [(a, b) for a, b in pairwise(raw) if a != b]
            curve = Curve(raw[0], lines, len(lines) > 1 and raw[0] == raw[-1])
        if not curve.segments:
            emit("M", (curve.start, 1 + 0j))
            arc(curve.start, 1 + 0j, -2 * pi)
            emit("Z")
            continue
        reverse = [s[::-1] for s in reversed(curve.segments)]
        # Filled drawings omit the inner edge of clockwise contours. Holes
        # have opposite winding, so their visible edge moves inward instead.
        sides = (
            (curve.segments,)
            if fill_closed and curve.closed
            else (
                curve.segments,
                reverse,
            )
        )
        for side, segments in enumerate(sides):
            start, first = sample(segments[0], 0)
            if side == 0 or curve.closed:
                emit("M", (start, first))
            end, normal = start, first
            for segment in segments:
                centre, incoming = sample(segment, 0)
                join(centre, normal, incoming)
                edge(segment)
                end, normal = sample(segment, 1)
            if curve.closed:
                join(start, normal, first)
                emit("Z")
            elif side == 0 and end_outline:
                for point in end_outline:
                    if isinstance(point, complex):
                        emit("L", (point, 0j))
                    else:
                        control, endpoint = point
                        emit("Q", (control, 0j), (endpoint, 0j))
                emit("L", (end, -normal))
            elif (
                midpoint := start_cap_midpoint if side else end_cap_midpoint
            ) is not None:
                # Fit both halves to a specified extremum with matching master topology.
                angle = phase(midpoint / normal)
                arc(end, normal, angle, 2)
                arc(end, midpoint, -pi - angle, 2)
            elif side == 0 or not flat_start:
                arc(end, normal, -pi)
        if not curve.closed:
            emit("Z")
    return commands


def stroke(plan, width):
    pen = TTGlyphPen(None, outputImpliedClosingLine=True)
    for op, pairs in plan:
        coords = [complex(c + n * width / 2) for c, n in pairs]
        args = [(p.real, p.imag) for p in coords]
        if op == "M":
            pen.moveTo(args[0])
        elif op == "L":
            pen.lineTo(args[0])
        elif op == "Q":
            pen.qCurveTo(*args)
        else:
            pen.closePath()
    glyph = pen.glyph()
    glyph.flags[0] |= 0x40
    return glyph
