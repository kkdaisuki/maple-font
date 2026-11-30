# Maple Mono Math sources

MapleMonoMath.ufo contains the upright outlines and MapleMonoMath-Italic.ufo
contains the italic outlines. In each UFO, the Thin, public.default and
ExtraBold layers hold the complete glyph sets at weights 100, 400 and 800.
Open the matching designspace to interpolate along the weight axis.
The layers contain the text and mathematical alphabets, unencoded size
variants, and extender parts for the upright or italic companion. The matching
TTX file stores the OpenType MATH constants, glyph attachments, variants and
assemblies, along with the GDEF variation store, naming, metrics and axis
metadata. The build replaces the legacy GSUB in the TTX with the shared
Maple Mono features for the corresponding face and adds the Math-specific
shaping rules. Keep glyph names consistent with the TTX and feature references.

To compile both companions from the repository root:

```sh
uv run python -m scripts.build_math
```

The build writes both variable fonts to `fonts/Math/`, sets their designer and
copyright metadata, and copies [OFL.txt](../../OFL.txt) alongside them.

Maple Mono Math was designed by kkdaisuki and builds on Maple Mono. It uses
stroke drawings derived from Noto Sans Math and operator references from GFS
Neohellenic Math. The original drawing and table generator is on the
`gen-math-table` branch.
