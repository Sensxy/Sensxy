"""The header: a street at dusk, swallowed by fog. Writes assets/src/header.png."""
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

reset()
rnd = random.Random(7)

ASPHALT = grime_mat("asphalt", "#16140f", "#2c2924", scale=40, rough=.42, bump=.15)
PUDDLE = mat("puddle", "#0d0c0b", rough=.18)
CONCRETE = grime_mat("concrete", "#4a4640", "#6b665d", scale=8, rough=.85, bump=.2)
PAINT = mat("paint", "#9c968a", rough=.8)
WALL = [grime_mat(f"wall{i}", a, b, scale=3, rough=.9, bump=.2) for i, (a, b) in
        enumerate([("#3d3732", "#57504a"), ("#3a3a36", "#4f4e49"), ("#45372e", "#5e4a3d"), ("#2f2d2b", "#47443f")])]
GLASS = mat("glass", "#0a0a0b", rough=.08)
LIT = mat("lit", "#1a120a", rough=.3, emit="#ffb46b", emit_strength=2.2)
IRON = grime_mat("iron", "#1c1815", "#3b2a20", scale=10, rough=.7, bump=.2)
WOOD = grime_mat("pole", "#211a14", "#3a2d22", scale=6, rough=.9, mapping=(1, 1, 8))
LAMPGLASS = mat("lampglass", "#ffd9a0", rough=.2, emit="#ffc27a", emit_strength=18)
SIGN = mat("sign", "#5b2a1c", rough=.7)
WIRE = mat("wire", "#121110", rough=.6)


def chainlink(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*srgb("#58554f"), 1)
    b.inputs["Metallic"].default_value = .8
    b.inputs["Roughness"].default_value = .55
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs[0])

    def node(op, a, b=None, val=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                nt.links.new(x, n.inputs[i])
        return n.outputs[0]
    u = node("MULTIPLY", sep.outputs[0], 900.)
    v = node("MULTIPLY", sep.outputs[1], 34.)
    d1 = node("ABSOLUTE", node("SUBTRACT", node("FRACT", node("ADD", u, v)), .5))
    d2 = node("ABSOLUTE", node("SUBTRACT", node("FRACT", node("SUBTRACT", u, v)), .5))
    wire = node("GREATER_THAN", node("MAXIMUM", d1, d2), .43)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(wire, mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(b.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m


FENCE = chainlink("chainlink")

# ------------------------------------------------------------------ ground
box("road", (0, 60, -.05), (60, 160, .1), ASPHALT, bw=0)
for k in range(9):  # puddles
    x, y = rnd.uniform(-3.5, 3.5), rnd.uniform(6, 60)
    cyl("puddle", (x, y, .001), rnd.uniform(.3, .9), .002, PUDDLE, bw=0, verts=24).scale = (1, rnd.uniform(1.5, 3), 1)
for y in range(2, 140, 6):  # faded centre line
    box("dash", (0, y, .002), (.14, 3, .004), PAINT, bw=0)
box("sidewalk_r", (6, 60, .08), (4, 160, .16), CONCRETE, bw=.03)
box("curb_r", (4.05, 60, .09), (.2, 160, .2), CONCRETE, bw=.03)
box("sidewalk_l", (-6, 60, .08), (4, 160, .16), CONCRETE, bw=.03)
box("curb_l", (-4.05, 60, .09), (.2, 160, .2), CONCRETE, bw=.03)
for y in range(0, 140, 2):  # sidewalk slabs
    for sx in (-1, 1):
        box("joint", (sx * 6, y, .161), (4, .03, .002), mat("joint", "#2c2925"), bw=0)

# ------------------------------------------------------------------ buildings on the right
y = 4
while y < 150:
    w = rnd.uniform(8, 16)
    h = rnd.uniform(7, 16)
    d = rnd.uniform(8, 14)
    x0 = 8.2
    box("bldg", (x0 + d / 2, y + w / 2, h / 2), (d, w - .4, h), rnd.choice(WALL), bw=.05)
    box("cornice", (x0 - .15, y + w / 2, h - .2), (.4, w - .2, .35), CONCRETE, bw=.04)
    # storefront
    box("shopglass", (x0 - .02, y + w / 2, 1.6), (.08, w - 2, 2.4), GLASS, bw=0)
    box("awning", (x0 - .7, y + w / 2, 3.3), (1.5, w - 1.4, .12), SIGN if rnd.random() < .5 else IRON, bw=.02,
        rot=(0, math.radians(-12), 0))
    if rnd.random() < .6:
        box("signboard", (x0 - .1, y + w / 2, 4.3), (.12, w * .6, .8), SIGN, bw=.02)
    # upper windows
    floors = int((h - 5) // 3)
    cols = int(w // 2.4)
    for f in range(floors):
        for c in range(cols):
            wy = y + .9 + c * (w - 1.4) / max(1, cols - 1) if cols > 1 else y + w / 2
            m = LIT if rnd.random() < .04 else GLASS
            box("win", (x0 - .03, wy, 5.6 + f * 3), (.1, 1.1, 1.6), m, bw=0)
            box("sill", (x0 - .1, wy, 4.75 + f * 3), (.2, 1.3, .1), CONCRETE, bw=.01)
    y += w

# a couple of distant blocks on the left, past the fence and the empty lot
for k in range(6):
    yy, w, h = 70 + k * 14, rnd.uniform(10, 14), rnd.uniform(8, 18)
    box("far", (-22, yy, h / 2), (12, w, h), rnd.choice(WALL), bw=.05)

# ------------------------------------------------------------------ chain-link fence on the left
FX = -7.6
for yy in range(2, 120, 3):
    rod("fpost", (FX, yy, 0), (FX, yy, 2.4), .035, IRON, verts=10)
rod("frail", (FX, 2, 2.4), (FX, 120, 2.4), .025, IRON, verts=10)
fence = sheet("fence", 118, 2.4, FENCE, loc=(FX, 61, 1.2), rot=(math.radians(90), 0, math.radians(90)), cuts=4, thick=0)
# the empty lot behind it
box("lot", (-30, 60, -.02), (44, 160, .04), grime_mat("dirt", "#26211b", "#3a3229", scale=12, rough=.95), bw=0)

# ------------------------------------------------------------------ utility poles and sagging wires (left)
poles = []
for k, yy in enumerate(range(30, 160, 22)):
    px = -5.2
    top = 9.5
    rod("upole", (px, yy, 0), (px + rnd.uniform(-.08, .08), yy, top), .14, WOOD, verts=12)
    box("crossarm", (px, yy, top - .6), (2.6, .14, .14), WOOD, bw=.01)
    for ix in (-1.1, -.4, .4, 1.1):
        cyl("insul", (px + ix, yy, top - .45), .05, .18, mat("ceramic", "#8d877c", rough=.3), bw=.01)
    poles.append((px, yy, top - .35))
for (x0, y0, z0), (x1, y1, z1) in zip(poles, poles[1:]):
    for ix in (-1.1, -.4, .4, 1.1):
        sag = 1.1
        tube("wire", [(x0 + ix, y0, z0), (x0 + ix, (y0 + y1) / 2, (z0 + z1) / 2 - sag), (x1 + ix, y1, z1)], .012, WIRE, res=2)
# a wire that crosses the street toward the buildings
tube("drop", [(poles[0][0] + 1.1, poles[0][1], poles[0][2]), (2, poles[0][1] + 6, 6.8), (8.2, poles[0][1] + 10, 7.5)], .012, WIRE, res=2)

# ------------------------------------------------------------------ street lamps on the right, lit
for k, yy in enumerate(range(8, 130, 17)):
    lx = 4.7
    rod("lpost", (lx, yy, 0), (lx, yy, 5.6), .08, IRON, verts=12)
    tube("larm", [(lx, yy, 5.5), (lx - .5, yy, 6.0), (lx - 1.4, yy, 6.0)], .05, IRON)
    box("lhead", (lx - 1.5, yy, 5.92), (.7, .32, .16), IRON, bw=.03)
    box("lglass", (lx - 1.5, yy, 5.82), (.55, .24, .04), LAMPGLASS, bw=0)
    if k != 2:  # one of them is out
        light("lamp", "SPOT", (lx - 1.5, yy, 5.75), 900, (1, .74, .48), size=.15, target=(lx - 1.6, yy, 0), spot=110, blend=.8)

# a road sign, its back to us, near the curb
rod("signpost", (3.9, 9, 0), (3.9, 9, 2.6), .04, IRON, verts=10)
box("signplate", (3.9, 9.03, 2.45), (.75, .04, .55), mat("signback", "#5d5b56", rough=.5, metal=.7), bw=.01)

# ------------------------------------------------------------------ light, fog, camera
world("#6b675f", strength=.9)
fog_box((0, 60, 12), (120, 170, 24.5), density=.05, glow=.27, anisotropy=.4)
light("sky", "SUN", (0, -30, 40), 1.8, (.82, .85, .92), size=30, target=(0, 40, 0))

camera((-1.2, -6, 1.75), (2.2, 40, 4.2), lens=26, fstop=8)
render("header", 1200, 520, samples=320, exposure=.2)
