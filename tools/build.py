"""Builds the fog-town / survival-horror SVGs used by the profile README.

    python tools/build.py

Lettering is converted to outlines so the images look the same everywhere
(GitHub serves README images with no web fonts). Faces: Garamond for titles and
the letter, Courier New for anything typewritten. Point FONT_DIR at a folder
holding GARA.TTF, GARAIT.TTF, cour.ttf and courbd.ttf if you are not on Windows.

Edit the text in the CONTENT section, rerun, commit the assets/ folder.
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


def sepia(name, width, dark="#140e0b", mid="#6e4a35", light="#d6ccb2"):
    im = Image.open(os.path.join(SRC, name)).convert("L")
    h = round(im.size[1] * width / im.size[0])
    im = ImageOps.autocontrast(im.resize((width, h), Image.LANCZOS), cutoff=2)
    im = ImageOps.colorize(im, black=dark, mid=mid, white=light).quantize(24)
    return png_uri(im.convert("RGB")), width, h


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

MEMOS = [
    dict(title="Do not open", body=["There is cheese in", "this box. I'll eat", "almost anything", "else. Not that."], tilt=-3),
    dict(title="Two games", body=["Disco Elysium and", "Pathologic 2.", "Don't ask me to", "pick one."], tilt=2, art=True),
    dict(title="Left arm", body=["A sleeve of manga", "panels, inked one", "page at a time."], tilt=-1.5, sleeve=True),
]


# ------------------------------------------------------------------ header: the fog
def lamp(x, base, h, col):
    return (f'<path d="M{x} {base}V{base - h}q0 -14 16 -18h26" fill="none" stroke="{col}" stroke-width="5"/>'
            f'<path d="M{x + 34} {base - h - 22}h20l-4 10h-12z" fill="{col}"/>')


def town(col_far, col_near):
    rnd = random.Random(11)
    far, x = [], -10
    while x < 1220:
        w, h = rnd.randint(50, 130), rnd.randint(70, 190)
        far.append(f'<rect x="{x}" y="{360 - h}" width="{w}" height="{h + 160}"/>')
        if rnd.random() < .5:
            far.append(f'<rect x="{x + w * .3:.0f}" y="{360 - h - 24}" width="6" height="26"/>')
        x += w + rnd.randint(0, 14)
    fence = "".join(f'<path d="M{x} 520V424"/>' for x in range(-6, 1220, 64))
    mesh = "".join(f'<path d="M{x} 430L{x + 60} 520M{x + 60} 430L{x} 520"/>' for x in range(-6, 1220, 30))
    return (f'<g fill="{col_far}" opacity=".55">{"".join(far)}</g>'
            f'{lamp(180, 520, 210, col_near)}{lamp(720, 520, 250, col_near)}'
            f'<g stroke="{col_near}" stroke-width="4">{fence}<path d="M-6 428H1210" stroke-width="5"/></g>'
            f'<g stroke="{col_near}" stroke-width="1.2" opacity=".7">{mesh}</g>')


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
    sky = (f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4a4743"/>'
           f'<stop offset=".6" stop-color="#6e6a63"/><stop offset="1" stop-color="#57534d"/></linearGradient>')

    def layer(uri, cls, op, y=0):
        img = f'<image href="{uri}" width="{W}" height="{H}" preserveAspectRatio="none" y="{y}"/>'
        return f'<g class="{cls}" opacity="{op}">{img}<g transform="translate({W} 0)">{img}</g></g>'

    tsz = fit("serif", NAME, 760, 132, track=1)
    title = (f'<g class="emerge">{text("serif", NAME, 64, 262, tsz, track=1, fill=FOG)}</g>')
    tag = "".join(text("typeb", s, 68, 320 + i * 34, 24, fill="#ece8de") for i, s in enumerate(TAGLINE))
    body = (f'<rect width="{W}" height="{H}" fill="url(#sky)"/>'
            + town("#3a3732", "#25221f")
            + layer(fogB, "driftB", .7)
            + f'<g>{title}<g class="emerge2">{tag}</g></g>'
            + layer(fogA, "driftA", .62)
            + ecg(W - 372, H - 158, 316, 110)
            + f'<rect width="{W}" height="{H}" fill="url(#vig)"/>' + grain(W, H, .22))
    style = """
.driftA{animation:drift 70s linear infinite}.driftB{animation:drift 120s linear infinite reverse}
@keyframes drift{to{transform:translateX(-1200px)}}
.emerge{animation:emerge 4.5s .3s ease-out both}.emerge2{animation:emerge 3s 2.6s ease-out both}
@keyframes emerge{0%{opacity:0;filter:blur(6px)}100%{opacity:1;filter:blur(0)}}
.pulse{animation:trace 2.6s linear infinite}@keyframes trace{from{stroke-dashoffset:0}to{stroke-dashoffset:calc(var(--len) * -1)}}"""
    return svg(W, H, body, style, sky, label="Ozan Hessick: DevSecOps engineer in FinTech, 40M+ views across my socials. Condition: fine.")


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
    W = 1200
    pw, px, py = 860, 170, 40
    size, lead = 25, 36
    lines = []
    for p in LETTER:
        lines += wrap("italic", p, pw - 140, size) if p else [""]
    H = py + 90 + len(lines) * lead + 120
    rnd = random.Random(3)
    paper_pts = [(px, py + 6), (px + pw * .4, py), (px + pw, py + 10), (px + pw - 6, py + H - 110), (px + pw * .6, H - 36), (px + 8, H - 42)]
    paper = " ".join(f"{x:.0f},{y:.0f}" for x, y in paper_pts)
    folds = f'<path d="M{px} {py + (H - 80) / 3:.0f}L{px + pw} {py + (H - 80) / 3 + 6:.0f}M{px} {py + 2 * (H - 80) / 3:.0f}L{px + pw} {py + 2 * (H - 80) / 3 - 4:.0f}" stroke="#a89c80" stroke-width="2" opacity=".6"/>'
    stain = "".join(f'<circle cx="{px + pw - 120 + rnd.uniform(-30, 30):.0f}" cy="{py + 70 + rnd.uniform(-20, 20):.0f}" r="{rnd.uniform(10, 46):.0f}" fill="{RUST}" opacity="{rnd.uniform(.05, .12):.2f}"/>' for _ in range(7))
    body_t = "".join(text("italic", s, px + 70, py + 90 + i * lead, size, fill=INK) for i, s in enumerate(lines) if s)
    sig = text("italic", SIGNATURE, px + pw - 90, py + 90 + len(lines) * lead + 50, 40, anchor="end", fill=INK)
    defs = f'<clipPath id="pc"><polygon points="{paper}"/></clipPath>'
    body = (f'<rect width="{W}" height="{H}" fill="{VOID}"/>'
            f'<g class="settle"><g filter="url(#rough)"><polygon points="{paper}" fill="{PAPER}"/></g>'
            f'<g clip-path="url(#pc)">{stain}{folds}<rect width="{W}" height="{H}" fill="#3a2a1a" filter="url(#grain)" opacity=".35"/></g>'
            f'<g filter="url(#bleed)">{body_t}{sig}</g></g>' + grain(W, H, .2))
    flat = " ".join(p for p in LETTER if p)
    return svg(W, H, body, ".settle{animation:settle 2.4s ease-out both}@keyframes settle{0%{opacity:0;transform:translateY(-10px)}100%{opacity:1}}",
               defs, label=f"A letter. {flat} Signed, {SIGNATURE}.")


# ------------------------------------------------------------------ item box (projects)
def icon(kind, cx, cy):
    s = f'fill="none" stroke="{FOG}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"'
    if kind == "book":
        return (f'<g {s}><path d="M{cx - 60} {cy - 44}q30 -12 58 4v92q-28 -16 -58 -4z"/><path d="M{cx + 60} {cy - 44}q-30 -12 -58 4v92q28 -16 58 -4z"/>'
                + "".join(f'<path d="M{cx - 50} {cy - 26 + k * 16}q20 -7 40 2M{cx + 10} {cy - 24 + k * 16}q20 -9 40 -2" stroke-width="1.6" opacity=".6"/>' for k in range(5))
                + f'</g><path class="page" d="M{cx - 2} {cy - 40}q26 -14 54 -6v90q-28 -8 -54 6z" fill="{VOID}" stroke="{FOG}" stroke-width="2.2"/>')
    if kind == "tape":
        return (f'<g {s}><rect x="{cx - 66}" y="{cy - 40}" width="132" height="84" rx="6"/><rect x="{cx - 44}" y="{cy - 22}" width="88" height="34" rx="4"/>'
                f'<path d="M{cx - 40} {cy + 44}l10 -18h60l10 18"/></g>'
                f'<g class="reel"><circle cx="{cx - 24}" cy="{cy - 5}" r="11" fill="none" stroke="{FOG}" stroke-width="3" stroke-dasharray="6 4"/></g>'
                f'<g class="reel"><circle cx="{cx + 24}" cy="{cy - 5}" r="11" fill="none" stroke="{FOG}" stroke-width="3" stroke-dasharray="6 4"/></g>')
    if kind == "map":
        route = f'M{cx - 50} {cy + 30}C{cx - 30} {cy - 10} {cx - 10} {cy + 26} {cx + 8} {cy - 6}S{cx + 40} {cy - 30} {cx + 52} {cy - 28}'
        return (f'<g {s}><path d="M{cx - 70} {cy - 40}l46 -10 46 10 46 -10v84l-46 10 -46 -10 -46 10z"/>'
                f'<path d="M{cx - 24} {cy - 50}v84M{cx + 22} {cy - 40}v84" stroke-width="1.6" opacity=".6"/></g>'
                f'<path class="route" d="{route}" fill="none" stroke="{BLOOD}" stroke-width="3.5" stroke-dasharray="7 6"/>'
                f'<path d="M{cx + 46} {cy - 36}l12 12M{cx + 58} {cy - 36}l-12 12" stroke="{BLOOD}" stroke-width="4"/>')
    if kind == "valve":
        spokes = "".join(f'<path d="M{cx} {cy}L{cx + math.cos(a) * 44:.1f} {cy + math.sin(a) * 44:.1f}"/>' for a in [i * math.tau / 7 - math.pi / 2 for i in range(7)])
        knobs = "".join(f'<circle cx="{cx + math.cos(a) * 52:.1f}" cy="{cy + math.sin(a) * 52:.1f}" r="5" fill="{FOG}" stroke="none"/>' for a in [i * math.tau / 7 - math.pi / 2 for i in range(7)])
        return f'<g class="turn" style="transform-origin:{cx}px {cy}px"><g {s}><circle cx="{cx}" cy="{cy}" r="44"/><circle cx="{cx}" cy="{cy}" r="10"/>{spokes}</g>{knobs}</g>'
    return ""


def item(c):
    W, H = 600, 300
    sx, sy, ss = 24, 24, 180
    tsz = fit("serif", c["name"], W - 250, 42)
    tags = text("typeb", "  ".join(c["tags"]), 230, 216, fit("typeb", "  ".join(c["tags"]), W - 260, 20), fill=ASH)
    lines = wrap("typeb", c["line"], W - 260, 22)
    desc = "".join(text("typeb", s, 230, 122 + i * 30, 22, fill=FOG) for i, s in enumerate(lines))
    body = (f'<rect width="{W}" height="{H}" fill="{VOID}"/>'
            f'<rect x="{sx}" y="{sy}" width="{ss}" height="{ss}" fill="#1c1512" stroke="{RUST}" stroke-width="3" filter="url(#rough)"/>'
            f'<rect x="{sx + 8}" y="{sy + 8}" width="{ss - 16}" height="{ss - 16}" fill="none" stroke="{ASH}" stroke-opacity=".35" stroke-width="1.5"/>'
            + icon(c["icon"], sx + ss / 2, sy + ss / 2)
            + text("serif", c["name"], 230, 74, tsz, fill=FOG)
            + desc + tags
            + text("italic", c["note"], sx, H - 38, 26, fill="#a9a398")
            + text("typeb", "Examine", W - 28, H - 40, 22, anchor="end", fill="#b8352a")
            + f'<path d="M{W - 136} {H - 32}H{W - 28}" stroke="#b8352a" stroke-width="2"/>'
            + f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" fill="none" stroke="{RUST}" stroke-opacity=".6" stroke-width="3"/>'
            + grain(W, H, .22))
    style = """.page{transform-box:fill-box;transform-origin:left;animation:page 5s ease-in-out infinite}
@keyframes page{0%,55%{transform:scaleX(1)}75%,100%{transform:scaleX(-1)}}
.reel{transform-box:fill-box;transform-origin:center;animation:spin 3s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}
.route{animation:route 6s linear infinite}@keyframes route{to{stroke-dashoffset:-130}}
.turn{animation:turn 9s ease-in-out infinite}@keyframes turn{50%{transform:rotate(100deg)}}"""
    return svg(W, H, body, style, label=f'{c["name"]}: {c["line"]} Built with {", ".join(c["tags"])}.')


# ------------------------------------------------------------------ memos (fun facts)
def memos():
    W, H = 1200, 460
    mw, mh, gap = 360, 390, 30
    out = []
    for i, m in enumerate(MEMOS):
        x, y = 30 + i * (mw + gap), 36
        cx, cy = x + mw / 2, y + mh / 2
        art = ""
        if m.get("art"):
            for j, (img, ox) in enumerate((("disco-elysium.png", 30), ("pathologic-2.png", 186))):
                uri, iw, ih = sepia(img, 300)
                art += (f'<clipPath id="g{j}"><rect x="{x + ox}" y="{y + 70}" width="144" height="120"/></clipPath>'
                        f'<image href="{uri}" x="{x + ox}" y="{y + 70}" width="144" height="120" preserveAspectRatio="xMidYMid slice" clip-path="url(#g{j})"/>'
                        f'<rect x="{x + ox}" y="{y + 70}" width="144" height="120" fill="none" stroke="{INK}" stroke-width="2"/>')
        elif m.get("sleeve"):
            rnd = random.Random(5)
            cells = []
            for r in range(3):
                xx = x + 30
                while xx < x + mw - 40:
                    w = rnd.choice([60, 80, 100])
                    w = min(w, x + mw - 30 - xx)
                    fillop = rnd.choice([0, 0, .15, .5])
                    cells.append(f'<rect class="ink" style="animation-delay:{len(cells) * .25:.2f}s" x="{xx}" y="{y + 70 + r * 42}" width="{w - 6}" height="36" fill="{INK}" fill-opacity="{fillop}" stroke="{INK}" stroke-width="2"/>')
                    xx += w
            art = "".join(cells)
        else:
            art = (f'<g stroke="{INK}" stroke-width="2.5" fill="none" stroke-linejoin="round"><path d="M{cx - 80} {y + 110}l80 -30 80 30v70l-80 30 -80 -30z"/>'
                   f'<path d="M{cx - 80} {y + 110}l80 30 80 -30M{cx} {y + 140}v70"/></g>'
                   f'<g class="stamp"><rect x="{cx - 92}" y="{y + 132}" width="184" height="44" fill="none" stroke="{BLOOD}" stroke-width="4" transform="rotate(-9 {cx} {y + 154})"/>'
                   + text("serif", "Quarantined", cx, y + 166, 32, anchor="middle", fill=BLOOD, extra=f'transform="rotate(-9 {cx} {y + 154})"') + "</g>")
        lines = "".join(text("type", s, x + 30, y + 256 + k * 28, 20, fill=INK) for k, s in enumerate(m["body"]))
        out.append(f'<g transform="rotate({m["tilt"]} {cx} {cy})">'
                   f'<g filter="url(#rough)"><rect x="{x}" y="{y}" width="{mw}" height="{mh}" fill="{PAPER}"/></g>'
                   + text("serif", m["title"], x + 30, y + 50, 32, fill=INK) + art + f'<g filter="url(#bleed)">{lines}</g>'
                   + f'<circle cx="{cx}" cy="{y + 12}" r="7" fill="{RUST}"/></g>')
    body = f'<rect width="{W}" height="{H}" fill="{VOID}"/>' + "".join(out) + grain(W, H, .22)
    style = """.stamp{animation:stamp 4s steps(1) infinite}@keyframes stamp{0%{opacity:.95}50%{opacity:.6}}
.ink{animation:ink 9s ease-in-out infinite}@keyframes ink{0%,3%{opacity:0}8%,100%{opacity:1}}"""
    return svg(W, H, body, style, label="Memos. I can't stand cheese but will eat almost anything else. My favourite games are Disco Elysium and Pathologic 2. I have a sleeve tattoo of manga panels.")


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
