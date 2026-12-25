"""Is Clawd on the screenshot? A pass/fail check for the island's settings page (needs Pillow).

    python3 tools/figure_check.py --baseline good1.png [--baseline good2.png] shot.png [shot2.png ...]
    python3 tools/figure_check.py --self-test

The figures are the only large coloured (saturated) shapes in the upper part of the page: the big preview and the
status grid. When the mask text is cut to "...", the pictures show only through three dots and that area is nearly
empty. A shot passes when its count of coloured pixels is at least RATIO (0.6) of the lowest baseline, taken from
screenshots of the same page with a young timer. The two numbers are printed for every shot.
Exit code: 0 all shots pass, 1 at least one fails, 2 bad use.
"""
import argparse
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

RATIO = 0.6
TOP, BOTTOM = 0.10, 0.70  # the part of the page with the big preview and the grid, as fractions of the height
SATURATION = 60  # max - min of the colour channels: the page is black, grey and white, the figures are coloured


def coloured(path):
    image = Image.open(path).convert("RGB")
    width, height = image.size
    crop = image.crop((0, int(height * TOP), width, int(height * BOTTOM)))
    r, g, b = crop.split()
    spread = ImageChops.subtract(ImageChops.lighter(ImageChops.lighter(r, g), b),
                                 ImageChops.darker(ImageChops.darker(r, g), b))
    return sum(spread.histogram()[SATURATION + 1:])


def check(baselines, shots, ratio=RATIO):
    good = min(coloured(p) for p in baselines)
    if good < 500:
        print(f"baseline is nearly empty ({good} coloured pixels): the page did not draw")
        return None
    results = []
    for shot in shots:
        count = coloured(shot)
        ok = count >= ratio * good
        print(f"{'PRESENT' if ok else 'MISSING'} {shot}: {count} coloured pixels, baseline {good} (need {int(ratio * good)})")
        results.append(ok)
    return results


def self_test():
    """Made-up pictures: a page with figures, the same page with three dots left, and an empty page."""
    with tempfile.TemporaryDirectory() as folder:
        def page(name, figures, dots):
            image = Image.new("RGB", (390, 840), (18, 18, 20))
            draw = ImageDraw.Draw(image)
            draw.rectangle((10, 300, 380, 304), fill=(240, 240, 240))  # white text, never counted
            for i in range(figures):
                x, y = 20 + i % 3 * 120, 100 + i // 3 * 100
                draw.rectangle((x, y, x + 57, y + 45), fill=(215, 119, 87))
            for i in range(dots):
                draw.rectangle((30 + i * 120, 190, 33 + i * 120, 193), fill=(215, 119, 87))
            path = str(Path(folder) / name)
            image.save(path)
            return path

        good, other = page("good.png", 7, 0), page("other.png", 6, 0)
        dots, empty = page("dots.png", 1, 3), page("empty.png", 0, 0)
        assert check([good], [good, other]) == [True, True]
        assert check([good], [dots, empty]) == [False, False]
        assert check([empty], [good]) is None
    print("self-test ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="append", default=[])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("shots", nargs="*")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        sys.exit(0)
    if not args.baseline or not args.shots:
        sys.exit(2)
    results = check(args.baseline, args.shots)
    sys.exit(2 if results is None else 0 if all(results) else 1)
