"""Is Clawd on the Dynamic Island? A pass/fail gate for CI screen recordings of the simulator (needs numpy, Pillow, OpenCV).

    python3 tools/island_check.py video --surface compact  --status waiting [--rollover S] [--gate all|before|after] [--label L] [--sheet out.png] rec.mp4
    python3 tools/island_check.py video --surface expanded --status waiting ...
    python3 tools/island_check.py --self-test

The island is drawn by the widget extension, not by the app, so a check of the app's own page proves nothing about it
(an earlier build had a fixed app page and an island with no Clawd in any moving state). This check looks at the video of
the whole screen:
  1. Every frame is sorted by the height of the black island at the screen's centre: compact (a pill), expanded (a tall
     card), or in between (opening / closing; those frames are skipped and counted).
  2. In every frame of the wanted surface, the Clawd of the wanted status has to be there (body-coloured pixels in the
     shape of one of its poses) as exactly ONE pose: the pixels are matched against the poses drawn from
     Shared/ClawdArt.swift (compact) or Shared/Clawd.xcassets (expanded); an empty frame is "none", a stack of poses or
     a garbled picture is "garbled". The poses are cut out wherever they sit, so layout shifts do not matter.
  3. Over the recording, more than one pose has to show (unless the status does not move: offline).
  4. Too few frames of the surface fail too: a recording that shows nothing must not pass by having nothing to check.
`--rollover S` is the second of the video at which the timer string grows ("9:59" -> "10:00"); the frames are reported
as before / during / after (1.5 s around it), and `--gate` picks the part that decides the exit code.
Exit code 0 = pass, 1 = fail, 2 = bad use.
"""
import argparse
import re
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
UNIT = 5  # pixels per art pixel on a 3x screen: the closed island draws 5/3 point per art pixel
BODY, CUE, AMBER, RED = (215, 119, 87), (174, 186, 200), (242, 184, 75), (232, 87, 74)
COLORS = {"o": BODY, "e": (0, 0, 0), "s": CUE, "a": AMBER, "r": RED}
BIG = 290  # the big Clawd in the expanded island: 290 / 3 points
# Where to look (pixels of a 1206 x 2622 screen): the left of the closed island; the upper part for the open one.
ROI = {"compact": (20, 190, 250, 600), "expanded": (100, 800, 0, 700)}  # y0, y1, x0, x1
CENTRE_X, MIN_FRAMES = 603, {"compact": 8, "expanded": 3}
TOLERANCE = {"compact": (0.14, 0.22), "expanded": (0.22, 0.30)}  # share of the pose's area allowed to differ: (lowest, highest)
SETTLE = 0.4  # seconds after the island changed its shape before a frame counts (the picture is drawn after the shape)
MIN_SHARE = 0.25  # a frame with less than this share of the smallest pose's pixels in the area is empty


def body_mask(rgb):
    """The pixels that look like Clawd's body: orange-ish, in the video as well as in a drawing."""
    rgb = rgb.astype(int)
    return (rgb[..., 0] > 80) & (rgb[..., 0] - rgb[..., 2] > 40)


# ---- the poses -------------------------------------------------------------------------------------------------

def swift_source():
    return (ROOT / "Shared/ClawdArt.swift").read_text()


def parse_poses(text):
    """status -> list of poses; a pose is 15 rows of 19 characters."""
    block = text[text.index("static let poses"):]
    parts = re.split(r"^        \.(\w+): \[$", block, flags=re.M)
    out = {}
    for status, body in zip(parts[1::2], parts[2::2]):
        rows = re.findall(r'"([.oesar]{19})"', body)
        out[status] = [rows[i:i + 15] for i in range(0, len(rows), 15)]
    return out


def parse_actions(text):
    out = {}
    for status, names in re.findall(r"case \.(\w+): return \[((?:\.\w+(?:, )?)+)\]", text):
        out[status] = re.findall(r"\.(\w+)", names)
    return out


def claw_polygon(angle):
    """Port of ClawShape (Shared/ClawdViews.swift), in art pixels."""
    up, along = np.sin(np.radians(angle)), np.cos(np.radians(angle))
    px, py = 16.0 + 0.3 * up, 10.0 + up
    corners = [(-1.2 * along, -1.0), (2.2 + 1.6 * up, -1.0), (2.2 + 1.6 * up, 1.0), (-1.2 * along, 1.0)]
    return [((px + o * along + s * up) * UNIT, (py - o * up + s * along) * UNIT) for o, s in corners]


def render_small(rows, claw=None, dim=1.0):
    image = Image.new("RGB", (19 * UNIT, 15 * UNIT), (0, 0, 0))
    draw = ImageDraw.Draw(image)

    def cells(kind):
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c == kind:
                    draw.rectangle([x * UNIT, y * UNIT, (x + 1) * UNIT - 1, (y + 1) * UNIT - 1], fill=COLORS[kind])
    cells("o")
    if claw is not None:
        draw.polygon(claw_polygon(claw), fill=BODY)
    for kind in "esar":
        cells(kind)
    return (np.array(image).astype(float) * dim).astype(np.uint8)


def small_templates(status):
    """[(name, mask)] for the closed island: every pose of the status (with each claw angle for waiting)."""
    poses = parse_poses(swift_source())[status]
    claws = [60, 15] if status == "waiting" else [None]
    dim = 0.45 if status == "offline" else 1.0
    return [(f"pose{i}" + (f"/claw{c}" if c is not None else ""), body_mask(render_small(rows, c, dim)))
            for i, rows in enumerate(poses) for c in claws]


def big_templates(status):
    """[(name, mask)] for the expanded island: the eight frames of every action of the status, with the hat."""
    out = []
    for action in parse_actions(swift_source())[status]:
        for i in range(8):
            image = Image.open(ROOT / f"Shared/Clawd.xcassets/santa-{action}-{i}.imageset/santa-{action}-{i}.png").convert("RGBA")
            base = Image.new("RGBA", image.size, (0, 0, 0, 255))
            base.alpha_composite(image)
            rgb = cv2.resize(np.array(base.convert("RGB")), (BIG, BIG), interpolation=cv2.INTER_AREA)
            out.append((f"{action}-{i}", body_mask(rgb)))
    return out


class Poses:
    """Templates of one status and surface, with a tolerance for each."""

    def __init__(self, surface, status):
        self.surface = surface
        named = (small_templates if surface == "compact" else big_templates)(status)
        self.names = [n for n, _ in named]
        self.masks = [m.astype(np.float32) for _, m in named]
        self.area = [int(m.sum()) for m in self.masks]
        # templates with the same picture are one pose
        self.group = []
        for i, m in enumerate(self.masks):
            self.group.append(next((j for j in range(i) if np.array_equal(self.masks[j], m)), i))
        low, high = TOLERANCE[surface]
        self.tolerance = []
        for i, m in enumerate(self.masks):
            others = [int(np.abs(m - o).sum()) for j, o in enumerate(self.masks) if self.group[j] != self.group[i]]
            nearest = min(others) if others else float("inf")
            self.tolerance.append(min(max(0.4 * nearest, low * self.area[i]), high * self.area[i]))
        # Two neighbouring frames of a loop share 0.05 s on purpose (Window.overlap in ClawdMotion.swift, so no gap flashes
        # between them): a frame that is exactly the union of two poses is "pair", allowed for a moment (see settle_pairs).
        self.pairs = []
        if surface == "compact":
            firsts = [i for i in range(len(self.masks)) if self.group[i] == i]
            for a in firsts:
                for b in firsts:
                    if a < b:
                        union = np.maximum(self.masks[a], self.masks[b])
                        self.pairs.append((union, low * float(union.sum())))

    def classify(self, frame):
        """(what, group, pixels that differ, body pixels in the matched window): what = one | none | garbled."""
        y0, y1, x0, x1 = ROI[self.surface]
        area = body_mask(frame[y0:y1, x0:x1, ::-1]).astype(np.float32)  # the video is BGR
        best = None
        for i, m in enumerate(self.masks):
            if area.shape[0] < m.shape[0] or area.shape[1] < m.shape[1]:
                continue
            result = cv2.matchTemplate(area, m, cv2.TM_SQDIFF)
            value, where = cv2.minMaxLoc(result)[0], cv2.minMaxLoc(result)[2]
            if best is None or value < best[0]:
                best = (value, i, where)
        value, i, (x, y) = best
        h, w = self.masks[i].shape
        ink = int(area[y:y + h, x:x + w].sum())
        if area.sum() < MIN_SHARE * min(self.area) or ink < MIN_SHARE * min(self.area):
            return "none", self.group[i], int(value), ink
        if value <= self.tolerance[i]:
            return "one", self.group[i], int(value), ink
        for union, tolerance in self.pairs:
            if area.shape[0] >= union.shape[0] and area.shape[1] >= union.shape[1]:
                if cv2.minMaxLoc(cv2.matchTemplate(area, union, cv2.TM_SQDIFF))[0] <= tolerance:
                    return "pair", self.group[i], int(value), ink
        return "garbled", self.group[i], int(value), ink


# ---- the frames ------------------------------------------------------------------------------------------------

def island_height(frame):
    """How far down the black island reaches at the centre of the screen (from y = 60, inside the pill)."""
    column = frame[:900, CENTRE_X].max(axis=1)
    y = 60
    while y < len(column) and column[y] < 40:
        y += 1
    return y


def surface_of(height):
    return "compact" if height < 190 else "expanded" if height >= 250 else "moving"


def read_video(path):
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS) or 15
    n = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        t = capture.get(cv2.CAP_PROP_POS_MSEC) / 1000
        yield (t if t > 0 or n == 0 else n / fps), frame
        n += 1


def analyze(frames, surface, status, rollover=None):
    """frames: (seconds, BGR frame). Returns the per-frame records and the counts of the other surfaces."""
    poses = Poses(surface, status)
    records, skipped = [], {"compact": 0, "expanded": 0, "moving": 0, "settling": 0}
    previous, since, last_t = None, None, 0.0
    for t, frame in frames:
        last_t = t
        seen = surface_of(island_height(frame))
        if seen != previous:
            previous, since = seen, (t if previous is not None else -1e9)  # the first shape is as old as the recording
        if seen != surface:
            skipped[seen] += 1
            continue
        if t - since < SETTLE:
            skipped["settling"] += 1
            continue
        what, group, diff, ink = poses.classify(frame)
        phase = "all" if rollover is None else "before" if t < rollover - 1.5 else "after" if t > rollover + 1.5 else "during"
        records.append(dict(t=t, phase=phase, what=what, group=group, diff=diff, ink=ink,
                            thumb=cv2.resize(frame[0:360], (116, 35), interpolation=cv2.INTER_AREA)))  # the frame itself is dropped: a recording has hundreds
    settle_pairs(records, last_t)
    return records, skipped


MAX_OVERLAP = 0.15  # seconds: the designed overlap is 0.05 s; a stack that stays is a bug (the `wide` mask showed one for good)


def settle_pairs(records, end):
    """Runs of "pair" frames shown for no longer than MAX_OVERLAP become "overlap" (accepted); longer runs stay "garbled".
    The simulator records no frame while the screen is still, so a run is measured from its first frame to the NEXT record (or to
    `end`, the time of the last frame, when nothing follows), not from its first to its last frame: a stack that is held for
    seconds is one frame long."""
    run = []
    for index, r in enumerate(records + [None]):
        if r is not None and r["what"] == "pair":
            run.append(r)
            continue
        if run:
            stop = r["t"] if r is not None else end
            short = stop - run[0]["t"] <= MAX_OVERLAP
            for q in run:
                q["what"] = "overlap" if short else "garbled"
                q["hold"] = stop - run[0]["t"]
        run = []


def verdict(records, surface, moving, gate="all", share=1.0):
    chosen = [r for r in records if gate == "all" or r["phase"] == gate]
    ones = [r for r in chosen if r["what"] in ("one", "overlap")]
    distinct = len({r["group"] for r in chosen if r["what"] == "one"})
    reasons = []
    need = MIN_FRAMES[surface] if moving else 1  # a still picture is recorded as one frame
    if len(chosen) < need:
        reasons.append(f"only {len(chosen)} {surface} frames in the recording (need {need})")
    if len(ones) < share * len(chosen):
        reasons.append(f"{len(chosen) - len(ones)} of {len(chosen)} frames are not exactly one pose")
    if moving and len(chosen) and distinct < 2:
        reasons.append(f"{distinct} pose over the recording (a moving status shows more than one)")
    return not reasons, reasons, distinct, chosen


def sheet(records, out, columns=8, size=116):
    shown = records[:: max(1, len(records) // 24)][:24]
    if not shown:
        return
    rows = -(-len(shown) // columns)
    page = Image.new("RGB", (columns * size, rows * (size + 14)), (0, 0, 0))
    draw = ImageDraw.Draw(page)
    for n, r in enumerate(shown):
        x, y = n % columns * size, n // columns * (size + 14)
        page.paste(Image.fromarray(np.ascontiguousarray(r["thumb"][..., ::-1])), (x, y + 14))
        draw.text((x + 2, y + 1), f"{r['t']:.1f}s {r['what'][:4]} {r['ink']}", fill=(120, 255, 120) if r["what"] in ("one", "overlap") else (255, 90, 90))
    page.save(out)


def run_video(args):
    moving = args.status != "offline"
    records, skipped = analyze(read_video(args.file), args.surface, args.status, args.rollover)
    ok, reasons, distinct, chosen = verdict(records, args.surface, moving, args.gate, args.share)
    if args.lost:  # the control after the rollover: it has to have lost the figure (at most 10 % of the frames show a pose)
        shown = sum(1 for r in chosen if r["what"] in ("one", "overlap"))
        ok = len(chosen) >= MIN_FRAMES[args.surface] and shown <= 0.1 * len(chosen)
        reasons = [] if ok else [f"{shown} of {len(chosen)} frames still show a pose (the known-bad mask should have lost it)"]
    for r in records:
        print(f"  t {r['t']:6.2f} {r['phase']:6} {r['what']:8} pose {r['group']:2} off by {r['diff']:5} body {r['ink']}")
    inks = [r["ink"] for r in records] or [0]
    parts = []
    for phase in ("before", "during", "after") if args.rollover is not None else ("all",):
        part = [r for r in records if r["phase"] == phase]
        parts.append(f"{phase}={sum(1 for r in part if r['what'] in ('one', 'overlap'))}/{len(part)}")
    print(f"RESULT {args.surface} {args.label}: {'PASS' if ok else 'FAIL'}{' (expected lost)' if args.lost else ''} gate={args.gate} one-pose {sum(1 for r in chosen if r['what'] in ('one', 'overlap'))}/{len(chosen)} (overlap {sum(1 for r in chosen if r['what'] == 'overlap')}, longest {max([r['hold'] for r in records if 'hold' in r], default=0):.3f} s of {MAX_OVERLAP} allowed), "
          f"body pixels min {min(inks)} median {int(np.median(inks))} max {max(inks)}, distinct poses {distinct}, "
          f"frames {' '.join(parts)}, skipped compact {skipped['compact']} expanded {skipped['expanded']} in-between {skipped['moving']} settling {skipped['settling']}"
          + ("" if ok else " :: " + "; ".join(reasons)))
    if args.sheet:
        sheet(records, args.sheet)
    return ok


# ---- self-test -------------------------------------------------------------------------------------------------

def synthetic(surface, template, offset=(0, 0), blur=True):
    """A 1206 x 700 screen: light page, the black island (compact or expanded), and a pose drawn in it."""
    image = np.full((700, 1206, 3), (245, 242, 240), np.uint8)
    cv2.rectangle(image, (293, 42), (883, 152 if surface == "compact" else 450), (0, 0, 0), -1)
    if template is not None:
        t = template if isinstance(template, list) else [template]
        for rgb in t:
            h, w = rgb.shape[:2]
            x, y = (330, 85) if surface == "compact" else (60, 150)
            x, y = x + offset[0], y + offset[1]
            region = image[y:y + h, x:x + w]
            lit = rgb.max(axis=2) > 0
            region[lit] = rgb[lit][:, ::-1]
    if blur:
        image = cv2.GaussianBlur(image, (3, 3), 0.5)
    return image


def big_rgb(action, i):
    image = Image.open(ROOT / f"Shared/Clawd.xcassets/santa-{action}-{i}.imageset/santa-{action}-{i}.png").convert("RGBA")
    base = Image.new("RGBA", image.size, (0, 0, 0, 255))
    base.alpha_composite(image)
    return cv2.resize(np.array(base.convert("RGB")), (BIG, BIG), interpolation=cv2.INTER_AREA)


def self_test():
    text = swift_source()
    poses, actions = parse_poses(text), parse_actions(text)
    assert set(poses) == {"idle", "working", "waiting", "done", "sleeping", "offline", "limit"}, poses.keys()
    assert all(len(rows) == 15 for p in poses.values() for rows in p), "pose rows"
    assert set(actions) == set(poses), actions
    rng = np.random.default_rng(1)

    def clip(surface, status, make, n=24):
        return [(i * 0.1, make(i)) for i in range(n)]

    # every moving status: the poses it shows (a few pixels off, blurred) pass; stacked, empty, frozen and short fail
    for status in poses:
        moving = status != "offline"
        smalls = [render_small(rows, c, 0.45 if status == "offline" else 1.0)
                  for rows in poses[status] for c in ([60, 15] if status == "waiting" else [None])]
        cycle = lambda i: synthetic("compact", smalls[i % len(smalls)], (int(rng.integers(-2, 3)), int(rng.integers(-2, 3))))
        records, _ = analyze(clip("compact", status, cycle), "compact", status)
        ok, why, distinct, _ = verdict(records, "compact", moving)
        assert ok, (status, why)
        if moving:
            assert distinct >= 2, (status, distinct)
            frozen, _ = analyze(clip("compact", status, lambda i: synthetic("compact", smalls[0])), "compact", status)
            assert not verdict(frozen, "compact", True)[0], (status, "frozen")
        empty, _ = analyze(clip("compact", status, lambda i: synthetic("compact", None)), "compact", status)
        assert not verdict(empty, "compact", moving)[0], (status, "empty")
        if moving:
            short, _ = analyze(clip("compact", status, cycle, 5), "compact", status)
            assert not verdict(short, "compact", True)[0], (status, "short")
    # a stack of poses is not one pose (only possible where the poses differ enough)
    for status in ("working", "done", "limit", "sleeping"):
        smalls = [render_small(rows) for rows in poses[status]]
        stack, _ = analyze(clip("compact", status, lambda i: synthetic("compact", smalls)), "compact", status)
        assert not verdict(stack, "compact", True)[0], (status, "stack")
    # the designed 0.05 s overlap of two neighbouring poses is fine; a stack that stays is not
    done = [render_small(rows) for rows in poses["done"]]
    def hop(i):
        return synthetic("compact", done[(i // 5) % 2] if i % 5 else done)  # one frame in five shows both poses
    records, _ = analyze(clip("compact", "done", hop, 40), "compact", "done")
    assert any(r["what"] == "overlap" for r in records) and verdict(records, "compact", True)[0], "overlap"
    stuck, _ = analyze(clip("compact", "done", lambda i: synthetic("compact", done if i > 8 else done[0]), 40), "compact", "done")
    assert not verdict(stuck, "compact", True)[0], "stuck stack"
    # the hold is measured to the next record: one frame of a stack followed by silence for two seconds is a held stack
    d = [render_small(rows) for rows in poses["done"]]
    def at(times, shapes):
        return [(t, synthetic("compact", shape)) for t, shape in zip(times, shapes)]
    base = [0.0, 0.1, 0.2, 0.3]
    fine, _ = analyze(at(base + [0.4, 0.42, 0.44, 0.46, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7],
                         [d[0]] * 4 + [d] * 3 + [d[1]] * 9), "compact", "done")
    assert verdict(fine, "compact", True)[0] and any(r["what"] == "overlap" for r in fine), "a 0.04 s overlap"
    held, _ = analyze(at(base + [0.4, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.0, 3.1, 3.2],
                         [d[0]] * 4 + [d] + [d[1]] * 9), "compact", "done")
    assert not verdict(held, "compact", True)[0], "one frame of a stack held for 2 s"
    last, _ = analyze(at(base + [0.4, 0.5, 0.6, 3.0],
                         [d[0]] * 4 + [d] * 3 + [d]), "compact", "done")
    assert not verdict(last, "compact", True)[0], "a stack held until the recording ends"
    # the expanded island: the eight frames of waving pass, all of them on top of each other do not
    big = [big_rgb("waving", i) for i in range(8)]
    good, _ = analyze(clip("expanded", "waiting", lambda i: synthetic("expanded", big[i % 8])), "expanded", "waiting")
    assert verdict(good, "expanded", True)[0], verdict(good, "expanded", True)[1]
    stack, _ = analyze(clip("expanded", "waiting", lambda i: synthetic("expanded", big)), "expanded", "waiting")
    assert not verdict(stack, "expanded", True)[0], "expanded stack"
    empty, _ = analyze(clip("expanded", "waiting", lambda i: synthetic("expanded", None)), "expanded", "waiting")
    assert not verdict(empty, "expanded", True)[0], "expanded empty"
    # frames of the other surface are skipped, not judged
    mixed = [(i * 0.1, synthetic("expanded", None)) for i in range(12)] + [(2 + i * 0.1, synthetic("compact", None)) for i in range(12)]
    records, skipped = analyze(mixed, "compact", "waiting")
    assert len(records) + skipped["settling"] == 12 and skipped["expanded"] == 12, skipped
    # recordings of an earlier, broken build, cut to the top 400 rows: the island with no Clawd in a moving state must FAIL;
    # the one still frame of "offline" (the pose at 45 % opacity, as the device draws it) must pass
    empty_run = list(read_video(FIXTURES / "island-run4-waiting.mp4"))
    assert len(empty_run) > 10, len(empty_run)
    records, _ = analyze(empty_run, "compact", "waiting")
    ok, why, _, _ = verdict(records, "compact", True)
    assert not ok and all(r["what"] == "none" for r in records), (ok, why)
    real = list(read_video(FIXTURES / "island-run4-offline.mp4"))
    records, _ = analyze(real, "compact", "offline")
    ok, why, _, _ = verdict(records, "compact", False)
    assert ok and records, (why, [(r["what"], r["diff"], r["ink"]) for r in records])
    print(f"self-test ok (real offline frame: off by {records[0]['diff']} of {int(Poses('compact', 'offline').area[0])} pixels)")
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", choices=["video"])
    ap.add_argument("--surface", choices=["compact", "expanded"])
    ap.add_argument("--status")
    ap.add_argument("--rollover", type=float)
    ap.add_argument("--gate", default="all", choices=["all", "before", "after"])
    ap.add_argument("--share", type=float, default=1.0, help="share of frames that must be one pose; 1.0 (every frame) for the shipped mask")
    ap.add_argument("--lost", action="store_true", help="expect the figure to be gone (the control after the rollover); PASS = it is")
    ap.add_argument("--label", default="")
    ap.add_argument("--sheet")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("file", nargs="?")
    args = ap.parse_intermixed_args()
    if args.self_test:
        sys.exit(0 if self_test() else 1)
    if args.mode != "video" or not (args.surface and args.status and args.file):
        sys.exit(2)
    sys.exit(0 if run_video(args) else 1)
