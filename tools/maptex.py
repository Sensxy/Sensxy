"""Draws the printed street map used on the FlightRadar item (assets/src/map_texture.png).

    python tools/maptex.py
"""
import math, os, random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "src", "map_texture.png")
FONT_DIR = os.environ.get("FONT_DIR", r"C:\Windows\Fonts")
W, H = 2100, 1450
rnd = random.Random(12)

im = Image.new("RGB", (W, H), "#e4dcc6")
d = ImageDraw.Draw(im)
small = ImageFont.truetype(os.path.join(FONT_DIR, "GARAIT.TTF"), 30)
title = ImageFont.truetype(os.path.join(FONT_DIR, "GARA.TTF"), 64)

# city blocks
BLOCK = ["#d2c7a8", "#cfc3a2", "#d6ccae"]
xs = [0]
while xs[-1] < W:
    xs.append(xs[-1] + rnd.randint(150, 230))
ys = [0]
while ys[-1] < H:
    ys.append(ys[-1] + rnd.randint(120, 190))
for x0, x1 in zip(xs, xs[1:]):
    for y0, y1 in zip(ys, ys[1:]):
        c = "#b9bf9c" if rnd.random() < .06 else rnd.choice(BLOCK)   # the odd park
        d.rectangle((x0 + 14, y0 + 14, x1 - 14, y1 - 14), fill=c, outline="#a99c7c", width=2)
# a couple of main roads
for x in xs[3::4]:
    d.rectangle((x - 12, 0, x + 12, H), fill="#e8cf86", outline="#a58d4e", width=2)
for y in ys[2::3]:
    d.rectangle((0, y - 12, W, y + 12), fill="#e8cf86", outline="#a58d4e", width=2)

# a lake on the left and the river feeding it
d.ellipse((-260, 820, 520, 1600), fill="#8f9fa0", outline="#677677", width=4)
pts = [(260, 1000), (520, 860), (760, 900), (1000, 760), (1300, 720), (1600, 560), (2100, 520)]
d.line(pts, fill="#8f9fa0", width=46, joint="curve")
d.text((40, 1250), "The lake", font=small, fill="#4f5d5e")

# street names
names = ["Harbor Rd", "Pine St", "Elm Ave", "Mill St", "Bridge Rd", "Church St", "Canal St"]
for i, x in enumerate(xs[3::4][:3]):
    t = Image.new("RGBA", (300, 40), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((0, 0), names[i], font=small, fill="#5a4a2a")
    im.paste(t.rotate(90, expand=True), (int(x) - 15, 180 + i * 140), t.rotate(90, expand=True))
for i, y in enumerate(ys[2::3][:3]):
    d.text((xs[1] + 30, y - 16), names[3 + i], font=small, fill="#5a4a2a")

# title box
d.rectangle((W - 620, 40, W - 40, 190), fill="#efe8d4", outline="#3b3021", width=4)
d.text((W - 590, 60), "Town Map", font=title, fill="#2c241a")
d.text((W - 590, 140), "not to scale", font=small, fill="#5a4a2a")

# the route, drawn on in red marker, wobbly
route = [(260, 1250), (420, 1120), (700, 1080), (900, 880), (1180, 850), (1400, 640), (1640, 430)]
dense = []
for (x0, y0), (x1, y1) in zip(route, route[1:]):
    for k in range(20):
        t = k / 20
        dense.append((x0 + (x1 - x0) * t + rnd.uniform(-3, 3), y0 + (y1 - y0) * t + rnd.uniform(-3, 3)))
dense.append(route[-1])
for i in range(0, len(dense) - 1, 2):   # dashed
    d.line(dense[i:i + 2], fill="#9a1b12", width=20)
x, y = route[-1]
d.line((x - 40, y - 40, x + 40, y + 40), fill="#9a1b12", width=24)
d.line((x - 40, y + 40, x + 40, y - 40), fill="#9a1b12", width=24)
d.ellipse((x - 95, y - 95, x + 95, y + 95), outline="#9a1b12", width=12)

# age it: a stain and a soft blur
st = Image.new("L", (W, H), 0)
ImageDraw.Draw(st).ellipse((1300, 900, 1900, 1400), fill=90)
st = st.filter(ImageFilter.GaussianBlur(80))
im = Image.composite(Image.new("RGB", (W, H), "#a8885a"), im, st)
im = im.filter(ImageFilter.GaussianBlur(.6))
im.save(OUT, optimize=True)
print("wrote", OUT)
