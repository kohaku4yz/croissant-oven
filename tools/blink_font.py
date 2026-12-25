"""Build the four fonts in Shared/Fonts (ClawdBlink, ClawdBlinkLegacy, ClawdBlinkA, ClawdBlinkB): a timer set in one of
them is a solid square on even seconds and nothing on odd ones. All four are listed in UIAppFonts of both targets
(project.yml) and chosen by `MaskMode` (Shared/ClawdMotion.swift); the island runs the standard mode, and CI hands
the others to the island in the Live Activity's content state (tools/island_gate.sh).

Run: uv run --no-project --with fonttools --with uharfbuzz python tools/blink_font.py
(uharfbuzz is only for the self-check at the end.)
The idea (a font as a clock-driven switch) comes from WidgetAnimation by Bryce Bostwick; this font is made from
scratch. "0:05", "12:05" and "1:02:05" all come out exactly one em wide: everything before the seconds is dropped.

Four fonts are made, one for each font a mask variant can use (-clawdMask legacy|wide|a|b|nofix|noclip; nofix and noclip use ClawdBlinkA).
ClawdBlink ("wide"): the "on" glyph advances one em but its ink reaches from -12 em to +13 em sideways and one
em above and below the line, so the square is solid wherever the system puts the one-em glyph inside a text box that it
sized for a longer timer string (the app clips to the square). ClawdBlinkLegacy: the shape before 0.4.3 (ink = the
square plus a small bleed), the red proof of CI. ClawdBlinkA ("a"): no substitution rules at all; every digit and the
colon advance one em, even digits are a filled square inside the em, odd digits and the colon are empty; the app
aligns the text to the trailing edge and clips to the last em, so only the last (seconds) digit is ever seen. ClawdBlinkB
("b"): like the wide font, but the on / off glyph is chosen by a contextual rule (calt) for the last digit only, with no
ligatures; all other digits and the colon have no width.
"""
from pathlib import Path

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

EM, BLEED = 1000, 150
DIGITS = "zero one two three four five six seven eight nine".split()
order = [".notdef", "space", "colon", *DIGITS, "skip", "on", "off"]
FONTS = {  # family -> ((left, right, bottom, top) of the "on" glyph's ink, kind of substitution)
    "ClawdBlink": ((-12 * EM, 13 * EM, -EM, 2 * EM), "liga"),
    "ClawdBlinkLegacy": ((-BLEED, EM + BLEED, -BLEED, EM + BLEED), "liga"),
    "ClawdBlinkA": (None, "digits"),
    "ClawdBlinkB": ((-12 * EM, 13 * EM, -EM, 2 * EM), "calt"),
}


def build(family, ink, kind="liga"):
    if kind == "digits":
        return build_digits(family)
    left, right, bottom, top = ink
    fb = FontBuilder(EM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({0x20: "space", 0xA0: "space", 0x3A: "colon", **{0x30 + i: n for i, n in enumerate(DIGITS)}})
    pen = TTGlyphPen(None)
    pen.moveTo((left, bottom))
    pen.lineTo((left, top))
    pen.lineTo((right, top))
    pen.lineTo((right, bottom))
    pen.closePath()
    empty = TTGlyphPen(None).glyph()
    fb.setupGlyf({n: pen.glyph() if n == "on" else empty for n in order})
    fb.setupHorizontalMetrics({n: (EM if n in ("on", "off") else 0, left if n == "on" else 0) for n in order})
    fb.setupHorizontalHeader(ascent=EM, descent=0)  # the line metrics stay those of one em, whatever the ink
    fb.setupNameTable({"familyName": family, "styleName": "Regular", "psName": f"{family}-Regular"})
    fb.setupOS2(sTypoAscender=EM, sTypoDescender=0, sTypoLineGap=0, usWinAscent=EM, usWinDescent=0)
    fb.setupPost()
    if kind == "calt":
        even, odd = " ".join(DIGITS[0::2]), " ".join(DIGITS[1::2])
        text = (f"@digit = [{even} {odd}];\n@even = [{even}];\n@odd = [{odd}];\n@after = [colon {even} {odd}];\n"
                "feature calt {\n  ignore sub @digit' @after;\n  sub @even' by on;\n  sub @odd' by off;\n} calt;")
        addOpenTypeFeaturesFromString(fb.font, text)
    else:
        rules = [f"sub {a} {b} colon by skip;" for a in DIGITS for b in DIGITS]
        rules += [f"sub {a} colon by skip;" for a in DIGITS]
        rules += [f"sub {a} {b} by {'off' if n % 2 else 'on'};" for a in DIGITS for n, b in enumerate(DIGITS)]
        addOpenTypeFeaturesFromString(fb.font, "feature liga {\n" + "\n".join(rules) + "\n} liga;")
    out = Path(__file__).parent.parent / f"Shared/Fonts/{family}.ttf"
    fb.save(out)
    return out


STRINGS = ("0:05", "0:06", "9:53", "9:54", "10:07", "10:06", "59:53", "59:54", "1:00:07", "1:00:06", "9:59:53",
           "9:59:54", "10:00:07", "10:00:06", "11:11", "23:45", "59:59:58", "0:00:00")


def build_digits(family):
    """Candidate A: no substitution rules. Every digit and the colon advance one em; even digits are a filled square."""
    names = [".notdef", "space", "colon", *DIGITS]
    fb = FontBuilder(EM, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({0x20: "space", 0xA0: "space", 0x3A: "colon", **{0x30 + i: n for i, n in enumerate(DIGITS)}})
    def square():  # a new pen for each glyph: a pen gives out its glyph only once
        pen = TTGlyphPen(None)
        pen.moveTo((0, 0))
        pen.lineTo((0, EM))
        pen.lineTo((EM, EM))
        pen.lineTo((EM, 0))
        pen.closePath()
        return pen.glyph()
    solid = {n for i, n in enumerate(DIGITS) if i % 2 == 0}
    fb.setupGlyf({n: square() if n in solid else TTGlyphPen(None).glyph() for n in names})
    fb.setupHorizontalMetrics({n: (EM, 0) for n in names})
    fb.setupHorizontalHeader(ascent=EM, descent=0)
    fb.setupNameTable({"familyName": family, "styleName": "Regular", "psName": f"{family}-Regular"})
    fb.setupOS2(sTypoAscender=EM, sTypoDescender=0, sTypoLineGap=0, usWinAscent=EM, usWinDescent=0)
    fb.setupPost()
    out = Path(__file__).parent.parent / f"Shared/Fonts/{family}.ttf"
    fb.save(out)
    return out


def self_check_digits(path):
    """Every character advances one em, and a glyph has ink exactly when its digit is even."""
    import uharfbuzz as hb
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    glyphs = TTFont(path)["glyf"]
    for text in STRINGS:
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf, {"liga": True, "calt": True})
        shown = [(font.glyph_to_string(i.codepoint), p.x_advance) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]
        assert len(shown) == len(text) and all(a == EM for _, a in shown), (text, shown)
        for ch, (name, _) in zip(text, shown):
            filled = ch.isdigit() and int(ch) % 2 == 0
            assert (glyphs[name].numberOfContours > 0) == filled, (text, ch)
            if filled:
                box = glyphs[name]
                assert (box.xMin, box.xMax, box.yMin, box.yMax) == (0, EM, 0, EM), "ink outside the em"
    assert "GSUB" not in TTFont(path), "candidate A has no substitution rules"


def self_check(path, ink):
    """Every timer string comes out as ONE glyph, one em wide, and the on-glyph's ink is the one asked for."""
    import uharfbuzz as hb
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    for text in STRINGS:
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf, {"liga": True, "calt": True})
        shown = [(font.glyph_to_string(i.codepoint), p.x_advance) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]
        visible = [g for g in shown if g[1]]
        assert len(visible) == 1 and visible[0][0] in ("on", "off") and visible[0][1] == EM, (text, shown)
        assert sum(a for _, a in shown) == EM, (text, shown)
        assert visible[0][0] == ("off" if int(text[-1]) % 2 else "on"), (text, shown)
    glyphs = TTFont(path)["glyf"]
    box = glyphs["on"]
    assert (box.xMin, box.xMax, box.yMin, box.yMax) == ink, "wrong ink"
    assert glyphs["off"].numberOfContours == 0


for family, (ink, kind) in FONTS.items():
    out = build(family, ink, kind)
    self_check_digits(out) if kind == "digits" else self_check(out, ink)
    print(out, out.stat().st_size, "self-check ok")
