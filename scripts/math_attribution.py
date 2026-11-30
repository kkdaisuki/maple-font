"""Apply the Maple Mono Math copyright and designer metadata."""

from pathlib import Path

from fontTools.ttLib import TTFont

LICENSE = Path(__file__).resolve().parents[1] / "OFL.txt"


def apply_math_attribution(font: TTFont) -> None:
    copyright_notice = LICENSE.read_text(encoding="utf-8").split(
        "\nThis Font Software is licensed under", 1
    )[0]
    values = {
        0: copyright_notice.strip(),
        9: "kkdaisuki",
        12: "https://github.com/kkdaisuki",
    }
    for record in font["name"].names:
        if record.nameID in values:
            record.string = values[record.nameID]
