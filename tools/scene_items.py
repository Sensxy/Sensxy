"""The item box: one object per project, each lit on dark felt like an inventory examine screen.
Writes assets/src/item-<slug>.png. The open book uses manga pages from the portfolio repo
(set PORTFOLIO_ART if it is not at ../../Portfolio/assets/art/manga)."""
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

ART = os.environ.get("PORTFOLIO_ART", os.path.join(HERE, "..", "..", "..", "..", "..", "..", "..", "..", "Github Projects", "Portfolio", "assets", "art", "manga"))
if not os.path.isdir(ART):
    ART = os.path.join(os.path.expanduser("~"), "Github Projects", "Portfolio", "assets", "art", "manga")

reset()
rnd = random.Random(3)

FELT = grime_mat("felt", "#120d0b", "#1f1714", scale=90, rough=.95, bump=.25)
box("cloth", (0, 0, -.05), (20, 20, .1), FELT, bw=0)
world("#0a0706", strength=.1)
light("key", "SPOT", (-2.2, -2.0, 4.2), 900, (1, .86, .7), size=.4, target=(0, 0, 0), spot=50, blend=.7)
light("rim", "AREA", (1.8, 2.6, 1.6), 140, (.7, .75, .85), size=2.5, target=(0, 0, .2))
camera((0, -3.4, 3.0), (0, -.05, .15), lens=52, fstop=5.6)


def done(objs, name):
    render(name, 720, 720, samples=320)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


def tracked(fn):
    before = set(bpy.data.objects)
    fn()
    return [o for o in bpy.data.objects if o not in before]


# ------------------------------------------------------------------ the manga volume, open
def book():
    COVER = grime_mat("cover", "#3d0f0b", "#5a1912", scale=60, rough=.8, bump=.3)
    EDGE = paper_mat("pageedge", light="#d6ccb2", dark="#b3a586", scale=40)
    pages = sorted(f for f in os.listdir(ART) if f.endswith(".png")) if os.path.isdir(ART) else []
    pick = [os.path.join(ART, p) for p in ("dashboard.png", "anidb.png", "vault.png") if p in pages] or [None] * 3

    def page_mat(i):
        if pick[i]:
            return image_mat(f"page{i}", pick[i], tint=("#1b1512", "#d9cfb6"), rough=.85)
        return paper_mat(f"page{i}")
    root = empty("book", (0, .05, 0), (0, 0, math.radians(-8)))
    W, H, T = 1.0, 1.45, .12
    for side in (-1, 1):
        # cover board, angled up a touch from the spine
        cv = box("cover", (side * W / 2, 0, .015), (W + .06, H + .08, .03), COVER, bw=.008, rot=(0, math.radians(-side * 4), 0))
        cv.parent = root

        def arc(x, y, s=side):
            u = abs(x + s * W / 2) / W       # 0 at the spine, 1 at the fore edge
            return T * (math.sin(min(1, u * 2.2) * math.pi / 2)) * (1 - .25 * u)
        blk = sheet("pageblock", W, H, EDGE, loc=(side * W / 2, 0, .03), cuts=40, warp=arc, thick=0)
        sol = blk.modifiers.new("solid", "SOLIDIFY")
        sol.thickness, sol.offset = .1, -1
        blk.parent = root
        top = sheet("page", W - .02, H - .04, page_mat(0 if side < 0 else 1), loc=(side * W / 2, 0, .032), cuts=40, warp=arc, thick=.002)
        top.parent = root
        if side > 0:
            top.scale.x = -1   # keep the art reading the right way on the right-hand page
    # one page mid-turn, curling up off the right side
    turn = sheet("turning", W - .04, H - .06, page_mat(2), cuts=40, thick=.002,
                 warp=lambda x, y: .55 * math.sin((x / (W - .04) + .5) * math.pi * .55) ** 1.4)
    turn.parent = root
    turn.location = (W / 2 - .02, 0, .14)
    turn.rotation_euler = (0, math.radians(-38), 0)
    rod("spine", (0, -H / 2 - .04, .01), (0, H / 2 + .04, .01), .035, COVER).parent = root


# ------------------------------------------------------------------ a VHS tape
def tape():
    PLASTIC = grime_mat("plastic", "#0b0a0a", "#1a1817", scale=200, rough=.42, bump=.05)
    WINDOW = mat("window", "#4a4440", rough=.03)
    WINDOW.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = .85
    LABEL = paper_mat("label", light="#e1d8c2", dark="#c2b493", scale=20)
    SPOOL = mat("spool", "#cfc8bb", rough=.4)
    TAPEMAT = mat("tapeband", "#2a1c14", rough=.3, metal=.3)
    INK = mat("pen", "#1a1d33", rough=.6)
    root = empty("vhs", (0, 0, .13), (0, 0, math.radians(18)))
    L, D, T = 1.9, 1.04, .25
    box("shell", (0, 0, 0), (L, D, T), PLASTIC, bw=.025).parent = root
    box("seam", (0, 0, 0), (L + .004, D + .004, .01), mat("seam", "#050505", rough=.6), bw=0).parent = root
    box("window", (0, .05, T / 2 + .016), (.9, .36, .006), WINDOW, bw=.002).parent = root
    box("windowbed", (0, .05, T / 2 + .0005), (.92, .38, .001), mat("bed", "#2b2622", rough=.6), bw=0).parent = root
    for sx in (-.27, .27):  # spools seen through the window
        cyl("spool", (sx, .05, T / 2 + .004), .16, .006, SPOOL, bw=0).parent = root
        cyl("wound", (sx, .05, T / 2 + .006), .15 if sx < 0 else .09, .006, TAPEMAT, bw=0).parent = root
        cyl("hubhole", (sx, .05, T / 2 + .0075), .03, .006, mat("hubdark", "#111111"), bw=0).parent = root
    box("lbl_top", (0, -.33, T / 2 + .002), (1.35, .28, .004), LABEL, bw=0).parent = root
    label("Ep. 1-24", (-.6, -.33, T / 2 + .006), .19, m=INK, align="LEFT", fnt="MTCORSVA.TTF").parent = root
    label("don't tape over", (.63, -.36, T / 2 + .006), .11, m=INK, align="RIGHT", fnt="MTCORSVA.TTF").parent = root
    box("lbl_spine", (0, -D / 2 - .002, 0), (1.5, .004, .17), LABEL, bw=0).parent = root
    label("SUBS", (0, -D / 2 - .006, 0), .1, rot=(math.radians(90), 0, 0), m=INK, fnt="MTCORSVA.TTF").parent = root
    for sx in (-1, 1):  # the little screw holes and ridges
        cyl("screw", (sx * .82, .38, T / 2), .025, .01, mat("screwhole", "#020202"), bw=0).parent = root
    box("flap", (0, D / 2 - .06, T / 2 - .01), (L - .2, .12, .02), PLASTIC, bw=.01).parent = root


# ------------------------------------------------------------------ a folded street map with a route marked
def town_map():
    PRINT = image_mat("mapprint", os.path.join(SRC, "map_texture.png"), rough=.9)
    MW, MH, panels = 2.1, 1.45, 4

    def zig(x, y):
        t = (x / MW + .5) * panels
        return .09 * abs(t - 2 * round(t / 2)) + .02 * (y / MH) ** 2
    root = empty("map", (0, 0, .02), (0, 0, math.radians(-10)))
    sheet("mapsheet", MW, MH, PRINT, cuts=64, warp=zig, thick=.004).parent = root


# ------------------------------------------------------------------ a valve handle, red paint chipping to rust
def valve():
    PAINT = grime_mat("redpaint", "#3b1a0e", "#7a1a10", scale=14, rough=.55, bump=.35, pos0=.42, metal=.42)
    root = empty("valve", (0, .05, .2), (math.radians(16), 0, math.radians(10)))
    R = .95
    torus("rim", (0, 0, 0), R, .075, PAINT).parent = root
    cyl("hub", (0, 0, 0), .2, .2, PAINT, bw=.03).parent = root
    box("socket", (0, 0, .1), (.12, .12, .02), mat("hole", "#050404"), bw=0).parent = root
    for k in range(5):
        a = k / 5 * math.tau + .3
        rod("spoke", (math.cos(a) * .18, math.sin(a) * .18, 0), (math.cos(a) * (R - .05), math.sin(a) * (R - .05), 0), .045, PAINT).parent = root
    for k in range(10):  # grip bumps on the rim
        a = k / 10 * math.tau
        cyl("grip", (math.cos(a) * R, math.sin(a) * R, .0), .085, .05, PAINT, rot=(0, 0, a), bw=.02).parent = root


for name, fn in (("item-portfolio", book), ("item-anidb", tape), ("item-flightradar", town_map), ("item-k8s", valve)):
    done(tracked(fn), name)
