# Maple Mono Math sources

MapleMonoMath.ufo contains the upright outlines and MapleMonoMath-Italic.ufo
contains the italic outlines. In each UFO, the Thin, public.default and
ExtraBold layers hold the complete glyph sets at weights 100, 400 and 800.
Open the matching designspace to interpolate along the weight axis.
The layers contain the text and mathematical alphabets, unencoded size
variants, and extender parts for the upright or italic companion. The matching
TTX file stores the OpenType MATH constants, glyph attachments, variants and
assemblies, along with the GDEF variation store, GSUB shaping rules, naming,
metrics and axis metadata. Keep glyph names consistent with the TTX references.

To compile both companions from the repository root:

```sh
mkdir -p fonts/Math
for face in MapleMonoMath MapleMonoMath-Italic; do
    uv run fontmake -m "sources/math/$face.designspace" -o variable \
        --keep-overlaps --keep-direction --no-production-names --no-auto-use-my-metrics \
        --output-path "fonts/Math/$face-outlines.ttf" &&
    uv run ttx -q -m "fonts/Math/$face-outlines.ttf" \
        -o "fonts/Math/${face}[wght].ttf" "sources/math/$face.ttx" || exit 1
done
```

The original drawing and table generator is on the `gen-math-table` branch.
Maple Mono is copyright 2022 The Maple Mono Project Authors. The Noto Sans Math
reference drawings are copyright 2022 Google LLC. GFS Neohellenic Math is
copyright 2016 George D. Matthiopoulos - GFS. Its MATH table and spacing are
copyright 2016 Antonis Tsolomitis, University of the Aegean, Department of
Mathematics. The fonts and derived drawings use the [SIL Open Font License
1.1](../../OFL.txt).
