"""The app icon, a steaming croissant: 32 x 32 pixels, 32 px each. usage: app_icon.py   (writes App/AppIcon.xcassets)"""
import json
import math
from pathlib import Path

from PIL import Image

CREAM, WHITE, SEAM, ROLL, LIGHT = (246, 227, 197), (255, 255, 255), (169, 95, 42), (231, 168, 84), (248, 207, 133)
EDGES = (-68, -25, 25, 68)                                       # the seams between the five rolls, in degrees
STEAM = [(0, 0), (0, 1), (1, 2), (1, 3), (0, 4), (0, 5), (-1, 6), (-1, 7)]


def steam(im, x, y, flip=False):
    for dx, dy in STEAM:
        for wide in (0, 1):
            im.putpixel((x + (-dx if flip else dx) + wide, y + dy), WHITE)


def croissant(im, cx, cy):
    """An arch with the tips down; (cx, cy) is the middle of its outer ellipse."""
    for y in range(32):
        for x in range(32):
            dx, dy = x + .5 - cx, y + .5 - cy
            outer = (dx / 13.4) ** 2 + (dy / 10.4) ** 2
            inner = (dx / 5.8) ** 2 + ((dy - 7.6) / 5.4) ** 2
            if outer > 1 or inner < 1 or dy > 7.2 - max(0, abs(dx) - 9) * .5:
                continue
            turn = math.degrees(math.atan2(dx, -(dy - 5)))       # 0 at the top, + to the right
            lean = turn + (outer - .6) * (10 if turn > 0 else -10)     # the seams bend towards the tips
            seam = min(abs(lean - edge) for edge in EDGES) < (4.5 if abs(turn) < 40 else 6)
            roll = sum(lean > edge for edge in EDGES)
            im.putpixel((x, y), SEAM if seam else ROLL if roll % 2 else LIGHT)


def icon():
    im = Image.new('RGB', (32, 32), CREAM)
    steam(im, 9, 4)
    steam(im, 15, 2, flip=True)
    steam(im, 21, 4)
    croissant(im, 16, 22.5)
    return im


if __name__ == '__main__':
    catalog = Path(__file__).resolve().parent.parent / 'App/AppIcon.xcassets'
    folder = catalog / 'AppIcon.appiconset'
    folder.mkdir(parents=True, exist_ok=True)
    info = {'author': 'xcode', 'version': 1}
    (catalog / 'Contents.json').write_text(json.dumps({'info': info}) + '\n')
    (folder / 'Contents.json').write_text(json.dumps({'images': [
        {'filename': 'icon.png', 'idiom': 'universal', 'platform': 'ios', 'size': '1024x1024'}], 'info': info}) + '\n')
    icon().resize((1024, 1024), Image.NEAREST).quantize(8).convert('RGB').save(folder / 'icon.png', optimize=True)
