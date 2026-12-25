"""The big Clawd (open island and lock screen), needs Pillow.

    python tools/big_poses.py OUT_DIR [--hat]   GIF previews
    python tools/big_poses.py --assets          the app's frames, into Shared/Clawd.xcassets

Clawd is built from parts, so a new action only moves parts and adds props. The part-based approach, the claw that
turns as one block, the props in front of the body, the squash-and-stretch hop and the rain cloud are adapted from
crab-runway (MIT, see THIRD_PARTY_NOTICES.md). An action is eight frames of 250 ms. One unit = one pixel of Shared/ClawdArt.swift.
"""
import json
import math
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

W, H, K, GROUND = 29, 29, 8, 26
S = K * 4  # drawn four times larger, then scaled down so turned parts get smooth edges
CARD, BODY, SHADE, INK = "#1C1C1E", "#D77757", "#A9533A", "#000000"
AMBER, CUE, PINK, MINT = "#F2B84B", "#AEBAC8", "#F28FB0", "#8FC7B5"
RED, DARK_RED, SNOW = "#D23B3B", "#A32A2E", "#F7F3EC"
LILAC, PLUM, SKY, ANGER = "#C9B1E8", "#8E6FB5", "#6FA7D6", "#E8574A"
HAT = "--hat" in sys.argv
BACK = CARD  # None draws on a clear background


def box(d, x, y, w, h, color):
    d.rectangle((round(x * S), round(y * S), round((x + w) * S) - 1, round((y + h) * S) - 1), fill=color)


class Frame:
    def __init__(self):
        self.im = Image.new("RGBA", (W * S, H * S), BACK or "#00000000")
        self.d = ImageDraw.Draw(self.im)

    def box(self, x, y, w, h, color):
        box(self.d, x, y, w, h, color)

    def done(self):
        im = self.im.resize((W * K, H * K), Image.Resampling.BOX)
        return im.convert("RGB") if BACK else im

    def clawd(self, lift=0, squash=0, eyes="open", look=0, left=0, right=0, tuck=0, sway=0, pom=0):
        """lift: units off the ground. squash: units pressed down. tuck: units the legs are pulled in, one number or
        one per leg.
        left, right: how far an arm is turned up from level, in degrees (None = hidden). sway: degrees the whole
        figure leans, turning on its feet."""
        self.box(9 + lift / 4, GROUND, 11 - lift / 2, 0.5, "#000000")
        layer = Image.new("RGBA", self.im.size, BODY + "00")
        d = ImageDraw.Draw(layer)
        bottom = GROUND - 2 - lift
        top = bottom - 8 + squash
        for x, pull in zip((8, 10, 18, 20), tuck if isinstance(tuck, tuple) else (tuck,) * 4):
            box(d, x, bottom, 1, 2 - pull, BODY)
        wide = 0.5 if squash else 0
        box(d, 8 - wide, top, 13 + 2 * wide, 8 - squash, BODY)
        shoulder = top + 5 - squash / 2
        for angle, edge, out in ((left, 8 - wide, -1), (right, 21 + wide, 1)):
            if angle is not None:
                self.arm(d, edge, shoulder, out, angle)
        ey = top + 2 - squash / 2
        for x in (10 + look, 18 + look):
            if eyes == "open":
                box(d, x, ey, 1, 2, INK)
            elif eyes == "low":
                box(d, x, ey + 1, 1, 1, INK)
            elif eyes == "shut":
                box(d, x - 0.5, ey + 1, 2, 0.5, INK)
            elif eyes == "happy":
                box(d, x, ey, 1, 1, INK)
                box(d, x - 1, ey + 1, 1, 1, INK)
                box(d, x + 1, ey + 1, 1, 1, INK)
            elif eyes == "sad":
                box(d, x - 0.5, ey + 1, 2, 1, INK)
                rise = -0.8 if x < 14 else 0.8  # brows go up towards the middle
                d.line(((x - 1) * S, (ey - 0.2 - rise / 2) * S, (x + 2) * S, (ey - 0.2 + rise / 2) * S), INK, S // 2)
        if HAT:
            self.hat(d, 9, top + 0.5, pom)
        if sway:
            layer = layer.rotate(-sway, Image.Resampling.BICUBIC, center=(14.5 * S, GROUND * S))
        self.im.alpha_composite(layer)
        self.d = ImageDraw.Draw(self.im)

    @staticmethod
    def arm(d, edge, y, out, angle):
        """The whole claw turns as one block, two units thick; a raised claw reaches further than a resting one."""
        turn = math.radians(angle)
        reach = 2 + 2 * max(0, math.sin(turn))
        # The pivot slides outwards while the claw goes up, so an upright claw stands beside the body.
        px, py = edge + out * max(0, math.sin(turn)), y + max(0, math.sin(turn))
        ax, ay = out * math.cos(turn), -math.sin(turn)
        nx, ny = -ay, ax
        inside = 0.5 * math.cos(turn)
        corners = [(-inside, -1), (reach, -1), (reach, 1), (-inside, 1)]
        d.polygon([((px + a * ax + n * nx) * S, (py + a * ay + n * ny) * S) for a, n in corners], fill=BODY)

    @staticmethod
    def hat(d, x, y, pom):
        for n, (a, b) in enumerate(((1, 9), (1, 9), (2, 9), (3, 9), (4, 10), (6, 10))):
            box(d, x + a, y - 3 - n, b - a, 1, RED)
        box(d, x + 7, y - 5, 2, 2, DARK_RED)
        box(d, x + 10, y - 7 + pom, 1, 1, RED)
        box(d, x + 10, y - 6 + pom, 2, 2, SNOW)
        box(d, x, y - 2, 10, 2, SNOW)


def typing(i):
    f = Frame()
    look = (-1, -1, 0, 0, 1, 1, 0, 0)[i]
    f.clawd(eyes="shut" if i == 7 else "low", look=look, left=None, right=None, pom=(i // 2 % 2) * 0.5)
    g = GROUND
    f.box(5.5, g - 3.5, 18, 3.5, "#5F5878")
    f.box(5.5, g - 0.5, 18, 0.5, "#3F3A54")
    lit = (1, 4, 2, 5, 0, 3, 1, 5)[i]
    for n in range(6):
        f.box(6.5 + 2.8 * n, g - 3, 2, 1, "#F6EDFF" if n == lit else "#A79CC8")
    f.box(10, g - 1.5, 9, 0.5, "#A79CC8")
    down = i % 2
    for x, y in ((8, g - 5.5 + down), (19, g - 4.5 - down)):
        f.box(x + 0.5, y + 0.5, 2, 2, SHADE)
        f.box(x, y, 2, 2, BODY)
    for n in range(3):
        if i // 2 > n:
            f.box((2 if HAT else 11) + 2.5 * n, 12 if HAT else 11, 1, 1, CUE)
    return f.done()


def waving(i):
    f = Frame()
    hop = (0, 0, 0, 0, 1, 0, 1, 0)[i]
    f.clawd(lift=hop, eyes="shut" if i == 3 else "happy" if i > 3 else "open", right=(84, 48)[i % 2],
            sway=(-2, 0, 2, 0)[i % 4], pom=(i % 2) * 0.5)
    if i % 4 != 3:
        x, y = (4, 9) if HAT else (13.5, 7)
        y -= i % 4 == 1
        f.box(x, y, 2, 4, AMBER)
        f.box(x, y + 5, 2, 1.5, AMBER)
    return f.done()


CONFETTI = ((3, 2, AMBER), (7, 5, PINK), (11, 1, MINT), (17, 3, PINK), (22, 1, AMBER), (26, 4, MINT), (24, 8, CUE),
            (4, 9, CUE))


def hopping(i):
    lift, squash, tuck, arms, eyes, pom = (
        (0, 2, 0, -15, "shut", 0.5), (3, 0, 0, 10, "happy", 0.5), (6, 0, 1, 45, "happy", 0), (7, 0, 1, 60, "happy", -0.5),
        (5, 0, 0, 45, "happy", -1), (0, 2, 0, -15, "happy", 0.5), (0, 0, 0, 55, "happy", 0), (0, 0, 0, 0, "happy", 0))[i]
    f = Frame()
    if i >= 2:
        for n, (x, y, color) in enumerate(CONFETTI):
            fall = y + (i - 2) * (2 + n % 3)
            if fall < GROUND - 1:
                f.box(x + (i + n) % 2, fall, 1, 1, color)
    f.clawd(lift=lift, squash=squash, tuck=tuck, left=arms, right=arms, eyes=eyes, pom=pom)
    return f.done()


def reading(i):
    f = Frame()
    look = (-1, 0, 1, -1, 0, 1, 0, 0)[i]
    f.clawd(eyes="shut" if i == 7 else "open", look=look, left=None, right=None, pom=(i // 4) * 0.5)
    y = GROUND - 5.5
    f.box(7.5, y, 14, 4.5, PLUM)
    for x in (8, 15):
        f.box(x, y + 0.5, 6, 3.5, SNOW)
        for n, w in enumerate((4.5, 4, 3)):
            f.box(x + 0.75, y + 1 + n, w, 0.4, LILAC)
    if i >= 6:  # a page goes over
        f.box(15 if i == 6 else 11.5, y + 0.2, 3.5, 3.8, "#E6DCCB")
    for x in (6, 21):
        f.box(x, y + 1, 2, 2, BODY)
    return f.done()


def tea(i):
    f = Frame()
    sip = 3 <= i <= 5
    f.clawd(eyes="shut" if sip else "open", left=0, right=None, pom=0.5 if sip else 0)
    y = GROUND - (6.3 if sip else 5)
    f.box(12.3, y + 0.8, 1.2, 2, LILAC)
    f.box(12.8, y + 1.3, 0.7, 1, BODY)
    f.box(13.5, y, 5, 4, LILAC)
    f.box(13.5, y, 5, 0.8, PLUM)
    f.box(18, y + 1.4, 2.5, 2.5, SHADE)
    f.box(17.8, y + 1, 2.2, 2.2, BODY)
    if not sip:
        for n, x in enumerate((14.5, 16.7)):
            up = (i + 2 * n) % 4
            f.box(x + (up % 2) * 0.5, y - 1.5 - up, 0.7, 1.2, SNOW if up < 2 else CUE)
    return f.done()


def butterfly(i):
    """Idle: the eyes follow a butterfly until it lands on Clawd's head (or on the bobble of the hat)."""
    rest = (20, 10) if HAT else (14.2, 15.2)
    x, y = ((3, 14), (5, 10), (9, 6), (14, 4), (19, 5), rest, rest, (25, 7))[i]
    f = Frame()
    f.clawd(eyes="shut" if i == 6 else "happy" if i == 5 else "open", look=(-1, -1, -1, 0, 1, 0, 0, 1)[i],
            right=25 if i in (5, 6) else 0)
    w = (2.4, 1.2)[i % 2]
    for side in (-w, 0.6):
        f.box(x + side, y - 3, w, 2.2, LILAC)
        f.box(x + side + (0.4 if side < 0 else 0), y - 0.8, w - 0.4, 1.5, PINK)
    f.box(x, y - 3.2, 0.6, 4, "#5A4A70")
    return f.done()


def sleeping(i):
    """Belly up, feet in the air: the pose from code-with-clawd."""
    f = Frame()
    g, breath = GROUND, (0, 0.5, 1, 1, 0.5, 0, 0, 0)[i]
    f.box(7, g, 16, 0.5, "#000000")
    kick = 1 if i in (4, 6) else 0
    for n, x in enumerate((9, 11, 17, 19)):
        f.box(x, g - 6 - breath + (kick if n == 3 else 0), 1, 2.5, BODY)
    f.box(8, g - 4 - breath, 13, 4 + breath, BODY)
    f.box(6, g - 2, 17, 2, BODY)
    for x in (9.5, 17.5):  # as far apart as when awake
        f.box(x, g - 2.2 - breath / 2, 2, 0.5, INK)
    if HAT:  # slipped off
        for n, (a, b) in enumerate(((0, 5), (0, 5), (1, 5), (2, 4))):
            f.box(23 + a, g - 2 - n, b - a, 1, RED)
        f.box(26.5, g - 6, 1.5, 1.5, SNOW)
        f.box(22.5, g - 1, 6, 1, SNOW)
    for start, size in ((0, 0.6), (4, 0.8)):
        t = (i - start) % 8
        if t < 6:
            x, y = 22 + t * 0.6, g - 7 - t * 1.8
            f.box(x, y, 4 * size, size, CUE)
            f.box(x + 2 * size, y + size, size, size, CUE)
            f.box(x + size, y + 2 * size, size, size, CUE)
            f.box(x, y + 3 * size, 4 * size, size, CUE)
    return f.done()


def gloomy(i):
    """Offline: a small rain cloud."""
    f = Frame()
    x, y = 14 + (0, 0.5, 1, 0.5, 0, -0.5, -1, -0.5)[i], 1.5 if HAT else 5
    for a, b, w, h, color in ((-4, 0, 6, 2, "#8B90A3"), (-6, 1.5, 11, 2, "#8B90A3"), (-7, 3.5, 14, 2.5, "#8B90A3"),
                              (-3, 0.7, 3, 0.8, "#AEB3C2"), (-5.5, 2.5, 4, 0.8, "#AEB3C2")):
        f.box(x + a, y + b, w, h, color)
    for n, a in enumerate((8.5, 11.5, 18.5, 21.5) if not HAT else (4.5, 7, 21.5, 23.5)):
        fall = y + 6.5 + (i * 1.5 + n * 2.5) % 9
        f.box(a, fall, 0.7, 1.5, SKY)
    f.clawd(eyes="sad", left=-50, right=-50, squash=0.5 if i % 4 < 2 else 0, pom=1)
    return f.done()


def sulking(i):
    """Usage almost gone: a glare and a tapping foot, then the face turns away in a huff."""
    f = Frame()
    away = i >= 4
    f.clawd(eyes="none", tuck=(0, 0, 0, i % 2), pom=0 if away else 0.5)
    y = GROUND - 8
    for x, slope in ((10, 0.6), (18, -0.6)):
        if away:  # both eyes shut and moved to one side
            x = 9 if x == 10 else 14.5
            f.box(x - 0.5, y + 1, 2, 0.5, INK)
        else:
            f.box(x, y, 1, 2, INK)
        f.d.line(((x - 0.8) * S, (y - 0.7 - slope) * S, (x + 1.8) * S, (y - 0.7 + slope) * S), INK, S // 2)
    size = (0.85, 1.1)[i // 2 % 2]
    x, y = (25, 11) if HAT else (22.5, 11)
    for a in (-1, 1):
        for b in (-1, 1):
            f.box(x + a * size - 0.45, y + b * 1.9 * size - 0.9, 0.9, 1.8, ANGER)
            f.box(x + a * 1.9 * size - 0.9, y + b * size - 0.45, 1.8, 0.9, ANGER)
    if i in (5, 6, 7):  # hmph
        t = i - 5
        f.box(4.8 - 1.4 * t, GROUND - 6.5 - 0.8 * t, 1.6 + 0.3 * t, 1.4 + 0.3 * t, CUE)
    return f.done()


ACTIONS = {"typing": typing, "waving": waving, "hopping": hopping, "reading": reading, "tea": tea,
           "butterfly": butterfly, "sleeping": sleeping, "gloomy": gloomy, "sulking": sulking}


def export_assets():
    """Nine actions, eight frames, with and without the hat: 12 pixels per unit, sharp at 4 points on a 3x screen."""
    global HAT, BACK, K, S
    BACK, K, S = None, 12, 48
    root = Path(__file__).parent.parent / "Shared/Clawd.xcassets"
    info = {"info": {"author": "xcode", "version": 1}}
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir()
    (root / "Contents.json").write_text(json.dumps(info))
    for HAT in (False, True):
        for name, draw in ACTIONS.items():
            for i in range(8):
                asset = f"{'santa-' if HAT else ''}{name}-{i}"
                folder = root / f"{asset}.imageset"
                folder.mkdir()
                draw(i).quantize(64, Image.Quantize.FASTOCTREE).save(folder / f"{asset}.png", optimize=True)
                image = {"idiom": "universal", "filename": f"{asset}.png", "scale": "3x"}
                (folder / "Contents.json").write_text(json.dumps({"images": [image], **info}))


if __name__ == "__main__":
    if "--assets" in sys.argv:
        export_assets()
        sys.exit()
    out = Path(sys.argv[1])
    frames = {name: [draw(i) for i in range(8)] for name, draw in ACTIONS.items()}
    for name, ims in frames.items():
        ims[0].save(out / f"{name}.gif", save_all=True, append_images=ims[1:], duration=250, loop=0)
    w, h, gap, across = W * K, H * K, 12, 3
    down = math.ceil(len(frames) / across)
    together = []
    for i in range(8):
        im = Image.new("RGB", (across * w + (across + 1) * gap, down * h + (down + 1) * gap), "#000000")
        for n, ims in enumerate(frames.values()):
            im.paste(ims[i], (gap + n % across * (w + gap), gap + n // across * (h + gap)))
        together.append(im)
    together[0].save(out / "big-poses.gif", save_all=True, append_images=together[1:], duration=250, loop=0)
    sheet = Image.new("RGB", (8 * w, len(frames) * h))
    for n, ims in enumerate(frames.values()):
        for i, im in enumerate(ims):
            sheet.paste(im, (i * w, n * h))
    sheet.save(out / "sheet.png")
