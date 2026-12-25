"""Draw every small pose in Shared/ClawdArt.swift to one PNG: python tools/preview.py out.png (needs Pillow)."""
import math
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

COLORS = {"o": "#D77757", "e": "#000000", "s": "#AEBAC8", "a": "#F2B84B", "r": "#E8574A"}
src = (Path(__file__).parent.parent / "Shared/ClawdArt.swift").read_text().split("static let poses")[1]
poses = []
for name, block in re.findall(r"\.(\w+): \[\n(.*?)\n        \],", src, re.S):
    rows = re.findall(r'"([.oesar]+)"', block)
    assert len(rows) % 15 == 0 and all(len(r) == 19 for r in rows), name
    poses += [(f"{name} {i // 15}", rows[i:i + 15]) for i in range(0, len(rows), 15)]
K, across = 9, 6
w, h = 19 * K + 30, 15 * K + 40
sheet = Image.new("RGB", (across * w, -(-len(poses) // across) * h), "#000000")
draw = ImageDraw.Draw(sheet)
for i, (name, rows) in enumerate(poses):
    x0, y0 = i % across * w + 15, i // across * h + 26
    draw.text((x0, y0 - 18), name, fill="white")
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != ".":
                draw.rectangle((x0 + x * K, y0 + y * K, x0 + x * K + K - 1, y0 + y * K + K - 1), fill=COLORS[c])
    if name.startswith("waiting"):  # the same claw as ClawShape in ClawdViews.swift, at both angles
        for angle, color in ((15, "#7A4634"), (60, COLORS["o"])):
            up, along = math.sin(math.radians(angle)), math.cos(math.radians(angle))
            px, py = 16 + 0.3 * up, 10 + up
            corners = ((-1.2 * along, -1), (2.2 + 1.6 * up, -1), (2.2 + 1.6 * up, 1), (-1.2 * along, 1))
            draw.polygon([(x0 + (px + a * along + b * up) * K, y0 + (py - a * up + b * along) * K) for a, b in corners],
                         fill=color)
sheet.save(sys.argv[1])
