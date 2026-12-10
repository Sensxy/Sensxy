"""The memos: three notes pinned to a stained wall. Writes assets/src/memos.png."""
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

MEMOS = [
    dict(title="Do not open", body="There is cheese in this box. I'll eat almost anything else. Not that.", tilt=-3, art="stamp"),
    dict(title="Two games", body="Disco Elysium and Pathologic 2. Don't ask me to pick one.", tilt=2, art="photos"),
    dict(title="Left arm", body="A sleeve of manga panels, inked one page at a time.", tilt=-1.5, art="panels"),
]

reset()
rnd = random.Random(8)
WALL = grime_mat("plaster", "#2a221d", "#4a3f36", scale=2.2, rough=.95, bump=.5, pos0=.25)
STAIN = grime_mat("damp", "#1a1310", "#2a221d", scale=1.1, rough=.95, bump=.1, pos0=.5)
PAPER = paper_mat("memo", light="#dcd1b5", dark="#b3a281", scale=5)
INK = mat("ink", "#141110", rough=.7)
WASH = mat("wash", "#7d7366", rough=.8)
RED = mat("stamp", "#8a1a12", rough=.8)
PIN = mat("pin", "#7a1610", rough=.25, coat=.6)
STEEL = mat("steel", "#9a958c", rough=.3, metal=1)
PHOTO_BORDER = paper_mat("polaroid", light="#e6e0d0", dark="#cfc6b0", scale=8)
TAPE = mat("tape", "#c9bf9f", rough=.6)
TAPE.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .75

box("wall", (0, .1, 0), (40, .2, 20), WALL, bw=0)


def ink_onto(obj, target, offset=.004):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if obj.type == "FONT":
        bpy.ops.object.convert(target="MESH")
    sw = obj.modifiers.new("wrap", "SHRINKWRAP")
    sw.target, sw.wrap_method, sw.wrap_mode, sw.offset = target, "PROJECT", "ABOVE_SURFACE", offset
    sw.use_project_z, sw.use_negative_direction = True, True
    return obj


MW, MH = 3.6, 5.4
for i, m in enumerate(MEMOS):
    cx = (i - 1) * 4.05
    # built flat facing +Z, then stood up against the wall (+Z ends up facing the camera)
    root = empty("memo", (cx, -.012, .05), (math.radians(90), math.radians(m["tilt"]), 0))

    def curl(x, y, s=i):
        return .03 * (x / MW) ** 2 + .25 * max(0, -(y / MH) - .3) ** 2 * (1 + (s % 2)) + .02 * max(0, x / MW) * max(0, -y / MH)
    paper = sheet("paper", MW, MH, PAPER, cuts=40, warp=curl, thick=.006)
    paper.parent = root
    bpy.context.view_layer.update()
    marks = [label(m["title"], (-MW / 2 + .3, MH / 2 - .62, .1), .6, m=INK, align="LEFT", fnt="GARA.TTF"),
             label(m["body"], (-MW / 2 + .22, MH / 2 - 2.45, .1), .54, m=INK, align="LEFT", fnt="courbd.ttf", width=MW - .45, spacing=1.05)]
    for t in marks:
        t.parent = root
    if m["art"] == "stamp":
        st = empty("stamp", (.05, MH / 2 - 1.55, .1), (0, 0, math.radians(9)))
        st.parent = root
        for (x, y, w, h) in ((0, .32, 2.4, .05), (0, -.32, 2.4, .05), (-1.18, 0, .05, .69), (1.18, 0, .05, .69)):
            b = box("stampline", (x, y, 0), (w, h, .002), RED, bw=0)
            b.parent = st
            marks.append(b)
        t = label("QUARANTINED", (0, 0, 0), .33, m=RED, fnt="GARA.TTF")
        t.parent = st
        marks.append(t)
    elif m["art"] == "panels":
        y = MH / 2 - 1.15
        for r in range(3):
            x = -MW / 2 + .3
            while x < MW / 2 - .5:
                w = min(rnd.choice((.6, .8, 1.0)), MW / 2 - .3 - x)
                for (bx, by, bw_, bh) in ((x + w / 2, y + .17, w - .08, .025), (x + w / 2, y - .17, w - .08, .025),
                                         (x + .04, y, .025, .37), (x + w - .04, y, .025, .37)):
                    b = box("panel", (bx, by, .1), (bw_, bh, .002), INK, bw=0)
                    b.parent = root
                    marks.append(b)
                if rnd.random() < .35:
                    f = box("fill", (x + w / 2, y, .1), (w - .14, .3, .002), WASH, bw=0)
                    f.parent = root
                    marks.append(f)
                x += w
            y -= .42
    for t in marks:
        ink_onto(t, paper)
    # push pin
    pin = empty("pin", (cx + rnd.uniform(-.1, .1), -.02, MH / 2 - .1 + .05))
    cyl("pinhead", (0, -.12, 0), .11, .1, PIN, rot=(math.radians(90), 0, 0), bw=.03).parent = pin
    cyl("pinbody", (0, -.05, 0), .06, .08, PIN, rot=(math.radians(90), 0, 0), bw=.01, r2=.04).parent = pin
    rod("needle", (0, 0, 0), (0, .08, 0), .01, STEEL).parent = pin

    if m["art"] == "photos":
        for k, (img, dx, dz, ang) in enumerate((("disco-elysium.png", -.78, .05 + MH / 2 - 1.4, 6), ("pathologic-2.png", .78, .05 + MH / 2 - 1.55, -5))):
            ph = empty("photo", (cx + dx, -.07 - k * .015, dz), (math.radians(90), math.radians(ang), 0))
            sheet("frame", 1.55, 1.0, PHOTO_BORDER, loc=(0, -.08, 0), cuts=4, thick=.008).parent = ph
            pic = sheet("pic", 1.4, .64, image_mat(f"img{k}", os.path.join(SRC, img), tint=("#1a120d", "#d9c9a6"), rough=.4),
                        loc=(0, .02, .003), cuts=2, thick=0)
            pic.parent = ph
            box("tape", (0, .5, .006), (.5, .16, .002), TAPE, bw=0, rot=(0, 0, math.radians(8))).parent = ph

world("#0c0807", strength=.1)
light("bulb", "AREA", (-1.0, -5.0, 6.5), 1500, (1, .78, .55), size=3, target=(0, 0, 0))
light("bulb2", "SPOT", (-.5, -6, 4), 2500, (1, .8, .6), size=.5, target=(0, 0, .3), spot=100, blend=1)
light("fill", "AREA", (5, -6, -1), 60, (.6, .65, .75), size=5, target=(0, 0, 0))
camera((0, -18, .3), (0, 0, .1), lens=50, fstop=11)
render("memos", 1500, 875, samples=320)
