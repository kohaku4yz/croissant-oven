"""Is the big Clawd really animating? Checks for CI screenshots of the island's page (needs Pillow and numpy).

    python3 tools/pose_check.py series --label L --origin E --boundary S --sheet out.png shot.png ...
    python3 tools/pose_check.py probe  --label L --origin E --boundary S --late T --sheet out.png shot.png ...
    python3 tools/pose_check.py --self-test

Shots are named `<n>-<unix seconds>.png`; the timer of a mask with start 0 shows `seconds - origin` seconds, so a shot's
timer age is known, and `--boundary` is the age at which the timer string grows ("9:59" -> "10:00": 600).

series: the big preview must show exactly ONE of the eight frames of its loop in every shot (the frames are in
Shared/Clawd.xcassets; their pixels, laid over the card colour, are matched exactly), and more than one distinct frame
over the series. A garbled picture (frames on top of each other), an empty one or three dots all fail. Two neighbouring
frames overlap for 0.05 s by design, so a small mismatch is allowed (THRESHOLD pixels); a stack of frames is far above.
probe: two white squares masked by the same timer, one drawn at launch and one created later: prints their on / off state
shot by shot, and whether each toggled after the boundary.
Exit code 0 = every check passed, 1 = a check failed, 2 = bad use.
"""
import argparse
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).parent.parent
CARD = (28, 28, 30)
POS, SIDE = (102, 450), 348  # the big preview in a 1206-point-wide screenshot: x, y, and its side in pixels
THRESHOLD = 3500  # pixels that differ from the best frame; a stack of frames differs by 12000 or more
FRAMES = 8


def frames(assets, prefix):
    out = []
    for i in range(FRAMES):
        image = Image.open(Path(assets) / f"{prefix}-{i}.imageset/{prefix}-{i}.png").convert("RGBA")
        base = Image.new("RGBA", image.size, CARD + (255,))
        base.alpha_composite(image)
        out.append(np.array(base.convert("RGB")).astype(int))
    return out


def crop(image, dx=0, dy=0):
    x, y = POS[0] + dx, POS[1] + dy
    return np.array(image.convert("RGB").crop((x, y, x + SIDE, y + SIDE))).astype(int)


def differing(a, b):
    return int((np.abs(a - b).max(axis=2) > 40).sum())


def classify(image, expected):
    """(what, index of the best frame, pixels that differ from it)"""
    shot = crop(image)
    ink = int((np.abs(shot - np.array(CARD)).max(axis=2) > 40).sum())
    best = min((differing(shot, e), i) for i, e in enumerate(expected))
    if best[0] > THRESHOLD:  # the page may sit a pixel or two off: look around before giving up
        for dx in (-2, 0, 2):
            for dy in (-2, 0, 2):
                shot = crop(image, dx, dy)
                best = min(best, *((differing(shot, e), i) for i, e in enumerate(expected)))
    if ink < 500:
        return "none", best[1], best[0]
    return ("one" if best[0] <= THRESHOLD else "garbled"), best[1], best[0]


def seconds_of(path):
    found = re.search(r"-(\d{9,})\.png$", str(path))
    return int(found[1]) if found else None


def sheet(tiles, out):
    """tiles: (image, caption, ok). A contact sheet of the crops, one row of eight per line."""
    size, columns = 116, 8
    rows = -(-len(tiles) // columns)
    page = Image.new("RGB", (columns * size, rows * (size + 14)), (0, 0, 0))
    draw = ImageDraw.Draw(page)
    for n, (image, caption, ok) in enumerate(tiles):
        x, y = n % columns * size, n // columns * (size + 14)
        page.paste(image.resize((size, size)), (x, y + 14))
        draw.text((x + 2, y + 1), caption, fill=(120, 255, 120) if ok else (255, 90, 90))
    page.save(out)


def series(args):
    expected = frames(ROOT / "Shared/Clawd.xcassets", "santa-butterfly")
    rows, tiles, poses = [], [], set()
    for path in args.shots:
        image = Image.open(path)
        what, pose, diff = classify(image, expected)
        age = seconds_of(path) - args.origin
        phase = "before" if age < args.boundary - 2 else "during" if age <= args.boundary + 2 else "after"
        rows.append((age, phase, what, pose, diff))
        if what == "one":
            poses.add(pose)
        tiles.append((Image.fromarray(crop(image).astype("uint8")), f"{age} {what[:4]} {pose}", what == "one"))
        print(f"  age {age:>6} {phase:6} {what:8} frame {pose} off by {diff}")
    if args.sheet:
        sheet(tiles, args.sheet)
    bad = [r for r in rows if r[2] != "one"]
    by_phase = {p: (sum(1 for r in rows if r[1] == p and r[2] == "one"), sum(1 for r in rows if r[1] == p))
                for p in ("before", "during", "after")}
    ok = bool(rows) and not bad and len(poses) > 1
    parts = " ".join(f"{p}={a}/{b}" for p, (a, b) in by_phase.items())
    print(f"RESULT series {args.label}: {'PASS' if ok else 'FAIL'} one-pose shots {parts}, distinct poses {len(poses)}, "
          f"bad {len(bad)} of {len(rows)}")
    return ok


def probe(args):
    rows, tiles = [], []
    for path in args.shots:
        image = Image.open(path).convert("RGB")
        width, height = image.size
        data = np.array(image.crop((0, int(height * 0.15), width, int(height * 0.9)))).astype(int)
        white = data.min(axis=2) > 200
        left, right = int(white[:, : width // 2].sum()), int(white[:, width // 2:].sum())
        age = seconds_of(path) - args.origin
        rows.append((age, left > 30000, right > 30000))
        tiles.append((image.crop((0, int(height * 0.4), width, int(height * 0.6))).resize((116, 25)),
                      f"{age} L{int(left > 30000)}R{int(right > 30000)}", True))
        print(f"  age {age:>6}  drawn-at-launch {'ON ' if left > 30000 else 'off'} ({left:>6})   created-late "
              f"{'ON ' if right > 30000 else 'off'} ({right:>6})")
    if args.sheet:
        sheet([(t[0].resize((116, 116)), t[1], t[2]) for t in tiles], args.sheet)
    created = args.late - args.origin  # the timer age at which the second view was created
    first = len({r[1] for r in rows if r[0] > args.boundary + 2}) > 1
    second = len({r[2] for r in rows if r[0] > created + 1}) > 1
    print(f"RESULT probe {args.label}: {'PASS' if first and second else 'FAIL'} after the boundary the view drawn at "
          f"launch toggles={first}, the view created later toggles={second}, shots {len(rows)}")
    return first and second


def self_test():
    expected = frames(ROOT / "Shared/Clawd.xcassets", "santa-butterfly")
    with tempfile.TemporaryDirectory() as folder:
        def page(name, parts):
            image = Image.new("RGB", (1206, 2622), CARD)
            for index in parts:
                piece = Image.fromarray(expected[index].astype("uint8"))
                mask = Image.fromarray(((np.abs(expected[index] - np.array(CARD)).max(axis=2) > 0) * 255).astype("uint8"))
                image.paste(piece, POS, mask)
            return image
        for index in range(FRAMES):
            assert classify(page("x", [index]), expected)[0] == "one"
        assert classify(page("x", [0, 1]), expected)[0] == "one"  # the 0.05 s overlap of neighbours is allowed
        assert classify(page("x", range(FRAMES)), expected)[0] == "garbled"
        assert classify(page("x", []), expected)[0] == "none"
        for who in ((0, 1, 2, 3), (2, 4, 5, 6, 7), tuple(range(FRAMES))):
            assert classify(page("x", who), expected)[0] == "garbled", who
    print("self-test ok")
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", choices=["series", "probe"])
    ap.add_argument("--label", default="")
    ap.add_argument("--origin", type=int)
    ap.add_argument("--boundary", type=int)
    ap.add_argument("--late", type=int)
    ap.add_argument("--sheet")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("shots", nargs="*")
    args = ap.parse_intermixed_args()
    if args.self_test:
        sys.exit(0 if self_test() else 1)
    if not args.mode or args.origin is None or args.boundary is None or not args.shots:
        sys.exit(2)
    sys.exit(0 if (series if args.mode == "series" else probe)(args) else 1)
