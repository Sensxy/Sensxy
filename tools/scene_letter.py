"""The about section: a folded letter on a desk, with its envelope and a rusted key.
Writes assets/src/letter.png. The letter text is LETTER below; keep it in step with build.py."""
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

LETTER = ("To whoever finds this,\n\n"
          "I'm Ozan, a DevSecOps engineer in FinTech, somewhere in the United States. "
          "I automate the systems that make a real difference, and I bring a content "
          "creator's instinct to it: 40M+ views across my socials taught me how to make "
          "technical work land with people.\n\n"
          "When I'm not at work, I'm gaming, travelling, reading manga, watching anime, "
          "or at the gym. If you're looking for me, that's where I'll be.")
SIGNATURE = "Ozan"

reset()
rnd = random.Random(4)
PAPER = paper_mat("letterpaper", light="#ddd2b6", dark="#b5a483", scale=5)
ENVELOPE = paper_mat("envelope", light="#c9b892", dark="#9c8763", scale=4)
INK = mat("ink", "#0c0908", rough=.7)
BLOOD = mat("blood", "#3a0a06", rough=.55)
RUST = grime_mat("rust", "#3a1a0d", "#7a3a1c", scale=30, rough=.85, bump=.6, pos0=.35, metal=.45)
WOOD = wood_mat("desk", "#100906", "#2a170c")
WOOD.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 0
WOOD.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .75

# ------------------------------------------------------------------ the desk
box("desk", (0, 0, -.1), (14, 10, .2), WOOD, bw=0)

# ------------------------------------------------------------------ the letter: folded in thirds, flattened out again
PW, PH = 3.2, 4.6


def folds(x, y):
    t = (y / PH + .5) * 3          # 0..3 across the three panels
    crease = abs(t - round(t))      # 0 at a fold
    z = .035 * (crease if round(t) in (1, 2) else 0) * (1 if round(t) == 1 else -.6)
    z += .025 * ((x / PW) ** 2) + .03 * max(0, (y / PH - .3)) ** 2 * 6 * max(0, x / PW + .2)  # corner lift
    return z


letter = empty("letter", (-.35, 0, 0.06), (0, 0, math.radians(-3)))
paper = sheet("paper", PW, PH, PAPER, cuts=60, warp=folds, thick=.006)
paper.parent = letter

text_objs = [label(LETTER, (-PW / 2 + .28, PH / 2 - .42, .05), .225, m=INK, align="LEFT", fnt="GARAIT.TTF", width=PW - .5, spacing=1.1),
             label(SIGNATURE, (PW / 2 - .45, -PH / 2 + .6, .05), .32, m=INK, align="RIGHT", fnt="GARAIT.TTF")]
for t in text_objs:
    t.parent = letter
# turn the lettering into meshes and lay them onto the paper so they follow its folds
bpy.context.view_layer.update()
for t in text_objs:
    bpy.ops.object.select_all(action="DESELECT")
    t.select_set(True)
    bpy.context.view_layer.objects.active = t
    bpy.ops.object.convert(target="MESH")
    sw = t.modifiers.new("wrap", "SHRINKWRAP")
    sw.target, sw.wrap_method, sw.wrap_mode, sw.offset = paper, "PROJECT", "ABOVE_SURFACE", .007
    sw.use_project_z, sw.use_negative_direction = True, True

# a few dried drops near the top corner
for k in range(7):
    d = cyl("drop", (PW / 2 - .45 + rnd.uniform(-.25, .25), PH / 2 - .35 + rnd.uniform(-.2, .2), .012), rnd.uniform(.012, .06), .004, BLOOD, bw=0, verts=24)
    d.scale = (1, rnd.uniform(1, 1.6), 1)
    for p in d.data.polygons:
        p.use_smooth = False
    d.parent = letter

# ------------------------------------------------------------------ the envelope, torn open
env = empty("env", (2.35, 1.75, .03), (0, 0, math.radians(14)))
sheet("env_body", 2.4, 1.5, ENVELOPE, cuts=20, warp=lambda x, y: .02 * (x / 1.2) ** 2, thick=.01).parent = env
flap = bpy.data.meshes.new("flap")
import bmesh as _bm
bm = _bm.new()
vs = [bm.verts.new(v) for v in ((-1.2, .75, .012), (1.2, .75, .012), (0, -.15, .02))]
bm.faces.new(vs)
bm.to_mesh(flap)
fo = link(bpy.data.objects.new("flap", flap), ENVELOPE)
fo.modifiers.new("solid", "SOLIDIFY").thickness = .006
fo.parent = env
label("For you", (0, -.25, .014), .2, m=INK, fnt="GARAIT.TTF").parent = env

# ------------------------------------------------------------------ a rusted key
key = empty("key", (1.95, -1.95, .055), (0, 0, math.radians(-28)))
torus("bow", (-.55, 0, 0), .2, .045, RUST).parent = key
cyl("shaft", (.1, 0, 0), .04, 1.1, RUST, rot=(0, math.radians(90), 0), bw=.01).parent = key
for k, (dx, h) in enumerate(((.42, .22), (.55, .16), (.6, .26))):
    box("bit", (dx, -h / 2 - .02, 0), (.09, h, .05), RUST, bw=.01).parent = key
cyl("collar", (-.3, 0, 0), .06, .08, RUST, rot=(0, math.radians(90), 0), bw=.01).parent = key

# ------------------------------------------------------------------ light and camera
world("#0f0a08", strength=.15)
light("lamp", "SPOT", (-3.5, 2.5, 6.5), 3000, (1, .74, .48), size=.8, target=(0, 0, 0), spot=70, blend=.9)
light("fill", "AREA", (4, -4, 4), 80, (.6, .65, .75), size=4, target=(0, 0, 0))
camera((.05, -1.3, 9.2), (.05, 0, 0), lens=64, fstop=8, rot=(math.radians(8), 0, 0))
render("letter", 1500, 1625, samples=384)
