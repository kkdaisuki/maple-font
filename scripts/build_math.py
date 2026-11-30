"""Build the upright and italic Maple Mono Math variable fonts."""

import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont

from scripts.feature.compiler import generate_fea_string
from scripts.math_attribution import LICENSE, apply_math_attribution

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sources" / "math"
OUTPUT = ROOT / "fonts" / "Math"

MATH_FEATURES = """
lookup MathTextRadical {
    sub radical by radical.text;
} MathTextRadical;

feature ccmp {
    lookup MathTextRadical;
    script cyrl;
    lookup MathTextRadical;
} ccmp;

feature locl {
    script latn;
    language CAT;
    sub l math2219' l by periodcentered.loclCAT;
    sub L math2219' L by periodcentered.loclCAT.case;
} locl;
"""


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as temporary_directory:
        work = Path(temporary_directory)
        outputs = []
        for face in ("MapleMonoMath", "MapleMonoMath-Italic"):
            outlines = work / f"{face}-outlines.ttf"
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "fontmake",
                    "-m",
                    str(SOURCE / f"{face}.designspace"),
                    "-o",
                    "variable",
                    "--keep-overlaps",
                    "--keep-direction",
                    "--no-production-names",
                    "--no-auto-use-my-metrics",
                    "--output-path",
                    str(outlines),
                ],
                check=True,
            )
            output = work / f"{face}[wght].ttf"
            with TTFont(outlines, recalcTimestamp=False) as font:
                font.importXML(SOURCE / f"{face}.ttx")
                text_features = generate_fea_string(
                    is_italic=face.endswith("-Italic"), is_cn=False
                )
                addOpenTypeFeaturesFromString(
                    font, text_features + MATH_FEATURES, tables=["GSUB", "name"]
                )
                apply_math_attribution(font)
                font.save(output)
            outputs.append(output)

        for font_path in outputs:
            font_path.replace(OUTPUT / font_path.name)
    shutil.copyfile(LICENSE, OUTPUT / LICENSE.name)


if __name__ == "__main__":
    main()
