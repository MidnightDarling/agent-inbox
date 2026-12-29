"""Cut the panel's Chinese typefaces, Noto Sans SC and TC in Light and in Medium, from the ones Google keeps.

    python3 -B scripts/fonts/cut_chinese.py SC NotoSansSC.ttf SC.css
    python3 -B scripts/fonts/cut_chinese.py TC NotoSansTC.ttf TC.css

It needs fontTools and brotli. NotoSansSC[wght].ttf and NotoSansTC[wght].ttf lie in ofl/notosanssc and ofl/notosanstc
of https://github.com/google/fonts. The sheet is what https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@300
answers to a browser (TC likewise): its ranges are the characters Google hands to web pages, and about half of the
whole typeface, very rare characters, is not among them. To these come the characters of the older standards, so that
none in everyday use is missing. A character that was left out is drawn by the system's own typeface.
"""
from pathlib import Path
import re
import sys

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

FONTS = Path(__file__).resolve().parents[2] / "panel" / "fonts"
WEIGHTS = {"Light": 300, "Medium": 500}
# The older standards each typeface holds in full, as far as the whole one has their characters.
STANDARDS = {"SC": ("gb2312", "shift_jis"), "TC": ("big5",)}
RANGES = re.compile(r"unicode-range:\s*([^;]+);")


def served(sheet):
    """The characters a sheet of Google's hands out."""
    found = set()
    for part in ",".join(RANGES.findall(sheet)).split(","):
        first, _, last = part.strip().removeprefix("U+").partition("-")
        found.update(range(int(first, 16), int(last or first, 16) + 1))
    return found


def standard(name):
    """Every character an older standard writes in two bytes."""
    pairs = (bytes((first, second)).decode(name, "ignore") for first in range(0x81, 0xff) for second in range(0x40, 0xff))
    return {ord(sign) for sign in pairs if len(sign) == 1}


def cut(way, whole, signs, name, weight):
    """One weight of the typeface with only these characters, packed for the page."""
    options = subset.Options(layout_features=["ccmp", "locl", "halt", "kern", "liga", "mark", "mkmk"], hinting=False,
                             name_IDs=[0, 1, 2, 3, 4, 5, 6, 13, 14, 16, 17], notdef_outline=True)
    options.drop_tables += ["vhea", "vmtx", "VORG"]
    font = TTFont(whole)
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=signs & set(font.getBestCmap()))
    cutter.subset(font)
    font = instancer.instantiateVariableFont(font, {"wght": weight}, updateFontNames=False)
    # The whole typeface is named after its thinnest weight.
    for entry in font["name"].names:
        entry.string = entry.toUnicode().replace("Thin", name)
    font.flavor = "woff2"
    target = FONTS / f"NotoSans{way}-{name}.woff2"
    font.save(target)
    print(f"{target.name}: {len(font.getBestCmap())} characters, {target.stat().st_size} bytes")


def main(way, whole, sheet, *only):
    signs = served(Path(sheet).read_text("utf8")).union(*map(standard, STANDARDS[way]))
    for name in only or WEIGHTS:
        cut(way, whole, signs, name, WEIGHTS[name])


if __name__ == "__main__":
    main(*sys.argv[1:])
