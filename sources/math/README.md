# Maple Mono Math

Build the companion from the repository root with `uv run python -m scripts.math_font`.
It writes `MapleMonoMath[wght].ttf` and `MapleMonoMath-Italic[wght].ttf` to `fonts/Math/`, along with one `.specimen.json` report per face. The specimen uses these reports for the MATH constants, stretch constructions, mathematical alphabets and Unicode coverage. Serve the repository with
`uv run python -m http.server --bind 127.0.0.1` and open the
[interactive MathML specimen](../../documentation/math-specimen.html).

## Editing the drawings

The companion uses the bundled Maple Mono upright and italic variable fonts as its bases.
The generator removes the OpenType character variant features (`cvXX`) and
the lookups and menu labels used exclusively by them.
Each line of `greek.txt`, `double.txt`, `script.txt` and `fraktur.txt` contains one letter
and its SVG pen movements. Lines, elliptical arcs and quadratic or cubic
Béziers can be mixed within a stroke. Mathematical Greek uses a shared grid for stems and bars and vector curves
for bowls and shoulders. Fraktur follows the blackletter stroke paths with the same round pen as handwritten script at every weight, including bold.
The Fraktur `i` and `j` drawings supply the stems. Their dots use the same
component and placement as upright Maple Mono `i` and `j`.
In both companion faces, mathematical monospace and all mathematical sans-serif
styles use the upright text glyphs. This includes Latin,
digits, Greek and the Greek symbol variants. All their Unicode code points
remain available in the specimen. Every encoded mathematical bold character uses
the corresponding text or math outline at weight 700 across the full weight axis.

The regular mathematical italic alphabet uses the text italic outlines, metrics
and weight deltas for Latin, Greek and their symbol variants. Both use the
simpler book forms where the bundled Maple italic defaults are cursive.
The Planck constant ℎ shares the script 𝒽 glyph. The reduced Planck constant ℏ
adds a horizontal bar across the same ascender.
Both text faces default to double-storey `a` and `g` and a tailless `u`,
including their accented forms.
Text `c` has straight, round-capped serifs matching the bowl thickness. Its lower
terminal curves upward to leave room for the serif, whose tip touches the baseline.
Text `m` and `n` rise directly into two arches and one arch respectively.
Text `t` takes its upper-left serif from `l` in the same face and weight.
Text `h` uses the same serif reflected inward over its arch. The serif of `t` sits at the same height as that of `l`. Script `c`, `h`, `m`, `n`, `t` and `u` use the native Maple
italic shapes.
Text italic also omits the contextual joins for sequences such as `ff`, `tt`
and `ll`. Lowercase script letters use the original Maple italic outlines, with
entry hooks, upturned exits and short secondary strokes shaped in
`scripts/math_font/cursive.py` for both regular and bold script. Script
terminals and secondary strokes follow the width of the corresponding stem or
bowl at each master. Script and Fraktur outlines leave at least 12 units on each
side of the 600-unit cell. The generator centers overflowing outlines and
narrows them only when their width exceeds the available space. Script capitals
and the handwritten lowercase `b`, `d`, `r`, `s`, `v` and `w` use the drawings in `script.txt`.
The Weierstrass symbol ℘ has its own looped drawing, fitted to the height and descender of italic p.
The alef, bet, gimel and dalet symbols (U+2135–U+2138) also use drawings from
`script.txt`, fitted to the baseline and capital height of Maple italic H.
Their round pen matches the bottom stroke of native italic `o` at each source weight.
Script interpolates between masters at weights 100, 400 and 800.
The generator fits the spine between the native vertical ink limits with room for
the pen radius at both ends. The tails of G, J, Q and Y extend below the body.
The centerlines turn sharply at the exit of `b` and the entry of `d`. The
round pen supplies the outer joins and end caps. Script `v` has a short entry arch and a gently curved
right stroke. Both reach the same height as the centerline tips of script `w`.
The two lower bowls of script `w` form an inverted `m`.
The coordinate system points up. One drawing unit is ten font units. The cell is 60 drawing units wide, with the baseline at 0,
lowercase tops near 51 and capital tops near 70. The pen radius supplies the
remaining ink height. Edit a single alphabet to change both its regular and
bold mathematical forms where Unicode defines them. In `symbols.txt` and
`filled-symbols.txt`, the second column gives the pen diameter in font units.
The first file specifies centerlines. The second specifies clockwise filled
contours and counterclockwise cutouts, with open centerlines for any bars or
outlined portions of a partly filled symbol.

Edit elementary and supplemental operators in `basic-operators.txt` and
`supplemental-operators.txt`. These use the same grid and pen diameters as
`symbols.txt`. For example, U+2A39–U+2A3B share a straight-sided
triangular frame, and U+2A3F uses one open, three-segment square cup.
`composites.py` builds U+2A27 from the plus sign and a reduced upright Maple
digit 2. Both components follow the weight axis. Letters and punctuation in
compound signs also reuse their text glyphs.

`misc-symbols.txt` contains the individual Miscellaneous Mathematical
Symbols-B and supplemental relation drawings. `relations.py` assembles
stacked relations from shared components, reflecting the directional parts
for their paired code points. `technical-symbols.txt` supplies marks,
technical symbols and geometric outlines. `apl.py` shares APL frames and
inner signs. `geometry.py` constructs regular polygons, stars, dice and
targets. Geometric figures and pictorial symbols keep the Regular outline of
their face throughout the weight axis, including stars with a Unicode-defined weight.
Filled outlines and cutouts keep their winding in stretch variants.

`operator-spines.json` records the GFS Neohellenic Math references for large
and small operators, including separate display traces where available.
`operators.py` uses the integral and summation spines and the display-size
records. Tall summations, products, unions, intersections and other operators
with extensible strokes reach 12 em in two-cell display variants. The additional
sizes are 1.6, 2.1, 2.8, 3.8, 5.2, 6.5, 8, 10 and 12 em, starting above each
operator's original display height. These are nominal layout heights.
The generator scales each large display outline to 80% about its cell center
and the math axis, keeping its proportions and advance width. Two unpainted
horizontal segments preserve the layout bounds for engines that measure the
outline when choosing a variant. An 8 em variant thus shows 6.4 em of ink,
with 0.8 em of clearance above and below. Sizes between variants follow the
math engine's optical-size selection.
Unions and intersections extend their
straight stems and keep their rounded ends. The internal dot, plus and
modulo-two ring retain their display dimensions. The circled operators
⨀, ⨁ and ⨂ and the Z notation operators ⨟ and ⨠ have two-, three- and
four-cell display variants (1200, 1800 and 2400 units). Their centerlines
grow proportionally in both dimensions with the same pen at a given weight.
Math layout selects them by height from the vertical MATH construction.
Double-struck Γ, Π, γ and π use the drawings in `double.txt`.
Double-struck M and W use a 42-unit regular pen. Double-struck summation uses
a 46-unit pen with paired diagonals. Simple operators generally use a
72-unit pen, with narrower pens for closely spaced strokes.

All integrals share a regular-weight inline ink height of 900 units and
nominal display heights of 2040, 2840, 3400, 4080, 4290, 5200, 6500, 8000,
10000 and 12000 units. Above 4290 units the central stem lengthens and the hooks
keep the shape of the 4290-unit drawing. The generator centers the complete
ink, including an overbar or underbar, on the math axis.
Each integral in U+222C–U+2233 and U+2A0B–U+2A1C uses the U+222B
centerline for its optical size. Double, triple and quadruple integrals fit
copies horizontally, with clearance between adjacent hooks at weight 800.
The overbar and underbar forms reserve vertical space for a separate bar.
Other overlaid marks are centered where the integral crosses the math axis.
U+2A12–U+2A15 clip the stem between their two attachment points. A separate
rectangular detour, semicircle, open major arc or full circle joins the cuts
around a separate pole dot.
The five integrals with arrows have a continuous arc or hook and two straight
flanks oriented by its end tangent. Encoded operators advance
600 units. Integral display variants and horizontal variants of the reference
operators advance 1200 units.
The two operators absent from the reference (U+2140 and U+2A1F) use the drawings in `scripts/math_font/operators.py`.
The specimen lists every encoded character with its code point and Unicode name
(or glyph name for unnamed characters). It can be filtered by Unicode block.

Both math faces use the same arrow centerlines. Each row of `arrows.txt`
gives a code point, regular pen diameter and complete SVG path in font units
in a 600-unit cell. For example, the four two-headed arrows use a 64-unit
round pen and rotations or reflections of the same shaft and two chevrons.
Arrows with closely spaced parallel strokes use smaller pens to keep the
gaps open at the heavy master.

`arrow-heads.txt` uses the same format for combining arrows and U+237C.
Combining drawings are centered 300 units to the left of their zero-width
origin. Filled arrow ornaments are drawn in `filled-symbols.txt`.
Stretchable arrows and
combining marks extend their shafts while the heads keep their base dimensions.
The ordinary left-right and double arrows and their long forms have horizontal
variants up to 6.5 em. The halfwidth forms U+FFE9–U+FFEC and the sans-serif
arrows U+1F850–U+1F859 share the ordinary directional
outlines and their MATH variants in both faces.
The horizontal line extension U+23AF has square ends and matches the ordinary
arrow shaft, including when a MathML engine repeats it between arrowheads.

The other drawings in `strokes.json` are polylines in font units grouped by
Unicode code point. Coordinates describe the centre of the ink. The generator
fits cubic tangents through the sampled spines, preserves corners and expands
the centreline at three pen widths and encodes the differences in
TrueType `gvar`. The inherited `wght` axis runs from 100 to 800 with a
default of 400. Spacing math glyphs advance 600 units. Combining marks have
zero advance, and unencoded stretch variants carry their layout dimensions.
Display-size variants of large operators such as ∑, ∏, ⋃ and ∫ use two cells
(1200 units). Their text-size forms use one cell.

`scripts/math_font/layout.py` defines the pens for fences and roots. OpenType
MATH selects optical sizes, then stacks parts for tall roots and common fences.
The text-size Maple fences retain their native outlines. The larger versions
repeat their bracket corners, brace noses, diagonal terminals and bowl widths.

Native square and indexed roots both use the U+221A construction. Its
compact 0.44 em base gives way to an assembly for ordinary radicands.
Text shaping selects the 0.75 em sign through `ccmp`. The shaft varies
from 48 to 80 units across the weight axis. The assembled shaft is centred at
x=432. The upper turn has a 200-unit centreline radius and meets the
62-unit rule at x=632. In the compact sign its radius is 150 units. The
lower turn has a 50-unit centreline radius and sweeps through 140 degrees.
The straight tail rises to the left at 50 degrees, then turns into a short
horizontal terminal with a 48-unit centreline. The 32-unit overhang
matches the lower hook's left bearing to maintain a one-cell advance.

The encoded cube and fourth root signs (U+221B and U+221C) use the same
curves and straight tail as the square root. Their built-in digits appear
once on each whole glyph or on the bottom assembly part. Both signs have
20 optical sizes from 0.75 to 2.625 em, followed by a vertical assembly
with 75–300 units of overlap. The square root allows up to 220 units so
its connectors meet on the straight shaft.

Two-headed arrows, arrows from bars and single-shaft harpoons have variants
along their shaft axis. Spacing overlines and the underscore share the horizontal variants
of their combining marks.

Fixed vertical variants of fences and arrows reach 5.2 em. Horizontal variants
reach 6.5 em. Math engines draw the rule above a radicand and the line of a
fraction. Engines that ignore variation indices in MATH constants use the
default rule thickness at every weight.

## Reference sources

The optional `import_strokes.py` samples centre lines from the bundled Maple
Mono upright and italic fonts and Noto Sans Math 3.000. Run it only when
refreshing the reference drawings and layout constants. A normal build uses
the checked-in data. The reference OTF used for this revision has SHA-256
`a1afc85eed062ed59da17d228d65e89a379032b9cb07603cd4f26cc7a2535ab9`.
[Noto Sans Math 3.000 release](https://github.com/notofonts/math/releases/tag/NotoSansMath-v3.000)

```sh
uv run --script sources/math/import_strokes.py /path/to/NotoSansMath-Regular.otf
```

To reproduce the operator traces, use the [GFS Neohellenic Math 1.02 specimen font](https://mathfonts.github.io/GFSNeoHellenic/GFSNeohellenicMath.woff2).
The WOFF2 used here has SHA-256
`fc81eb93020b6fdeec7e125414dc16c356e1e7bddbaa900c68591417e6c48596`.

```sh
uv run --script sources/math/import_strokes.py --operators /path/to/GFSNeohellenicMath.woff2
```

GFS Neohellenic Math is copyright 2016 George D. Matthiopoulos - GFS.
Its MATH table and spacing are copyright 2016 Antonis Tsolomitis,
University of the Aegean, Department of Mathematics.
The reference and derived operator drawings use the
[SIL Open Font License 1.1](../../OFL.txt).

Maple Mono is copyright 2022 The Maple Mono Project Authors. Noto Sans Math
is copyright 2022 Google LLC. Both fonts and the derived drawings use the
[SIL Open Font License 1.1](../../OFL.txt).

## Checking radical alignment

The unit tests check ink height against the MATH size records at six axis
positions and check the thickness of the assembly at the rule join.
The raster proof renders native MathML at eleven heights, four pixel
sizes and five weights (100, 300, 400, 700 and 800). In Chrome it compares
the upper edge at the join and both edges beyond the rounded turn at
1× and 2× device scale. Any
occupied-pixel edge difference fails the check. It also verifies
that the rule and hook are connected. Chromium snaps the overbar separately
from the outline, so a fractional CSS offset can change the result even with
the same font, size and weight. The proof also compares the outer and inner
joins in the specimen's square root of a fraction and cube root of a nested
fraction at 1× and 2× device scale. It checks their heights across weights
at the specimen sizes.
At larger pixel sizes it measures overbar thickness and checks the position
and alignment of the shaft across assembly joins.
Supply an installed browser executable or use the browser installed for Playwright.

```sh
uv run --script sources/math/check_radicals.py 'fonts/Math/MapleMonoMath[wght].ttf' --executable /path/to/chrome
uv run --script sources/math/check_radicals.py 'fonts/Math/MapleMonoMath[wght].ttf' --browser firefox
```
