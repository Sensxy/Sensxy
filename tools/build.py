"""Builds the fog-town / survival-horror SVGs used by the profile README.

The pictures are Blender renders (assets/src/*.png), made by the scene scripts in tools/:
    blender -b --factory-startup --python tools/scene_header.py   (also scene_letter, scene_items,
    scene_memos, typewriter; run tools/maptex.py before scene_items)
Then wrap them in SVG with text, fog drift and the heart monitor:
    python tools/build.py

Lettering is converted to outlines so the images look the same everywhere
(GitHub serves README images with no web fonts). Faces: Garamond and Courier New.
Point FONT_DIR at a folder holding GARA.TTF, GARAIT.TTF, cour.ttf and courbd.ttf if you are not on Windows.
The previous design lives in archive/space-terminal/.
"""
import base64, io, math, os, random
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from PIL import Image, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets")
SRC = os.path.join(OUT, "src")
FONT_DIR = os.environ.get("FONT_DIR", r"C:\Windows\Fonts")
FONTS = {"serif": "GARA.TTF", "italic": "GARAIT.TTF", "type": "cour.ttf", "typeb": "courbd.ttf"}


# ------------------------------------------------------------------ lettering
class Font:
    def __init__(self, path):
        self.f = TTFont(path)
        self.gs = self.f.getGlyphSet()
        self.cmap = self.f.getBestCmap()
        self.upm = self.f["head"].unitsPerEm
        self.hmtx = self.f["hmtx"]

    def _g(self, ch):
        return self.cmap.get(ord(ch)) or self.cmap.get(ord("?"))

    def width(self, s, size, track=0):
        k = size / self.upm
        return sum(self.hmtx[self._g(c)][0] * k + track for c in s) - (track if s else 0)

    def d(self, s, x, y, size, anchor="start", track=0):
        k = size / self.upm
        cx = x - self.width(s, size, track) * {"start": 0, "middle": .5, "end": 1}[anchor]
        pen = SVGPathPen(self.gs, ntos=lambda v: ("%.1f" % v).rstrip("0").rstrip("."))
        for c in s:
            g = self._g(c)
            self.gs[g].draw(TransformPen(pen, (k, 0, 0, -k, cx, y)))
            cx += self.hmtx[g][0] * k + track
        return pen.getCommands()


F = {k: Font(os.path.join(FONT_DIR, v)) for k, v in FONTS.items()}


def text(font, s, x, y, size, anchor="start", track=0, fill="#000", cls="", extra=""):
    c = f' class="{cls}"' if cls else ""
    return f'<path{c} fill="{fill}" {extra} d="{F[font].d(s, x, y, size, anchor, track)}"/>'


def fit(font, s, max_w, size, track=0):
    w = F[font].width(s, size, track)
    return size if w <= max_w else size * max_w / w


def wrap(font, s, max_w, size):
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if F[font].width(t, size) > max_w and cur:
            lines.append(cur)
            cur = word
        else:
            cur = t
    return lines + ([cur] if cur else [])


# ------------------------------------------------------------------ palette
VOID = "#120d0b"     # otherworld: the dark under the rust
MURK = "#2b2926"     # fog at dusk
FOG = "#d9d5cb"      # fog, lit
ASH = "#8f8a80"      # fog, in shadow
PAPER = "#d6ccb2"    # an old letter
INK = "#231c17"
RUST = "#7a3418"
BLOOD = "#8f1d14"
HERB = "#6f8f4a"     # the one living colour

REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
DEFS = f"""
<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="3" stitchTiles="stitch"/>
<feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .55 0"/><feComposite in2="SourceGraphic" operator="in"/></filter>
<filter id="rough" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".035" numOctaves="3" seed="7" result="n"/>
<feDisplacementMap in="SourceGraphic" in2="n" scale="7"/></filter>
<filter id="bleed" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="1" seed="2" result="n"/>
<feDisplacementMap in="SourceGraphic" in2="n" scale="1.6"/></filter>
<filter id="glow" x="-30%" y="-60%" width="160%" height="220%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<radialGradient id="vig" cx=".5" cy=".45" r=".8"><stop offset=".5" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".7"/></radialGradient>
"""


def svg(w, h, body, style="", defs="", label=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">\n'
            f'<defs>{DEFS}{defs}</defs>\n<style>{style}{REDUCED}</style>\n{body}\n</svg>\n')


def grain(w, h, op=.18):
    return f'<rect width="{w}" height="{h}" fill="#000" filter="url(#grain)" opacity="{op}"/>'


def png_uri(im):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def jpeg_uri(name, w, h, q=82, crop=None):
    """A Blender render from assets/src, sized for the SVG at 1.5x for sharp screens."""
    im = Image.open(os.path.join(SRC, name)).convert("RGB")
    if crop:
        im = im.crop(crop)
    buf = io.BytesIO()
    im.resize((round(w * 1.5), round(h * 1.5)), Image.LANCZOS).save(buf, "JPEG", quality=q, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def fog_tile(w, h, seed, density=.6, scale=1):
    """Seamless-horizontally fog as a soft alpha mask, rendered small and scaled up in the SVG."""
    rnd = random.Random(seed)
    acc = Image.new("F", (w, h), 0)
    total = 0
    for octave, amp in ((6, 1.0), (12, .5), (24, .25)):
        gw, gh = octave, max(2, round(octave * h / w))
        small = Image.new("L", (gw, gh))
        small.putdata([rnd.randrange(256) for _ in range(gw * gh)])
        tiled = Image.new("L", (gw * 3, gh))
        for i in range(3):
            tiled.paste(small, (i * gw, 0))
        big = tiled.resize((w * 3, h), Image.BICUBIC).crop((w, 0, 2 * w, h))
        accd, bd = list(acc.get_flattened_data()), list(big.get_flattened_data())
        acc.putdata([a + b * amp for a, b in zip(accd, bd)])
        total += amp
    vals = [v / total for v in acc.get_flattened_data()]
    # vertical falloff: fog pools low
    alpha = []
    for i, v in enumerate(vals):
        y = i // w
        lift = .35 + .65 * (y / h)
        a = max(0, (v - 128 * (1 - density)) / (255 - 128 * (1 - density))) * 255 * lift
        alpha.append(int(min(255, a)))
    m = Image.new("L", (w, h))
    m.putdata(alpha)
    m = m.filter(ImageFilter.GaussianBlur(2))
    im = Image.new("RGBA", (w, h), (217, 213, 203, 0))
    im.putalpha(m)
    return png_uri(im)


# ------------------------------------------------------------------ CONTENT
NAME = "Ozan Hessick"
TAGLINE = ["DevSecOps engineer in FinTech.", "40M+ views across my socials."]

LETTER = [
    "To whoever finds this,",
    "",
    "I'm Ozan, a DevSecOps engineer in FinTech, somewhere in the United States. "
    "I automate the systems that make a real difference, and I bring a content "
    "creator's instinct to it: 40M+ views across my socials taught me how to make "
    "technical work land with people.",
    "",
    "When I'm not at work, I'm gaming, travelling, reading manga, watching anime, "
    "or at the gym. If you're looking for me, that's where I'll be.",
]
SIGNATURE = "Ozan"

ITEMS = [
    dict(slug="portfolio", name="The Manga Volume", icon="book",
         line="My portfolio, as a 3D manga you can flip through.",
         note="The pages turn by themselves.", tags=["three.js", "WebGL", "Blender"]),
    dict(slug="anidb", name="AniDB", icon="tape",
         line="Find any anime scene from one line of dialogue.",
         note="Something is recorded on it.", tags=["Flask", "React", "Postgres FTS"]),
    dict(slug="flightradar", name="FlightRadar", icon="map",
         line="Full-stack travel booking with JWT auth.",
         note="Routes out of town are marked.", tags=["Flask", "React", "JWT"]),
    dict(slug="k8s", name="K8-Demo", icon="valve",
         line="A web app and MongoDB, wired up on Kubernetes.",
         note="A valve handle. It fits the helm.", tags=["Kubernetes", "MongoDB", "YAML"]),
]



# ------------------------------------------------------------------ header: the fog
def ecg(x, y, w, h):
    """A heart monitor reading Fine, the way the menu screen shows it."""
    mid = y + h * .58
    pts, cx = [], x + 16
    beat = [(0, 0), (14, 0), (20, -6), (26, 0), (34, 0), (38, 8), (44, -h * .42), (50, h * .2), (56, 0), (70, 0), (80, -10), (92, 0), (120, 0)]
    while cx < x + w - 130:
        pts += [(cx + dx, mid + dy) for dx, dy in beat]
        cx += 120
    pts.append((x + w - 16, mid))
    d = "M" + " L".join(f"{px:.0f} {py:.0f}" for px, py in pts)
    length = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#050403" stroke="{ASH}" stroke-opacity=".5" stroke-width="2"/>'
            f'<path d="{d}" fill="none" stroke="{HERB}" stroke-opacity=".22" stroke-width="2"/>'
            f'<path class="pulse" d="{d}" fill="none" stroke="{HERB}" stroke-width="3" stroke-linejoin="round" filter="url(#glow)" '
            f'stroke-dasharray="90 {length:.0f}" style="--len:{length + 90:.0f}"/>'
            + text("serif", "Fine", x + w - 18, y + 38, 34, anchor="end", fill=HERB, extra='filter="url(#glow)"')
            + text("typeb", "Condition", x + 18, y + 30, 17, fill=ASH))


def header():
    W, H = 1200, 520
    fogA = fog_tile(300, 130, 4, density=.75)
    fogB = fog_tile(300, 130, 9, density=.55)
    shade = ('<linearGradient id="shade" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#000" stop-opacity=".42"/>'
             '<stop offset=".6" stop-color="#000" stop-opacity="0"/></linearGradient>')

    def layer(uri, cls, op):
        img = f'<image href="{uri}" width="{W}" height="{H}" preserveAspectRatio="none"/>'
        return f'<g class="{cls}" opacity="{op}">{img}<g transform="translate({W} 0)">{img}</g></g>'

    tsz = fit("serif", NAME, 760, 132, track=1)
    title = f'<g class="emerge">{text("serif", NAME, 64, 236, tsz, track=1, fill="#ece8de")}</g>'
    tag = "".join(text("typeb", s, 68, 294 + i * 34, 24, fill="#ece8de") for i, s in enumerate(TAGLINE))
    body = (f'<image href="{jpeg_uri("header.png", W, H)}" width="{W}" height="{H}"/>'
            + layer(fogB, "driftB", .35)
            + f'<rect width="{W}" height="{H}" fill="url(#shade)"/>'
            + f'<g>{title}<g class="emerge2">{tag}</g></g>'
            + layer(fogA, "driftA", .3)
            + ecg(W - 372, H - 158, 316, 110)
            + f'<rect width="{W}" height="{H}" fill="url(#vig)"/>' + grain(W, H, .14))
    style = """
.driftA{animation:drift 70s linear infinite}.driftB{animation:drift 120s linear infinite reverse}
@keyframes drift{to{transform:translateX(-1200px)}}
.emerge{animation:emerge 4.5s .3s ease-out both}.emerge2{animation:emerge 3s 2.6s ease-out both}
@keyframes emerge{0%{opacity:0;filter:blur(6px)}100%{opacity:1;filter:blur(0)}}
.pulse{animation:trace 2.6s linear infinite}@keyframes trace{from{stroke-dashoffset:0}to{stroke-dashoffset:calc(var(--len) * -1)}}"""
    return svg(W, H, body, style, shade, label="Ozan Hessick: DevSecOps engineer in FinTech, 40M+ views across my socials. Condition: fine. Behind the name, an empty street lost in fog.")


# ------------------------------------------------------------------ section titles
def section(title, note):
    W, H = 1200, 110
    body = (f'<rect width="{W}" height="{H}" fill="{VOID}"/>'
            + text("serif", title, 40, 72, 50, track=.5, fill=FOG)
            + text("typeb", note, W - 40, 70, 20, anchor="end", fill=ASH)
            + f'<path d="M40 92H{W - 40}" stroke="{RUST}" stroke-width="2" filter="url(#rough)"/>' + grain(W, H, .25))
    return svg(W, H, body, label=f"{title}. {note}")


# ------------------------------------------------------------------ the letter (about)
def letter():
    W, H = 1200, 1300
    flat = " ".join(p for p in LETTER if p)
    body = (f'<rect width="{W}" height="{H}" fill="{VOID}"/>'
            f'<g class="settle"><image href="{jpeg_uri("letter.png", W, H)}" width="{W}" height="{H}"/></g>' + grain(W, H, .12))
    return svg(W, H, body, ".settle{animation:settle 2.4s ease-out both}@keyframes settle{0%{opacity:0}100%{opacity:1}}",
               label=f"A letter on a desk, next to its envelope and a rusted key. {flat} Signed, {SIGNATURE}.")


# ------------------------------------------------------------------ item box (projects)
def item(c):
    W, H = 600, 320
    sx, sy, ss = 22, 22, H - 44
    tx = sx + ss + 22
    cw = W - tx - 26
    tsz = fit("serif", c["name"], cw, 40)
    lines = wrap("typeb", c["line"], cw, 20)
    desc = "".join(text("typeb", s, tx, 108 + i * 28, 20, fill=FOG) for i, s in enumerate(lines))
    tag = "  ".join(c["tags"])
    tags = text("typeb", tag, tx, 108 + len(lines) * 28 + 18, fit("typeb", tag, cw, 17), fill=ASH)
    defs = f'<clipPath id="slot"><rect x="{sx}" y="{sy}" width="{ss}" height="{ss}"/></clipPath>'
    body = (f'<rect width="{W}" height="{H}" fill="{VOID}"/>'
            f'<g clip-path="url(#slot)"><image href="{jpeg_uri(f"item-{c["slug"]}.png", ss, ss, crop=(60, 60, 660, 660))}" x="{sx}" y="{sy}" width="{ss}" height="{ss}"/></g>'
            f'<rect x="{sx}" y="{sy}" width="{ss}" height="{ss}" fill="none" stroke="{RUST}" stroke-width="3" filter="url(#rough)"/>'
            + text("serif", c["name"], tx, 64, tsz, fill=FOG)
            + desc + tags
            + text("italic", c["note"], tx, H - 64, fit("italic", c["note"], cw, 22), fill="#a9a398")
            + text("typeb", "Examine", W - 26, H - 28, 20, anchor="end", fill="#b8352a")
            + f'<path d="M{W - 124} {H - 21}H{W - 26}" stroke="#b8352a" stroke-width="2"/>'
            + f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" fill="none" stroke="{RUST}" stroke-opacity=".6" stroke-width="3"/>'
            + grain(W, H, .14))
    return svg(W, H, body, "", defs, label=f'{c["name"]}: {c["line"]} Built with {", ".join(c["tags"])}.')


# ------------------------------------------------------------------ memos (fun facts)
def memos():
    W, H = 1200, 700
    body = f'<image href="{jpeg_uri("memos.png", W, H)}" width="{W}" height="{H}"/>' + grain(W, H, .12)
    return svg(W, H, body, label="Three memos pinned to a wall. Do not open: there is cheese in this box, I'll eat almost anything else, not that. "
               "Two games: Disco Elysium and Pathologic 2, don't ask me to pick one. Left arm: a sleeve of manga panels, inked one page at a time.")


# ------------------------------------------------------------------ footer: the save room
def footer():
    W, H = 1200, 460
    im = Image.open(os.path.join(SRC, "typewriter.png")).convert("RGB")
    iw = round(im.size[0] * H / im.size[1])
    buf = io.BytesIO()
    im.resize((iw * 3 // 2, H * 3 // 2), Image.LANCZOS).save(buf, "JPEG", quality=82, optimize=True, progressive=True)
    uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    defs = (f'<linearGradient id="fadeR" x1="0" y1="0" x2="1" y2="0"><stop offset=".72" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
            f'<mask id="m"><rect width="{iw}" height="{H}" fill="url(#fadeR)"/></mask>')
    photo = (f'<g mask="url(#m)"><image href="{uri}" width="{iw}" height="{H}"/>'
             f'<rect class="flicker" width="{iw}" height="{H}" fill="#000"/></g>')
    tx = iw + 20
    lines = [("Would you like to", FOG, 30, .6, 0), ("save your progress?", FOG, 30, 1.8, 42),
             ("Progress saved.", ASH, 24, 4.0, 118), ("Thanks for reading.", ASH, 24, 5.2, 154)]
    t = ""
    for s_, col, sz, delay, dy in lines:
        tw, n, y = F["typeb"].width(s_, sz), len(s_), 170 + dy
        t += (text("typeb", s_, tx, y, sz, fill=col)
              + f'<rect x="{tx - 2}" y="{y - sz}" width="{tw + 6:.0f}" height="{sz * 1.4:.0f}" fill="{VOID}" '
              f'style="transform-box:fill-box;transform-origin:right;animation:type {n * .06:.2f}s {delay}s steps({n}) both"/>')
    body = (f'<rect width="{W}" height="{H}" fill="{VOID}"/>' + photo + t
            + text("italic", "Ink ribbon x1", tx, 384, 26, fill="#a5502c") + grain(W, H, .16))
    style = """@keyframes type{0%{transform:scaleX(1)}100%{transform:scaleX(0)}}
.flicker{opacity:0;animation:flicker 7s steps(1) infinite}
@keyframes flicker{0%,61%,64%,67%,100%{opacity:0}62%{opacity:.45}65%{opacity:.25}66%{opacity:.6}}"""
    return svg(W, H, body, style, defs, label="A typewriter on a desk in the save room. Would you like to save your progress? Progress saved. Thanks for reading.")


def main():
    os.makedirs(OUT, exist_ok=True)
    files = {
        "header.svg": header(),
        "letter.svg": letter(),
        "sec-items.svg": section("Item box", "4 items"),
        "sec-loadout.svg": section("Loadout", "Equipped"),
        "sec-memos.svg": section("Memos", "Found in the save room"),
        "memos.svg": memos(),
        "footer.svg": footer(),
    }
    for c in ITEMS:
        files[f'item-{c["slug"]}.svg'] = item(c)
    for name, data in files.items():
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
            fh.write(data)
        print(f"{name:22s} {len(data) // 1024:5d} KB")


if __name__ == "__main__":
    main()
