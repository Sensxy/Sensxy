"""Builds the manga-style SVGs used by the profile README.

    python tools/build.py

All lettering is converted to outlines so the images look the same on every
machine (GitHub serves README images with no web fonts). Fonts used, all SIL OFL:
Anton (titles), Comic Relief Bold (lettering), Noto Sans CJK JP Black (SFX).
Panel art comes from the portfolio repo (assets/art/manga/*.png).

Change the text in the CONTENT section, rerun, commit the assets/ folder.
"""
import base64, io, math, os, random, sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets")
ART = os.environ.get("PORTFOLIO_ART", os.path.join(HERE, "..", "..", "portfolio", "assets", "art", "manga"))
FONTS = {
    "anton": ("/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf", None),
    "comic": ("/usr/share/fonts/truetype/google-fonts/ofl/comicrelief/ComicRelief-Bold.ttf", None),
    "cjk": ("/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc", 0),
}


# ------------------------------------------------------------------ lettering
class Font:
    def __init__(self, path, idx=None):
        self.f = TTFont(path, fontNumber=idx) if idx is not None else TTFont(path)
        self.gs = self.f.getGlyphSet()
        self.cmap = self.f.getBestCmap()
        self.upm = self.f["head"].unitsPerEm
        self.hmtx = self.f["hmtx"]

    def _g(self, ch):
        return self.cmap.get(ord(ch)) or self.cmap.get(ord("?"))

    def width(self, text, size, track=0):
        s = size / self.upm
        return sum(self.hmtx[self._g(c)][0] * s + track for c in text) - (track if text else 0)

    def d(self, text, x, y, size, anchor="start", track=0):
        """SVG path data for text whose baseline starts at (x, y)."""
        s = size / self.upm
        w = self.width(text, size, track)
        cx = x - w * {"start": 0, "middle": 0.5, "end": 1}[anchor]
        pen = SVGPathPen(self.gs, ntos=lambda v: ('%.1f' % v).rstrip('0').rstrip('.'))
        for c in text:
            g = self._g(c)
            self.gs[g].draw(TransformPen(pen, (s, 0, 0, -s, cx, y)))
            cx += self.hmtx[g][0] * s + track
        return pen.getCommands()

    def cap(self, size):
        bp = BoundsPen(self.gs)
        self.gs[self._g("H")].draw(bp)
        return bp.bounds[3] * size / self.upm


F = {k: Font(*v) for k, v in FONTS.items()}


def text(font, s, x, y, size, anchor="start", track=0, cls="", fill="#000", extra=""):
    c = f' class="{cls}"' if cls else ""
    return f'<path{c} fill="{fill}" {extra} d="{F[font].d(s, x, y, size, anchor, track)}"/>'


def fit(font, s, max_w, size, track=0):
    """Largest size <= size that keeps s within max_w."""
    w = F[font].width(s, size, track)
    return size if w <= max_w else size * max_w / w


# ------------------------------------------------------------------ shared bits
REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"

TONES = """
<pattern id="tone" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
  <circle cx="4" cy="4" r="1.7" fill="#000"/></pattern>
<pattern id="toneL" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
  <circle cx="3.5" cy="3.5" r="1.05" fill="#000"/></pattern>
<pattern id="toneH" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
  <circle cx="4.5" cy="4.5" r="3.1" fill="#000"/></pattern>
"""


def svg(w, h, body, style="", defs="", label=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{label}">\n<defs>{TONES}{defs}</defs>\n'
            f'<style>{style}{REDUCED}</style>\n{body}\n</svg>\n')


def speed_lines(cx, cy, n, r_in, r_out, seed, groups=3, width=(1.5, 7)):
    """Radial wedges converging on (cx, cy), split into groups for flicker."""
    rnd = random.Random(seed)
    out = [[] for _ in range(groups)]
    for i in range(n):
        a = (i + rnd.random() * 0.8) / n * math.tau
        w = rnd.uniform(*width) / 2
        r0 = r_in * rnd.uniform(0.85, 1.35)
        perp = (-math.sin(a), math.cos(a))
        tip = (cx + math.cos(a) * r0, cy + math.sin(a) * r0)
        far = (cx + math.cos(a) * r_out, cy + math.sin(a) * r_out)
        p1 = (far[0] + perp[0] * w, far[1] + perp[1] * w)
        p2 = (far[0] - perp[0] * w, far[1] - perp[1] * w)
        out[i % groups].append(f"M{tip[0]:.1f} {tip[1]:.1f}L{p1[0]:.1f} {p1[1]:.1f}L{p2[0]:.1f} {p2[1]:.1f}Z")
    return ["".join(g) for g in out]


def burst(cx, cy, r_out, r_in, spikes, seed):
    rnd = random.Random(seed)
    pts = []
    for i in range(spikes * 2):
        a = i / (spikes * 2) * math.tau - math.pi / 2
        r = (r_out if i % 2 == 0 else r_in) * rnd.uniform(0.9, 1.08)
        pts.append(f"{cx + math.cos(a) * r * 1.18:.1f},{cy + math.sin(a) * r:.1f}")
    return " ".join(pts)


def embed(name, width, crop=None):
    path = os.path.join(ART, name)
    im = Image.open(path).convert("L")
    if crop:
        W, H = im.size
        im = im.crop((int(crop[0] * W), int(crop[1] * H), int(crop[2] * W), int(crop[3] * H)))
    h = round(im.size[1] * width / im.size[0])
    im = im.resize((width, h), Image.LANCZOS).quantize(16).convert("L")
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), width, h


# ------------------------------------------------------------------ CONTENT
NAME = ("OZAN", "HESSICK")
ROLE = "DEVSECOPS ENGINEER  •  FINTECH  •  CONTENT CREATOR"
HELLO = ("HI THERE! I AUTOMATE", "THINGS THAT MATTER.")
VIEWS = ("40M+", "VIEWS")

CHAPTERS = [
    dict(slug="portfolio", no="01", title="THE MANGA VOLUME", art="dashboard.png",
         line="My portfolio is a 3D manga you can flip through.", tags=["THREE.JS", "WEBGL", "BLENDER"]),
    dict(slug="anidb", no="02", title="ANIDB", art="anidb.png",
         line="Find any anime scene from one line of dialogue.", tags=["FLASK", "REACT", "POSTGRES FTS"]),
    dict(slug="flightradar", no="03", title="FLIGHTRADAR", art=None,
         line="Full-stack travel booking with JWT auth.", tags=["FLASK", "REACT", "JWT"]),
    dict(slug="k8s", no="04", title="K8-DEMO", art="vault.png",
         line="A web app + MongoDB, wired up on Kubernetes.", tags=["KUBERNETES", "MONGODB", "YAML"]),
]


# ------------------------------------------------------------------ header
def header():
    W, H = 1200, 470
    fx, fy = 935, 300
    sl = speed_lines(fx, fy, 170, 175, 900, seed=7)
    title_sz = 136
    capH = F["anton"].cap(title_sz)
    y1 = 106 + capH
    y2 = y1 + capH + 18
    title = "".join(
        f'<g class="t{i}">'
        f'{text("anton", s, 52 + 7, y + 7, title_sz, track=4)}'
        f'{text("anton", s, 52, y, title_sz, track=4, fill="#fff", extra=chr(32) + "stroke=\"#000\" stroke-width=\"5\" paint-order=\"stroke\" stroke-linejoin=\"round\"")}'
        f'</g>'
        for i, (s, y) in enumerate(zip(NAME, (y1, y2))))
    role_sz = fit("comic", ROLE, 585, 25)
    bubble_cx, bubble_cy = 905, 92
    sfx = "".join(
        f'<g class="g{i}">{text("cjk", "ゴ", 1132, 212 + i * 86, 78, anchor="middle", fill="#fff", extra="stroke=\"#000\" stroke-width=\"9\" paint-order=\"stroke\" stroke-linejoin=\"round\"")}</g>'
        for i in range(3))
    body = f"""
<rect width="{W}" height="{H}" fill="#fff"/>
<clipPath id="in"><rect x="10" y="10" width="{W - 20}" height="{H - 20}"/></clipPath>
<mask id="fade"><linearGradient id="fg" x1="0" y1="1" x2="0.55" y2="0"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>
  <rect width="{W}" height="{H}" fill="url(#fg)"/></mask>
<g clip-path="url(#in)">
  <rect width="{W}" height="{H}" fill="url(#toneH)" mask="url(#fade)" opacity=".9"/>
  <rect x="560" width="{W}" height="{H}" fill="url(#toneL)" opacity=".55"/>
  <path class="s0" d="{sl[0]}"/><path class="s1" d="{sl[1]}"/><path class="s2" d="{sl[2]}"/>
  <ellipse cx="{fx}" cy="{fy}" rx="215" ry="175" fill="#fff" opacity=".0"/>
</g>
<g class="vol">
  <rect x="52" y="42" width="138" height="44" fill="#000"/>
  {text("anton", "VOL. 01", 121, 76, 30, anchor="middle", track=2, fill="#fff")}
  {text("comic", "SENSXY COMICS", 204, 72, 19, track=1.5)}
</g>
{title}
<g class="role">
  <path d="M40 {H - 82} L{690} {H - 82} L{668} {H - 34} L40 {H - 34}Z" fill="#000"/>
  {text("comic", ROLE, 58, H - 49, role_sz, track=0.5, fill="#fff")}
</g>
<g class="burst">
  <polygon points="{burst(fx, fy, 128, 96, 16, 3)}" fill="#000" transform="translate(9 9)"/>
  <polygon points="{burst(fx, fy, 128, 96, 16, 3)}" fill="#fff" stroke="#000" stroke-width="6" stroke-linejoin="round"/>
  {text("anton", VIEWS[0], fx, fy + 22, 96, anchor="middle", track=2)}
  {text("comic", VIEWS[1], fx, fy + 62, 30, anchor="middle", track=6)}
</g>
<g class="bubble">
  <path d="M{bubble_cx - 120} {bubble_cy + 40} L{bubble_cx - 190} {bubble_cy + 92} L{bubble_cx - 72} {bubble_cy + 50}Z" fill="#fff" stroke="#000" stroke-width="5" stroke-linejoin="round"/>
  <ellipse cx="{bubble_cx}" cy="{bubble_cy}" rx="178" ry="62" fill="#fff" stroke="#000" stroke-width="5"/>
  <path d="M{bubble_cx - 117} {bubble_cy + 37} L{bubble_cx - 74} {bubble_cy + 47}" stroke="#fff" stroke-width="8"/>
  {text("comic", HELLO[0], bubble_cx, bubble_cy - 6, 24, anchor="middle")}
  {text("comic", HELLO[1], bubble_cx, bubble_cy + 26, 24, anchor="middle")}
</g>
{sfx}
<rect x="5" y="5" width="{W - 10}" height="{H - 10}" fill="none" stroke="#000" stroke-width="10"/>
"""
    style = """
.s0,.s1,.s2{fill:#000}
.s0{animation:fl 1.2s steps(1) infinite}.s1{animation:fl 1.2s steps(1) -.4s infinite}.s2{animation:fl 1.2s steps(1) -.8s infinite}
@keyframes fl{0%{opacity:1}33%{opacity:.25}66%{opacity:.7}}
.t0,.t1{animation:slam .7s cubic-bezier(.2,1.6,.4,1) both}.t1{animation-delay:.15s}
@keyframes slam{0%{transform:translateX(-70px);opacity:0}100%{transform:none;opacity:1}}
.role{animation:slam .7s .35s cubic-bezier(.2,1.4,.4,1) both}
.burst{transform-box:fill-box;transform-origin:center;animation:pop .6s .5s cubic-bezier(.2,1.8,.4,1) both,beat 2.4s 1.2s ease-in-out infinite}
@keyframes pop{0%{transform:scale(0) rotate(-25deg)}100%{transform:none}}
@keyframes beat{0%,100%{transform:none}50%{transform:scale(1.05) rotate(-2deg)}}
.bubble{transform-box:fill-box;transform-origin:20% 100%;animation:pop .5s .9s cubic-bezier(.2,1.8,.4,1) both}
.g0,.g1,.g2{animation:shake .5s steps(2) infinite}.g1{animation-delay:-.17s}.g2{animation-delay:-.33s}
@keyframes shake{0%{transform:translate(0,0)}50%{transform:translate(3px,-2px)}100%{transform:translate(-2px,2px)}}
"""
    return svg(W, H, body, style, label="Ozan Hessick, DevSecOps engineer in FinTech and content creator with over 40 million views")


# ------------------------------------------------------------------ section titles
def section(no, title, sfx=""):
    W, H = 1200, 96
    body = f"""
<rect width="{W}" height="{H}" fill="none"/>
<path d="M6 14 L{W - 20} 14 L{W - 6} 48 L{W - 20} 82 L6 82Z" fill="#000" stroke="#fff" stroke-width="10" stroke-linejoin="round" paint-order="stroke"/>
<path d="M6 14 L210 14 L190 82 L6 82Z" fill="#fff" stroke="#000" stroke-width="6" stroke-linejoin="round"/>
<g class="no">{text("anton", "CH. " + no, 100, 68, 44, anchor="middle", track=2)}</g>
<g class="ti">{text("anton", title, 232, 66, 42, track=3, fill="#fff")}</g>
<rect x="{W - 300}" y="14" width="270" height="68" fill="url(#toneL)" opacity="0"/>
{f'<g class="sfx">{text("cjk", sfx, W - 60, 64, 34, anchor="end", fill="#fff", track=2)}</g>' if sfx else ""}
"""
    style = """.ti{animation:in .6s cubic-bezier(.2,1.4,.4,1) both}@keyframes in{0%{transform:translateX(-40px);opacity:0}}
.sfx{animation:bl 1.6s steps(1) infinite}@keyframes bl{50%{opacity:.35}}"""
    return svg(W, H, body, style, label=f"Chapter {no}: {title.title()}")


# ------------------------------------------------------------------ chapter cards
def plane_art(x, y, w, h):
    """Vector panel for FlightRadar: a jet punching through speed lines."""
    cx, cy = x + w * 0.62, y + h * 0.48
    rnd = random.Random(11)
    lines = []
    for i in range(46):
        yy = y + rnd.uniform(0, h)
        ln = rnd.uniform(w * 0.25, w * 0.7)
        xx = rnd.uniform(x - 40, x + w * 0.35)
        th = rnd.uniform(1, 4.5)
        lines.append(f'<rect x="{xx:.0f}" y="{yy:.0f}" width="{ln:.0f}" height="{th:.1f}" />')
    s = 1.35
    jet = (f'<g transform="translate({cx} {cy}) rotate(-12) scale({s})">'
           '<path d="M-150 0 C-150 -14 -120 -20 -60 -20 L95 -18 C130 -16 150 -6 158 0 C150 6 130 16 95 18 L-60 20 C-120 20 -150 14 -150 0Z" fill="#fff" stroke="#000" stroke-width="5"/>'
           '<path d="M-10 -18 L-70 -100 L-40 -100 L45 -18Z M-10 18 L-70 100 L-40 100 L45 18Z" fill="#fff" stroke="#000" stroke-width="5" stroke-linejoin="round"/>'
           '<path d="M-130 -16 L-160 -62 L-140 -62 L-100 -18Z" fill="#000"/>'
           '<path d="M-36 -36 L-58 -70 L-48 -70 L-20 -36Z" fill="url(#tone)"/>'
           + "".join(f'<circle cx="{-90 + k * 22}" cy="-6" r="4.5" fill="#000"/>' for k in range(9)) +
           '<path d="M118 -10 C132 -8 142 -4 146 0 L118 0Z" fill="#000"/>'
           '<path d="M-150 0 L95 4" stroke="#000" stroke-width="2" opacity=".5"/></g>')
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#toneL)"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{h * 0.62}" fill="#fff"/>'
            f'<g class="wind" fill="#000">{"".join(lines)}</g><g class="jet">{jet}</g>')


def chapter(c):
    W, H = 600, 412
    ax, ay, aw, ah = 14, 14, W - 28, 238
    if c["art"]:
        uri, iw, ih = embed(c["art"], 760)
        scale = max(aw / iw, ah / ih)
        dw, dh = iw * scale, ih * scale
        art = (f'<g class="kb"><image href="{uri}" x="{ax + (aw - dw) / 2:.1f}" y="{ay + (ah - dh) / 2:.1f}" '
               f'width="{dw:.1f}" height="{dh:.1f}" preserveAspectRatio="none"/></g>')
    else:
        art = plane_art(ax, ay, aw, ah)
    tsz = fit("anton", c["title"], W - 60, 46, track=2)
    tags, tx = [], 30
    for t in c["tags"]:
        tw = F["comic"].width(t, 15, 1) + 22
        tags.append(f'<rect x="{tx}" y="{H - 48}" width="{tw:.0f}" height="28" fill="#fff" stroke="#000" stroke-width="3"/>'
                    + text("comic", t, tx + 11, H - 28, 15, track=1))
        tx += tw + 10
    body = f"""
<rect width="{W}" height="{H}" fill="#fff"/>
<clipPath id="art"><rect x="{ax}" y="{ay}" width="{aw}" height="{ah}"/></clipPath>
<g clip-path="url(#art)">{art}</g>
<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" fill="none" stroke="#000" stroke-width="5"/>
<path d="M{ax} {ay} L{ax + 118} {ay} L{ax + 104} {ay + 46} L{ax} {ay + 46}Z" fill="#000"/>
{text("anton", "CH. " + c["no"], ax + 54, ay + 36, 28, anchor="middle", track=2, fill="#fff")}
{text("anton", c["title"], 30, ay + ah + 58, tsz, track=2)}
{text("comic", c["line"], 30, ay + ah + 88, fit("comic", c["line"], W - 60, 19))}
{"".join(tags)}
<g class="read">{text("anton", "READ  ▶", W - 30, H - 26, 26, anchor="end", track=2)}</g>
<rect x="4" y="4" width="{W - 8}" height="{H - 8}" fill="none" stroke="#000" stroke-width="8"/>
"""
    style = """.kb{transform-box:fill-box;transform-origin:center;animation:kb 14s ease-in-out infinite alternate}
@keyframes kb{0%{transform:scale(1)}100%{transform:scale(1.08) translate(-1.5%,1%)}}
.read{animation:nudge 1.4s ease-in-out infinite}@keyframes nudge{50%{transform:translateX(6px)}}
.wind{animation:wind .35s steps(2) infinite}@keyframes wind{50%{transform:translateX(-18px)}}
.jet{animation:jet 2.2s ease-in-out infinite}@keyframes jet{50%{transform:translate(4px,-6px)}}"""
    return svg(W, H, body, style, label=f'Chapter {c["no"]}: {c["title"].title()}. {c["line"]}')


# ------------------------------------------------------------------ fun facts strip
def facts():
    W, H = 1200, 400
    g = 12  # gutter
    # three slanted panels
    P = [
        [(10, 10), (410, 10), (370, H - 10), (10, H - 10)],
        [(410 + g, 10), (800, 10), (830, H - 10), (370 + g, H - 10)],
        [(800 + g, 10), (W - 10, 10), (W - 10, H - 10), (830 + g, H - 10)],
    ]
    poly = lambda p: " ".join(f"{x},{y}" for x, y in p)
    clips = "".join(f'<clipPath id="p{i}"><polygon points="{poly(p)}"/></clipPath>' for i, p in enumerate(P))

    # panel 1: cheese, crossed out
    T, P1, P2, P2b, Tb = (95, 268), (285, 190), (345, 218), (345, 306), (95, 332)
    pts = lambda *q: " ".join(f"{x},{y}" for x, y in q)
    holes = "".join(f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{r * .75}" fill="#000"/>' for x, y, r in
                    [(165, 284, 12), (238, 290, 16), (305, 262, 10), (205, 314, 8), (312, 294, 9), (130, 306, 6)])
    sl1 = speed_lines(205, 262, 90, 150, 500, seed=21)
    p1 = f"""
<g clip-path="url(#p0)"><rect width="{W}" height="{H}" fill="#fff"/>
  <path d="{sl1[0]}{sl1[1]}{sl1[2]}" fill="#000" opacity=".9"/>
  <circle cx="210" cy="262" r="128" fill="#fff"/>
  <g class="cheese"><polygon points="{pts(T, P2, P2b, Tb)}" fill="#fff" stroke="#000" stroke-width="6" stroke-linejoin="round"/>
  <polygon points="{pts(T, P1, P2)}" fill="url(#toneL)" stroke="#000" stroke-width="6" stroke-linejoin="round"/>{holes}</g>
  <g class="nope"><circle cx="210" cy="262" r="118" fill="none" stroke="#000" stroke-width="22"/>
  <path d="M127 179 L293 345" stroke="#000" stroke-width="22"/></g>
  <g class="bleh">{text("comic", "BLEH!", 322, 156, 46, anchor="middle", fill="#fff", extra='stroke="#000" stroke-width="10" paint-order="stroke" stroke-linejoin="round"')}</g>
</g>
<g><rect x="22" y="22" width="250" height="78" fill="#fff" stroke="#000" stroke-width="4"/>
{text("comic", "I HATE CHEESE.", 36, 54, 24)}{text("comic", "(will eat almost anything else)", 36, 84, 15)}</g>"""

    # panel 2: favourite games as two cartridges
    def cart(x, y, t1, t2, cls):
        return (f'<g class="{cls}"><rect x="{x + 8}" y="{y + 8}" width="160" height="200" fill="#000"/>'
                f'<rect x="{x}" y="{y}" width="160" height="200" fill="#fff" stroke="#000" stroke-width="5"/>'
                f'<rect x="{x + 16}" y="{y + 16}" width="128" height="110" fill="url(#tone)" stroke="#000" stroke-width="3"/>'
                f'<rect x="{x + 40}" y="{y + 186}" width="80" height="14" fill="#000"/>'
                + text("anton", t1, x + 80, y + 154, fit("anton", t1, 140, 26), anchor="middle", track=1)
                + text("anton", t2, x + 80, y + 178, fit("anton", t2, 140, 20), anchor="middle", track=1) + "</g>")
    p2 = f"""
<g clip-path="url(#p1)"><rect width="{W}" height="{H}" fill="url(#toneL)"/>
  <circle cx="605" cy="250" r="190" fill="#fff"/>
  {cart(440, 140, "DISCO", "ELYSIUM", "c0")}{cart(620, 128, "PATHOLOGIC", "2", "c1")}
  <g class="vs">{text("anton", "VS", 610, 260, 44, anchor="middle", fill="#fff", extra='stroke="#000" stroke-width="8" paint-order="stroke"')}</g>
</g>
<g><rect x="440" y="22" width="300" height="78" fill="#fff" stroke="#000" stroke-width="4"/>
{text("comic", "FAVORITE GAMES:", 456, 54, 24)}{text("comic", "can't pick one. won't pick one.", 456, 84, 15)}</g>"""

    # panel 3: forearm with a sleeve of tiny manga panels
    arm = "M884 400 C 930 290 1000 180 1062 104 L1176 104 C 1150 200 1122 300 1104 400Z"
    fist = ('<rect x="1052" y="20" width="132" height="90" rx="26" fill="#fff" stroke="#000" stroke-width="7"/>'
            + "".join(f'<path d="M{1084 + k * 30} 24 L{1084 + k * 30} 52" stroke="#000" stroke-width="5" stroke-linecap="round"/>' for k in range(3))
            + '<path d="M1060 66 C1090 58 1120 62 1146 72" fill="none" stroke="#000" stroke-width="5" stroke-linecap="round"/>')
    cells, rnd = [], random.Random(5)
    for r in range(7):
        for k in range(6):
            x0, y0 = 860 + k * 58 + rnd.uniform(-6, 6), 100 + r * 52 + rnd.uniform(-6, 6)
            fill = rnd.choice(["#fff", "url(#tone)", "url(#toneL)", "#000", "url(#toneH)"])
            cells.append(f'<rect class="cell" style="animation-delay:{(r * 6 + k) * 0.06:.2f}s" x="{x0:.0f}" y="{y0:.0f}" width="50" height="44" fill="{fill}" stroke="#000" stroke-width="3"/>')
    p3 = f"""
<g clip-path="url(#p2)"><rect width="{W}" height="{H}" fill="#fff"/>
  <path d="{speed_lines(1040, 230, 80, 120, 500, seed=33)[0]}" fill="#000" opacity=".35"/>
  <clipPath id="armc"><path d="{arm}"/></clipPath>
  <path d="{arm}" fill="#fff" stroke="#000" stroke-width="6" transform="translate(8 8)" opacity=".0"/>
  <g clip-path="url(#armc)"><rect x="860" y="40" width="360" height="380" fill="#fff"/>{"".join(cells)}</g>
  <path d="{arm}" fill="none" stroke="#000" stroke-width="7" stroke-linejoin="round"/>
  <g class="flex">{fist}</g>
</g>
<g><rect x="828" y="22" width="212" height="74" fill="#fff" stroke="#000" stroke-width="4"/>
{text("comic", "MY TATTOO SLEEVE", 840, 52, fit("comic", "MY TATTOO SLEEVE", 190, 22))}{text("comic", "is literally manga panels.", 840, 80, 14)}</g>"""

    gutters = "".join(f'<polygon points="{poly(p)}" fill="none" stroke="#000" stroke-width="7" stroke-linejoin="round"/>' for p in P)
    body = f'<rect width="{W}" height="{H}" fill="#fff"/>{clips}{p1}{p2}{p3}{gutters}'
    style = """
.bleh{transform-box:fill-box;transform-origin:center;animation:shake .4s steps(2) infinite}
@keyframes shake{0%{transform:rotate(-4deg)}50%{transform:rotate(4deg) translate(2px,-2px)}}
.nope{animation:nope 3s ease-in-out infinite}@keyframes nope{0%,8%{opacity:0;transform:scale(1.4)}14%,100%{opacity:1;transform:none}}
.nope{transform-box:fill-box;transform-origin:center}
.c0,.c1{animation:bob 2.6s ease-in-out infinite}.c1{animation-delay:-1.3s}@keyframes bob{50%{transform:translateY(-8px)}}
.vs{transform-box:fill-box;transform-origin:center;animation:vs 1.3s ease-in-out infinite}@keyframes vs{50%{transform:scale(1.15)}}
.flex{animation:flex 1.6s ease-in-out infinite}@keyframes flex{50%{transform:translateY(-5px)}}
.cell{animation:ink 5s ease-in-out infinite}@keyframes ink{0%,4%{opacity:0}10%,100%{opacity:1}}
"""
    return svg(W, H, body, style, label="Fun facts: I hate cheese; my favorite games are Disco Elysium and Pathologic 2; I have a tattoo sleeve of manga panels")


# ------------------------------------------------------------------ footer
def footer():
    W, H = 1200, 150
    arrow = "M680 42 L1100 42 L1100 22 L1166 75 L1100 128 L1100 108 L680 108 L705 75Z"
    body = f"""
<rect x="5" y="5" width="{W - 10}" height="{H - 10}" fill="#fff" stroke="#000" stroke-width="8"/>
<g class="arr"><path d="{arrow}" fill="#000" transform="translate(7 7)"/>
<path d="{arrow}" fill="#fff" stroke="#000" stroke-width="6" stroke-linejoin="round"/>
{text("anton", "TO BE CONTINUED…", 895, 92, 46, anchor="middle", track=3)}</g>
{text("comic", "Thanks for reading! Follow for the next chapter.", 30, 86, 22)}
"""
    style = """.arr{animation:arr 1.8s ease-in-out infinite}@keyframes arr{0%,100%{transform:none}50%{transform:translateX(-14px)}}"""
    return svg(W, H, body, style, label="To be continued. Thanks for reading!")


def main():
    os.makedirs(OUT, exist_ok=True)
    files = {
        "header.svg": header(),
        "ch-about.svg": section("01", "WHO IS THIS GUY?", "ドン!"),
        "ch-work.svg": section("02", "THINGS I'VE BUILT", "ゴゴゴ"),
        "ch-stack.svg": section("03", "MY ARSENAL", "シャキーン"),
        "ch-facts.svg": section("04", "FUN FACTS", "!?"),
        "facts.svg": facts(),
        "footer.svg": footer(),
    }
    for c in CHAPTERS:
        files[f'card-{c["slug"]}.svg'] = chapter(c)
    for name, data in files.items():
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
            fh.write(data)
        print(f"{name:22s} {len(data) // 1024:5d} KB")


if __name__ == "__main__":
    main()
