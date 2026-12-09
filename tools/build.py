"""Builds the deep-space-terminal SVGs used by the profile README.

    python tools/build.py

All lettering is converted to outlines so the images look the same on every
machine (GitHub serves README images with no web fonts). Fonts used, all SIL OFL:
Anton (titles), Anonymous Pro Bold (terminal text).
Card art comes from the portfolio repo (assets/art/manga/*.png), tinted to phosphor green.

Change the text in the CONTENT section, rerun, commit the assets/ folder.
"""
import base64, io, math, os, random, sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets")
SRC = os.path.join(HERE, "..", "assets", "src")
ART = os.environ.get("PORTFOLIO_ART", os.path.join(HERE, "..", "..", "portfolio", "assets", "art", "manga"))
FONTS = {
    "anton": ("/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf", None),
    "mono": ("/usr/share/fonts/truetype/google-fonts/ofl/anonymouspro/AnonymousPro-Bold.ttf", None),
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




# ------------------------------------------------------------------ palette & shared bits
BG, PANEL = "#030806", "#07100b"
G, GD, GF = "#43ff8e", "#1f8a4c", "#0e3a22"      # phosphor green, dim, faint
AMB, RED = "#ffb21e", "#ff4141"

REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
BASE_CSS = """
.flick{animation:flick 4s steps(1) infinite}
@keyframes flick{0%{opacity:1}92%{opacity:.86}93%{opacity:1}96%{opacity:.92}97%{opacity:1}}
.roll{animation:roll 6s linear infinite}@keyframes roll{0%{transform:translateY(-120px)}100%{transform:translateY(600px)}}
.blink{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}
"""
DEFS = f"""
<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="2" fill="#000" opacity=".45"/></pattern>
<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="{GF}" stroke-width="1"/></pattern>
<pattern id="haz" width="30" height="30" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="30" height="30" fill="#0a0a0a"/><rect width="15" height="30" fill="{AMB}"/></pattern>
<radialGradient id="vig" cx=".5" cy=".5" r=".75"><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".75"/></radialGradient>
<linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{G}" stop-opacity="0"/><stop offset=".5" stop-color="{G}" stop-opacity=".09"/><stop offset="1" stop-color="{G}" stop-opacity="0"/></linearGradient>
<filter id="glow" x="-20%" y="-40%" width="140%" height="180%"><feGaussianBlur stdDeviation="3.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<filter id="glowS" x="-20%" y="-40%" width="140%" height="180%"><feGaussianBlur stdDeviation="1.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
"""


def svg(w, h, body, style="", defs="", label=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{label}">\n<defs>{DEFS}{defs}</defs>\n'
            f'<style>{BASE_CSS}{style}{REDUCED}</style>\n{body}\n</svg>\n')


def screen(x, y, w, h, inner, rx=14, bezel=True):
    """A CRT screen: dark glass, faint grid, content, then scanlines, rolling bar and vignette."""
    cid = f"scr{x}_{y}_{w}"
    b = (f'<rect x="{x - 8}" y="{y - 8}" width="{w + 16}" height="{h + 16}" rx="{rx + 6}" fill="#0b120e" stroke="#1c3326" stroke-width="2"/>'
         if bezel else "")
    return f"""{b}
<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>
<g clip-path="url(#{cid})">
  <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{BG}"/>
  <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#grid)"/>
  <g class="flick">{inner}</g>
  <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#scan)"/>
  <rect class="roll" x="{x}" y="{y}" width="{w}" height="110" fill="url(#bar)"/>
  <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#vig)"/>
</g>
<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="none" stroke="{GD}" stroke-opacity=".6" stroke-width="2"/>"""


def brackets(x, y, w, h, n=22, col=G, sw=3):
    return (f'<path d="M{x} {y + n}V{y}H{x + n} M{x + w - n} {y}H{x + w}V{y + n} M{x + w} {y + h - n}V{y + h}H{x + w - n} '
            f'M{x + n} {y + h}H{x}V{y + h - n}" fill="none" stroke="{col}" stroke-width="{sw}"/>')


def typed(font, s, x, y, size, delay, dur=None, fill=G, track=0, bg=BG):
    """Text revealed left-to-right like a teletype, by sliding a cover off it."""
    w = F[font].width(s, size, track) + 6
    dur = dur or max(0.4, len(s) * 0.035)
    steps = max(4, len(s))
    return (f'<g filter="url(#glowS)">{text(font, s, x, y, size, track=track, fill=fill)}</g>'
            f'<rect x="{x - 2}" y="{y - size}" width="{w + 4}" height="{size * 1.35:.0f}" fill="{bg}" '
            f'style="transform-box:fill-box;transform-origin:right;animation:type {dur:.2f}s {delay:.2f}s steps({steps}) both"/>')


TYPE_CSS = "@keyframes type{0%{transform:scaleX(1)}100%{transform:scaleX(0)}}"


def embed_green(name, width, punch=False):
    im = Image.open(os.path.join(ART, name)).convert("L")
    h = round(im.size[1] * width / im.size[0])
    im = im.resize((width, h), Image.LANCZOS)
    if punch:
        im = ImageOps.autocontrast(im, cutoff=2)
    im = ImageOps.colorize(im, black="#020a05", white="#8dffb8" if punch else "#3ee883", mid="#1f8a4c" if punch else "#13603a").quantize(20)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), width, h


# ------------------------------------------------------------------ CONTENT
NAME = "OZAN HESSICK"
READOUT = [("ROLE", "DEVSECOPS ENGINEER", G), ("SECTOR", "FINTECH", G), ("SIGNAL", "40M+ VIEWS", AMB)]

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
def radar(cx, cy, r, blips, seed=1):
    rnd = random.Random(seed)
    rings = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r * k / 4:.0f}" fill="none" stroke="{GD}" stroke-width="{2 if k == 4 else 1.2}"/>' for k in range(1, 5))
    ticks = "".join(
        f'<path d="M{cx + math.cos(a) * (r - (10 if i % 3 == 0 else 5)):.1f} {cy + math.sin(a) * (r - (10 if i % 3 == 0 else 5)):.1f}'
        f'L{cx + math.cos(a) * r:.1f} {cy + math.sin(a) * r:.1f}" stroke="{G}" stroke-width="2"/>'
        for i in range(36) for a in [i / 36 * math.tau])
    cross = f'<path d="M{cx - r} {cy}H{cx + r}M{cx} {cy - r}V{cy + r}" stroke="{GD}" stroke-width="1.2"/>'
    # sweep: a stack of thin wedges fading out behind the leading edge
    sweep = []
    for i in range(24):
        a0, a1 = -math.radians(i * 2.5), -math.radians(i * 2.5 + 2.6)
        op = 0.55 * (1 - i / 24) ** 1.6
        sweep.append(f'<path d="M{cx} {cy}L{cx + math.cos(a0) * r:.1f} {cy + math.sin(a0) * r:.1f}'
                     f'A{r} {r} 0 0 0 {cx + math.cos(a1) * r:.1f} {cy + math.sin(a1) * r:.1f}Z" fill="{G}" opacity="{op:.3f}"/>')
    sweep.append(f'<path d="M{cx} {cy}L{cx + r} {cy}" stroke="{G}" stroke-width="3" filter="url(#glowS)"/>')
    bl = []
    for i, (ang, dist) in enumerate(blips):
        a = math.radians(ang)
        x, y = cx + math.cos(a) * r * dist, cy + math.sin(a) * r * dist
        delay = (ang % 360) / 360 * 4  # sweep takes 4s; light up as it passes
        bl.append(f'<g style="transform-box:fill-box;transform-origin:center;animation:blip 4s {delay:.2f}s linear infinite">'
                  f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{G}" filter="url(#glow)"/>'
                  f'<circle cx="{x:.1f}" cy="{y:.1f}" r="14" fill="none" stroke="{G}" stroke-width="2"/></g>')
    return (f'{rings}{ticks}{cross}<g style="transform-origin:{cx}px {cy}px;animation:sweep 4s linear infinite">{"".join(sweep)}</g>'
            f'{"".join(bl)}<circle cx="{cx}" cy="{cy}" r="5" fill="{G}"/>')


RADAR_CSS = """@keyframes sweep{to{transform:rotate(360deg)}}
@keyframes blip{0%{opacity:1;transform:scale(1.25)}30%{opacity:.45;transform:scale(1)}70%{opacity:.08}100%{opacity:0}}"""


def header():
    W, H = 1200, 470
    sx, sy, sw, sh = 22, 22, W - 44, H - 44
    rx_, ry_ = 940, 222
    lines = [
        typed("mono", "> BOOT SEQUENCE ............ OK", 62, 82, 19, 0.2, fill=GD),
        typed("mono", "> CREW FILE 0001 // ACCESS GRANTED", 62, 110, 19, 1.0, fill=G),
    ]
    tsz = fit("anton", NAME, 560, 112, track=3)
    title = (f'<g class="title" filter="url(#glow)">{text("anton", NAME, 60, 232, tsz, track=3, fill=G)}</g>')
    ro = []
    for i, (k, v, col) in enumerate(READOUT):
        y = 286 + i * 36
        lab = f"{k} " + "." * (10 - len(k))
        ro.append(typed("mono", lab, 62, y, 23, 2.0 + i * 0.6, fill=GD))
        ro.append(typed("mono", v, 62 + F["mono"].width(lab + " ", 23), y, 23, 2.3 + i * 0.6, fill=col))
    cur_x = 62 + F["mono"].width("SIGNAL .... " + READOUT[-1][1] + " ", 23)
    cursor = f'<rect class="blink" x="{cur_x:.0f}" y="{286 + 72 - 20}" width="14" height="24" fill="{AMB}"/>'
    rad = radar(rx_, ry_, 150, [(35, .55), (118, .72), (200, .4), (305, .82), (250, .9)])
    rad_lab = (text("mono", "SIGNAL SCAN", rx_ - 150, ry_ - 166, 16, fill=GD, track=2)
               + f'<g class="blink">{text("mono", "CONTACTS: 5", rx_ + 150, ry_ - 166, 16, anchor="end", fill=AMB, track=2)}</g>'
               + text("mono", "RANGE 040M", rx_ - 150, ry_ + 178, 16, fill=GD, track=2)
               + text("mono", "BRG 000-359", rx_ + 150, ry_ + 178, 16, anchor="end", fill=GD, track=2))
    hz_y = sy + sh - 40
    hazard = (f'<rect x="{sx}" y="{hz_y}" width="{sw}" height="40" fill="url(#haz)" opacity=".92"/>'
              f'<rect x="60" y="{hz_y + 6}" width="560" height="28" fill="#0a0a0a"/>'
              f'<g class="blink2">{text("mono", "CAUTION // BIOHAZARD CONTAINMENT LEVEL 4", 74, hz_y + 27, 18, fill=AMB, track=1.5)}</g>')
    inner = "".join(lines) + title + "".join(ro) + cursor + rad + rad_lab + hazard
    body = f'<rect width="{W}" height="{H}" rx="26" fill="#060b08"/>' + screen(sx, sy, sw, sh, inner, rx=20, bezel=False) + \
           f'<rect x="3" y="3" width="{W - 6}" height="{H - 6}" rx="24" fill="none" stroke="#1c3326" stroke-width="4"/>'
    style = TYPE_CSS + RADAR_CSS + """
.title{animation:boot 1.2s .4s steps(6) both}@keyframes boot{0%{opacity:0}30%{opacity:.8}45%{opacity:.1}100%{opacity:1}}
.blink2{animation:blink 1.6s steps(1) infinite}"""
    return svg(W, H, body, style, label="Ozan Hessick: DevSecOps engineer in FinTech and content creator with over 40 million views")


# ------------------------------------------------------------------ section banners
def section(no, title, status):
    W, H = 1200, 96
    inner = (f'<rect x="10" y="10" width="190" height="76" fill="url(#haz)"/>'
             f'<rect x="28" y="24" width="154" height="48" fill="#0a0a0a"/>'
             + text("anton", "SEC. " + no, 105, 62, 32, anchor="middle", track=2, fill=AMB)
             + f'<g class="ti" filter="url(#glow)">{text("anton", title, 228, 64, 40, track=3, fill=G)}</g>'
             + f'<g class="blink">{text("mono", status, W - 40, 59, 20, anchor="end", fill=AMB, track=2)}</g>')
    body = screen(10, 10, W - 20, H - 20, inner, rx=8, bezel=False) + \
        f'<rect x="4" y="4" width="{W - 8}" height="{H - 8}" rx="12" fill="none" stroke="#1c3326" stroke-width="4"/>'
    style = TYPE_CSS + ".ti{animation:boot 1s steps(5) both}@keyframes boot{0%{opacity:0}40%{opacity:.7}55%{opacity:.15}100%{opacity:1}}"
    return svg(W, H, body, style, label=f"Section {no}: {title.title()}")


# ------------------------------------------------------------------ project cards
JET = ('<path d="M-150 0 C-150 -14 -120 -20 -60 -20 L95 -18 C130 -16 150 -6 158 0 C150 6 130 16 95 18 L-60 20 C-120 20 -150 14 -150 0Z"/>'
       '<path d="M-10 -18 L-70 -100 L-40 -100 L45 -18Z M-10 18 L-70 100 L-40 100 L45 18Z"/>'
       '<path d="M-130 -16 L-160 -62 L-140 -62 L-100 -18Z"/><path d="M-150 0 L150 0"/>')


def jet_art(x, y, w, h):
    cx, cy = x + w * 0.58, y + h * 0.5
    trail = "".join(f'<circle cx="{cx - 210 - k * 34}" cy="{cy + 40 + k * 7}" r="{4 - k * .35:.1f}" fill="{G}" opacity="{.9 - k * .09:.2f}"/>' for k in range(9))
    rings = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{GF}" stroke-width="2"/>' for r in (60, 120, 180, 240))
    return (f'{rings}<path d="M{x} {cy}H{x + w}M{cx} {y}V{y + h}" stroke="{GF}" stroke-width="2"/>{trail}'
            f'<g class="jet"><g transform="translate({cx} {cy}) rotate(-12) scale(1.15)" fill="none" stroke="{G}" stroke-width="3.5" '
            f'stroke-linejoin="round" filter="url(#glowS)">{JET}</g></g>'
            f'{brackets(cx - 200, cy - 110, 400, 220, n=26, col=AMB, sw=3)}'
            f'<g class="blink">{text("mono", "TRACK LOCK", cx - 196, cy - 120, 16, fill=AMB, track=2)}</g>')


def chapter(c):
    W, H = 600, 412
    ax, ay, aw, ah = 22, 22, W - 44, 226
    if c["art"]:
        uri, iw, ih = embed_green(c["art"], 720)
        sc = max(aw / iw, ah / ih)
        dw, dh = iw * sc, ih * sc
        art = (f'<g class="kb"><image href="{uri}" x="{ax + (aw - dw) / 2:.1f}" y="{ay + (ah - dh) / 2:.1f}" '
               f'width="{dw:.1f}" height="{dh:.1f}" preserveAspectRatio="none"/></g>')
    else:
        art = jet_art(ax, ay, aw, ah)
    tsz = fit("anton", c["title"], W - 70, 44, track=2)
    tags, tx = [], 34
    for t in c["tags"]:
        tw = F["mono"].width(t, 15, 1) + 20
        tags.append(f'<rect x="{tx}" y="{H - 58}" width="{tw:.0f}" height="28" fill="none" stroke="{GD}" stroke-width="2"/>'
                    + text("mono", t, tx + 10, H - 39, 15, track=1, fill=G))
        tx += tw + 10
    inner = (f'<clipPath id="art"><rect x="{ax}" y="{ay}" width="{aw}" height="{ah}"/></clipPath>'
             f'<g clip-path="url(#art)">{art}</g>'
             f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" fill="none" stroke="{GD}" stroke-width="2"/>'
             f'<rect x="{ax}" y="{ay}" width="112" height="34" fill="{AMB}"/>'
             + text("mono", "FILE " + c["no"], ax + 56, ay + 24, 19, anchor="middle", track=2, fill="#0a0a0a")
             + f'<g filter="url(#glow)">{text("anton", c["title"], 34, ay + ah + 56, tsz, track=2, fill=G)}</g>'
             + text("mono", c["line"], 34, ay + ah + 86, fit("mono", c["line"], W - 68, 17), fill=GD)
             + "".join(tags)
             + f'<g class="blink">{text("mono", "OPEN >>", W - 34, H - 38, 20, anchor="end", fill=AMB, track=2)}</g>'
             + brackets(14, 14, W - 28, H - 28, n=20, col=GD, sw=2))
    body = f'<rect width="{W}" height="{H}" rx="18" fill="#060b08"/>' + screen(10, 10, W - 20, H - 20, inner, rx=12, bezel=False) + \
        f'<rect x="3" y="3" width="{W - 6}" height="{H - 6}" rx="16" fill="none" stroke="#1c3326" stroke-width="4"/>'
    style = """.kb{transform-box:fill-box;transform-origin:center;animation:kb 14s ease-in-out infinite alternate}
@keyframes kb{0%{transform:scale(1)}100%{transform:scale(1.08) translate(-1.5%,1%)}}
.jet{animation:jet 2.4s ease-in-out infinite}@keyframes jet{50%{transform:translate(5px,-6px)}}"""
    return svg(W, H, body, style, label=f'File {c["no"]}: {c["title"].title()}. {c["line"]}')


# ------------------------------------------------------------------ specimen log (fun facts)
def facts():
    W, H = 1200, 400
    pw, gap = 378, 13
    xs = [10 + i * (pw + gap) for i in range(3)]

    def pod(x, no, title, sub, content):
        hdr = (f'<rect x="{x}" y="10" width="{pw}" height="40" fill="url(#haz)"/>'
               f'<rect x="{x + 14}" y="16" width="170" height="28" fill="#0a0a0a"/>'
               + text("mono", f"SPECIMEN {no}", x + 24, 37, 18, fill=AMB, track=2))
        cap = (f'<g filter="url(#glowS)">{text("mono", title, x + 20, H - 50, fit("mono", title, pw - 40, 21), fill=G)}</g>'
               + text("mono", sub, x + 20, H - 24, fit("mono", sub, pw - 40, 15), fill=GD))
        return screen(x, 10, pw, H - 20, hdr + content + cap, rx=10, bezel=False)

    def tube(cx, top, bot, w, contents, bubbles_seed):
        rnd = random.Random(bubbles_seed)
        bub = "".join(
            f'<circle cx="{cx + rnd.uniform(-w / 2 + 12, w / 2 - 12):.0f}" cy="{bot - 10}" r="{rnd.uniform(2, 5):.1f}" fill="none" stroke="{G}" stroke-width="1.5" '
            f'style="animation:rise {rnd.uniform(2.5, 4.5):.1f}s {rnd.uniform(0, 4):.1f}s linear infinite"/>' for _ in range(10))
        x0 = cx - w / 2
        return (f'<rect x="{x0}" y="{top + 16}" width="{w}" height="{bot - top - 16}" rx="{w / 2 - 6}" fill="{G}" fill-opacity=".08" stroke="{G}" stroke-width="3"/>'
                f'<rect x="{x0 + 2}" y="{top + 60}" width="{w - 4}" height="{bot - top - 62}" rx="{w / 2 - 8}" fill="{G}" fill-opacity=".12"/>'
                f'{contents}{bub}'
                f'<path d="M{x0 + 14} {top + 40}V{bot - 30}" stroke="{G}" stroke-opacity=".5" stroke-width="4" stroke-linecap="round"/>'
                f'<rect x="{x0 - 10}" y="{top}" width="{w + 20}" height="22" rx="4" fill="#0b1a12" stroke="{G}" stroke-width="3"/>'
                f'<rect x="{x0 - 10}" y="{bot - 6}" width="{w + 20}" height="22" rx="4" fill="#0b1a12" stroke="{G}" stroke-width="3"/>')

    # 1: cheese in a containment tube
    cx = xs[0] + pw / 2
    T, P1, P2, P2b, Tb = (cx - 62, 214), (cx + 28, 178), (cx + 62, 194), (cx + 62, 250), (cx - 62, 262)
    pts = lambda *q: " ".join(f"{x},{y}" for x, y in q)
    cheese = (f'<g class="float" filter="url(#glowS)" fill="none" stroke="{G}" stroke-width="3" stroke-linejoin="round">'
              f'<polygon points="{pts(T, P2, P2b, Tb)}"/><polygon points="{pts(T, P1, P2)}" fill="{G}" fill-opacity=".25"/>'
              + "".join(f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{r * .75}"/>' for x, y, r in
                        [(cx - 25, 232, 8), (cx + 18, 230, 10), (cx + 42, 241, 5), (cx - 2, 250, 5)]) + "</g>")
    stamp = (f'<g class="stamp" transform="rotate(-14 {cx} 230)"><rect x="{cx - 120}" y="208" width="240" height="46" fill="none" stroke="{RED}" stroke-width="4"/>'
             + text("anton", "QUARANTINED", cx, 245, 34, anchor="middle", track=3, fill=RED) + "</g>")
    p1 = pod(xs[0], "01", "HOSTILE: CHEESE", "will eat almost anything else",
             tube(cx, 64, 298, 150, cheese, 3) + stamp)

    # 2: favourite games as data cartridges
    def cart(x, y, t1, t2, cls, img, align="xMidYMid"):
        cw, lw, lh = 164, 148, 92
        uri, iw, ih = embed_green(os.path.join(SRC, img), 320, punch=True)
        cid = "lab" + cls
        return (f'<g class="{cls}"><rect x="{x}" y="{y}" width="{cw}" height="196" rx="6" fill="{BG}" stroke="{G}" stroke-width="3" filter="url(#glowS)"/>'
                f'<clipPath id="{cid}"><rect x="{x + 8}" y="{y + 8}" width="{lw}" height="{lh}"/></clipPath>'
                f'<image href="{uri}" x="{x + 8}" y="{y + 8}" width="{lw}" height="{lh}" preserveAspectRatio="{align} slice" clip-path="url(#{cid})"/>'
                f'<rect x="{x + 8}" y="{y + 8}" width="{lw}" height="{lh}" fill="url(#scan)" opacity=".5"/>'
                f'<rect x="{x + 8}" y="{y + 8}" width="{lw}" height="{lh}" fill="none" stroke="{G}" stroke-width="2"/>'
                + "".join(f'<rect x="{x + 32 + k * 17}" y="{y + 180}" width="10" height="16" fill="{G}"/>' for k in range(6))
                + f'<g filter="url(#glowS)">'
                + text("anton", t1, x + cw / 2, y + 136, fit("anton", t1, 144, 24), anchor="middle", track=1, fill=G)
                + text("anton", t2, x + cw / 2, y + 162, fit("anton", t2, 144, 20), anchor="middle", track=1, fill=G) + "</g></g>")
    x2 = xs[1]
    p2 = pod(x2, "02", "FAVORITE GAMES", "can't pick one. won't pick one.",
             cart(x2 + 14, 86, "DISCO", "ELYSIUM", "c0", "disco-elysium.png") + cart(x2 + 200, 74, "PATHOLOGIC", "2", "c1", "pathologic-2.png", align="xMinYMid")
             + f'<g class="pulse">{text("anton", "VS", x2 + pw / 2 + 4, 196, 34, anchor="middle", fill=AMB)}</g>')

    # 3: forearm scan with a sleeve of panels
    x3 = xs[2]
    ox = x3 - 820
    arm = f"M{ox + 884} 330 C {ox + 930} 250 {ox + 1000} 170 {ox + 1062} 104 L{ox + 1176} 104 C {ox + 1150} 190 {ox + 1122} 270 {ox + 1104} 330Z"
    cells, rnd = [], random.Random(5)
    for r in range(5):
        for k in range(6):
            x0, y0 = ox + 860 + k * 58 + rnd.uniform(-5, 5), 104 + r * 46 + rnd.uniform(-5, 5)
            op = rnd.choice([0, .15, .35, .6])
            cells.append(f'<rect class="cell" style="animation-delay:{(r * 6 + k) * 0.07:.2f}s" x="{x0:.0f}" y="{y0:.0f}" width="50" height="40" '
                         f'fill="{G}" fill-opacity="{op}" stroke="{G}" stroke-width="2"/>')
    fist = (f'<rect x="{ox + 1052}" y="60" width="132" height="58" rx="20" fill="{BG}" stroke="{G}" stroke-width="3"/>'
            + "".join(f'<path d="M{ox + 1084 + k * 30} 64V84" stroke="{G}" stroke-width="3" stroke-linecap="round"/>' for k in range(3)))
    scanline = f'<rect class="scanY" x="{x3}" y="60" width="{pw}" height="3" fill="{AMB}" filter="url(#glowS)"/>'
    p3 = pod(x3, "03", "SUBJECT: TATTOO SLEEVE", "it's all manga panels.",
             f'<clipPath id="armc"><path d="{arm}"/></clipPath><g clip-path="url(#armc)">{"".join(cells)}</g>'
             f'<path d="{arm}" fill="none" stroke="{G}" stroke-width="3" filter="url(#glowS)"/>{fist}{scanline}')

    body = f'<rect width="{W}" height="{H}" rx="18" fill="#060b08"/>{p1}{p2}{p3}' + \
        f'<rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="16" fill="none" stroke="#1c3326" stroke-width="4"/>'
    style = """
@keyframes rise{0%{transform:translateY(0);opacity:0}10%{opacity:1}100%{transform:translateY(-230px);opacity:0}}
.float{animation:float 3s ease-in-out infinite}@keyframes float{50%{transform:translateY(-10px)}}
.stamp{animation:stamp 3s steps(1) infinite}@keyframes stamp{0%{opacity:1}50%{opacity:.35}}
.c0,.c1{animation:bob 2.6s ease-in-out infinite}.c1{animation-delay:-1.3s}@keyframes bob{50%{transform:translateY(-8px)}}
.pulse{transform-box:fill-box;transform-origin:center;animation:vs 1.3s ease-in-out infinite}@keyframes vs{50%{transform:scale(1.18)}}
.cell{animation:ink 5s ease-in-out infinite}@keyframes ink{0%,4%{opacity:0}10%,100%{opacity:1}}
.scanY{animation:sy 3s ease-in-out infinite alternate}@keyframes sy{to{transform:translateY(250px)}}
"""
    return svg(W, H, body, style, label="Specimen log: I hate cheese but will eat almost anything else; my favorite games are Disco Elysium and Pathologic 2; I have a tattoo sleeve of manga panels")


# ------------------------------------------------------------------ footer
def footer():
    W, H = 1200, 150
    rnd = random.Random(9)
    static = "".join(f'<rect x="{rnd.uniform(640, 1170):.0f}" y="{rnd.uniform(20, 130):.0f}" width="{rnd.uniform(2, 30):.0f}" height="2" fill="{G}" opacity="{rnd.uniform(.1, .5):.2f}"/>' for _ in range(140))
    inner = (f'<g class="static">{static}</g>'
             + typed("mono", "> END OF TRANSMISSION", 40, 66, 24, 0.3, fill=G)
             + typed("mono", "  Thanks for reading. Don't go into the vents alone.", 40, 100, 17, 1.2, fill=GD)
             + f'<g filter="url(#glow)" class="blink">{text("anton", "SIGNAL CONTINUES ▶", W - 50, 92, 38, anchor="end", track=3, fill=AMB)}</g>')
    body = f'<rect width="{W}" height="{H}" rx="18" fill="#060b08"/>' + screen(10, 10, W - 20, H - 20, inner, rx=12, bezel=False) + \
        f'<rect x="3" y="3" width="{W - 6}" height="{H - 6}" rx="16" fill="none" stroke="#1c3326" stroke-width="4"/>'
    style = TYPE_CSS + ".static{animation:st .3s steps(3) infinite}@keyframes st{33%{transform:translateX(-40px)}66%{transform:translate(25px,6px)}}"
    return svg(W, H, body, style, label="End of transmission. Thanks for reading!")


def main():
    os.makedirs(OUT, exist_ok=True)
    files = {
        "header.svg": header(),
        "ch-about.svg": section("01", "CREW MANIFEST", "[ VERIFIED ]"),
        "ch-work.svg": section("02", "MISSION LOGS", "[ 4 FILES ]"),
        "ch-stack.svg": section("03", "LOADOUT", "[ ARMED ]"),
        "ch-facts.svg": section("04", "SPECIMEN LOG", "[ CONTAINED ]"),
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
