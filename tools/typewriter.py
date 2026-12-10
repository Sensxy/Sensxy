"""Models and renders the save-room typewriter used in the README footer.

    blender -b --factory-startup --python tools/typewriter.py

Writes assets/src/typewriter.png (the render) and assets/src/typewriter.blend.
Then run tools/build.py to rebuild footer.svg around it.
"""
import math, os
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, "..", "assets", "src"))
FONT = os.environ.get("TYPE_FONT", r"C:\Windows\Fonts\courbd.ttf")
PREVIEW = os.environ.get("TW_PREVIEW") == "1"

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
col = scn.collection


# ------------------------------------------------------------------ materials
def mat(name, color, rough=.4, metal=0., coat=0., spec=.5, sss=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = .08
    return m


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92 for v in c)


ENAMEL = mat("enamel", srgb("#0b0a0a"), rough=.28, coat=.8)
CHROME = mat("chrome", srgb("#d8d4cc"), rough=.12, metal=1)
STEEL = mat("steel", srgb("#8a8680"), rough=.35, metal=1)
RUBBER = mat("rubber", srgb("#111010"), rough=.7)
BAKELITE = mat("bakelite", srgb("#1a1412"), rough=.35, coat=.4)
KEYTOP = mat("keytop", srgb("#d9cfb4"), rough=.25, coat=.6)
LETTER = mat("letter", srgb("#141110"), rough=.5)
RIBBON_RED = mat("ribbon_red", srgb("#6e1510"), rough=.6)
RIBBON_BLK = mat("ribbon_blk", srgb("#141212"), rough=.6)
FELT = mat("felt", srgb("#2a1d16"), rough=.95)
INK = mat("ink", srgb("#1b1715"), rough=.8)


def paper_mat():
    m = bpy.data.materials.new("paper")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = .92
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6
    noise.inputs["Detail"].default_value = 8
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb("#b9ab8a"), 1)
    ramp.color_ramp.elements[1].color = (*srgb("#ddd3bb"), 1)
    ramp.color_ramp.elements[0].position = .35
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Subsurface Weight"].default_value = .15
    return m


def wood_mat():
    m = bpy.data.materials.new("wood")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = .55
    b.inputs["Coat Weight"].default_value = .25
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (.12, 1.6, 1)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 1.2
    wave.inputs["Distortion"].default_value = 3
    wave.inputs["Detail"].default_value = 6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb("#120a06"), 1)
    ramp.color_ramp.elements[1].color = (*srgb("#2a170c"), 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .08
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


PAPER = paper_mat()
WOOD = wood_mat()


# ------------------------------------------------------------------ helpers
def link(ob, m=None):
    col.objects.link(ob)
    if m:
        ob.data.materials.append(m)
    return ob


def bevel(ob, w=.03, seg=3):
    md = ob.modifiers.new("bevel", "BEVEL")
    md.width, md.segments, md.limit_method = w, seg, "ANGLE"
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def box(name, loc, size, m, bw=.02, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(me)
    ob = link(bpy.data.objects.new(name, me), m)
    ob.location, ob.rotation_euler = loc, rot
    return bevel(ob, bw) if bw else ob


def cyl(name, loc, r, depth, m, rot=(0, 0, 0), verts=48, bw=.01):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=depth)
    bm.to_mesh(me)
    ob = link(bpy.data.objects.new(name, me), m)
    ob.location, ob.rotation_euler = loc, rot
    for p in me.polygons:
        p.use_smooth = True
    if bw:
        bevel(ob, bw, 2)
    return ob


def rod(name, a, b, r, m, verts=16):
    a, b = Vector(a), Vector(b)
    d = b - a
    ob = cyl(name, (a + b) / 2, r, d.length, m, verts=verts, bw=0)
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = d.to_track_quat("Z", "Y")
    return ob


def tube(name, pts, r, m):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution = r, 6
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for p, co in zip(sp.bezier_points, pts):
        p.co = co
        p.handle_left_type = p.handle_right_type = "AUTO"
    return link(bpy.data.objects.new(name, cu), m)


FNT = bpy.data.fonts.load(FONT)


def label(s, loc, size, rot, m=LETTER, align="CENTER", extrude=0.):
    cu = bpy.data.curves.new("t_" + s[:8], "FONT")
    cu.body, cu.font, cu.size, cu.align_x, cu.align_y, cu.extrude = s, FNT, size, align, "CENTER", extrude
    ob = link(bpy.data.objects.new("t_" + s[:8], cu), m)
    ob.location, ob.rotation_euler = loc, rot
    return ob


# ------------------------------------------------------------------ body
# side profile (y, z), front of the machine is -y
prof = [(-1.95, 0.0), (-1.95, 0.10), (-1.6, 0.16), (-0.85, 0.30), (-0.55, 0.62), (-0.1, 0.86),
        (0.55, 0.98), (1.25, 0.98), (1.30, 0.6), (1.25, 0.0)]
me = bpy.data.meshes.new("body")
bm = bmesh.new()
W = 1.55
left = [bm.verts.new((-W, y, z)) for y, z in prof]
f = bm.faces.new(left)
ext = bmesh.ops.extrude_face_region(bm, geom=[f])
for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
    v.co.x = W
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me)
body = link(bpy.data.objects.new("body", me), ENAMEL)
bevel(body, .07, 5)

# keyboard well: a dark felt bed between the keys
box("keybed", (0, -1.2, 0.16), (2.9, 1.3, .04), FELT, bw=.01, rot=(math.radians(-8), 0, 0))
# chrome trim across the front and a nameplate on the top deck
box("trim", (0, -1.96, 0.07), (3.0, .02, .05), CHROME, bw=.008)
box("nameplate", (0, -0.36, 0.75), (.7, .02, .1), CHROME, bw=.006, rot=(math.radians(-40), 0, 0))
label("SAVE ROOM", (0, -0.375, 0.752), .07, (math.radians(50), 0, 0), m=ENAMEL)
for sx in (-1, 1):
    for sy in (-1, 1):
        cyl("foot", (sx * 1.35, sy * 1.0 - .4, -.03), .12, .08, RUBBER, bw=.02)

# ------------------------------------------------------------------ keys
ROWS = ["1234567890-", "QWERTYUIOP", "ASDFGHJKL;", "ZXCVBNM,./"]
SP = .265
for r, row in enumerate(reversed(ROWS)):     # r=0 is the front row
    y = -1.72 + r * .24
    z = .36 + r * .12
    x0 = -(len(row) - 1) * SP / 2 + (r - 1.5) * .06
    for i, ch in enumerate(row):
        x = x0 + i * SP
        cyl("key", (x, y, z), .098, .045, KEYTOP, bw=.012, verts=40)
        rim = bpy.data.objects.new("rim", bpy.data.meshes.new("rim"))
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=False, segments=40, radius1=.108, radius2=.108, depth=.06)
        bm.to_mesh(rim.data)
        link(rim, CHROME).location = (x, y, z - .005)
        bevel(rim, .006, 2)
        sol = rim.modifiers.new("solid", "SOLIDIFY")
        sol.thickness = .012
        label(ch, (x, y, z + .024), .1, (0, 0, 0))
        # lever back into the machine
        rod("lever", (x, y, z - .03), (x * .9, -0.55, .2), .011, STEEL, verts=8)
# space bar
box("space", (0, -1.93, .27), (1.7, .09, .045), CHROME, bw=.02)
for sx in (-.75, .75):
    rod("space_arm", (sx, -1.9, .25), (sx, -0.9, .2), .018, STEEL, verts=8)
# shift keys
for sx in (-1.62, 1.62):
    cyl("shift", (sx, -1.72, .36), .098, .045, KEYTOP, bw=.012)
    label("SHIFT"[:1], (sx, -1.72, .384), .09, (0, 0, 0))

# ------------------------------------------------------------------ type basket: a fan of typebars
cx, cy, cz = 0, 0.62, 1.0
for k in range(42):
    a = math.radians(196 + k * (148 / 41))
    r0, r1 = .2, .82
    p0 = Vector((cx + math.cos(a) * r0, cy + math.sin(a) * r0 * .9, cz + .05))
    p1 = Vector((cx + math.cos(a) * r1, cy + math.sin(a) * r1 * .9, cz - .1 - (r1 * .5) * abs(math.sin(a))))
    box("typebar", (p0 + p1) / 2, ((p1 - p0).length, .018, .012), STEEL, bw=0,
        rot=(0, math.atan2(-(p1.z - p0.z), math.hypot(p1.x - p0.x, p1.y - p0.y)), math.atan2(p1.y - p0.y, p1.x - p0.x)))
box("basket_well", (0, 0.35, 0.86), (1.9, .7, .05), FELT, bw=.02, rot=(math.radians(-12), 0, 0))
box("typeguide", (0, 0.66, 1.12), (.16, .03, .12), CHROME, bw=.01)

# ribbon spools
for sx in (-1.05, 1.05):
    cup = cyl("spool_cup", (sx, 0.55, 1.03), .3, .07, CHROME, bw=.015, verts=64)
    cyl("spool_ribbon", (sx, 0.55, 1.07), .24, .03, RIBBON_BLK, bw=.005, verts=64)
    cyl("spool_hub", (sx, 0.55, 1.1), .06, .04, CHROME, bw=.006)
# the ribbon running across to the type guide, two-tone like the real thing
box("ribbon_blk", (0, 0.62, 1.1), (2.1, .012, .045), RIBBON_BLK, bw=0)
box("ribbon_red", (0, 0.62, 1.07), (2.1, .012, .03), RIBBON_RED, bw=0)

# ------------------------------------------------------------------ carriage
PY, PZ, PR = 0.82, 1.32, .2
box("carriage_frame", (0, PY + .05, 1.08), (3.5, .55, .1), CHROME, bw=.02)
cyl("platen", (0, PY, PZ), PR, 3.3, RUBBER, rot=(0, math.radians(90), 0), verts=64, bw=.02)
for sx in (-1, 1):
    cyl("platen_end", (sx * 1.7, PY, PZ), .1, .12, CHROME, rot=(0, math.radians(90), 0), bw=.01)
    knob = cyl("knob", (sx * 1.86, PY, PZ), .15, .16, BAKELITE, rot=(0, math.radians(90), 0), verts=24, bw=.02)
    for k in range(24):  # knurling
        a = k / 24 * math.tau
        box("knurl", (sx * 1.86, PY + math.cos(a) * .15, PZ + math.sin(a) * .15), (.15, .02, .02), BAKELITE, bw=.004, rot=(a, 0, 0))
# paper bail with its little rollers
rod("bail", (-1.6, PY - .2, PZ + .17), (1.6, PY - .2, PZ + .17), .018, CHROME)
for sx in (-.5, .5):
    cyl("bail_roller", (sx, PY - .2, PZ + .17), .045, .1, RUBBER, rot=(0, math.radians(90), 0), bw=.008)
for sx in (-1.6, 1.6):
    rod("bail_arm", (sx, PY - .2, PZ + .17), (sx, PY + .1, PZ - .15), .016, CHROME)
# carriage return lever
tube("return_lever", [(-1.75, PY - .05, PZ + .12), (-2.05, PY - .45, PZ + .32), (-2.25, PY - .95, PZ + .38)], .028, CHROME)
cyl("lever_tip", (-2.25, PY - .98, PZ + .38), .05, .08, CHROME, rot=(math.radians(90), 0, 0), bw=.015)
# margin scale
box("scale", (0, PY - .27, PZ - .1), (2.6, .02, .05), CHROME, bw=.006, rot=(math.radians(-30), 0, 0))

# ------------------------------------------------------------------ paper, curling off the platen
me = bpy.data.meshes.new("paper")
bm = bmesh.new()
PW, PH, rows = 2.2, 1.55, 24
verts = []
for j in range(rows + 1):
    t = j / rows
    if t < .25:   # wrap around the back of the platen
        a = math.radians(-40 + t / .25 * 140)
        y, z = PY - math.cos(a) * (PR + .006), PZ + math.sin(a) * (PR + .006)
    else:
        u = (t - .25) / .75
        y, z = PY + .05 + u * .55 + u * u * .25, PZ + PR + u * PH
    verts.append([bm.verts.new((x, y, z)) for x in (-PW / 2, PW / 2)])
for j in range(rows):
    bm.faces.new((verts[j][0], verts[j][1], verts[j + 1][1], verts[j + 1][0]))
bm.to_mesh(me)
paper = link(bpy.data.objects.new("paper", me), PAPER)
paper.modifiers.new("solid", "SOLIDIFY").thickness = .006
for p in me.polygons:
    p.use_smooth = True
# a few typed lines on the sheet
lines = ["SAVE LOG", "", "Day 1. The fog has not lifted.", "Wrote another pipeline.", "It passed. I don't trust it."]
for i, s in enumerate(lines):
    u = .7 - i * .12
    y, z = PY + .05 + u * .55 + u * u * .25, PZ + PR + u * PH
    ang = math.atan2(PH, .55 + 2 * u * .25)
    label(s, (-PW / 2 + .2, y - .012, z), .11, (ang, 0, 0), m=INK, align="LEFT")

# ------------------------------------------------------------------ the room
desk = box("desk", (0, -.5, -.12), (14, 9, .16), WOOD, bw=.01)
# an ink ribbon tin on the desk
cyl("tin", (2.25, -1.55, .03), .3, .1, STEEL, bw=.02, verts=64)
cyl("tin_lid", (2.25, -1.55, .09), .31, .03, RIBBON_RED, bw=.01, verts=64)
label("INK RIBBON", (2.25, -1.55, .106), .075, (0, 0, math.radians(-10)), m=CHROME)

world = bpy.data.worlds.new("w")
scn.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (*srgb("#120d0b"), 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = .25


def light(name, kind, loc, energy, color, size=1., target=(0, 0, .8)):
    ld = bpy.data.lights.new(name, kind)
    ld.energy, ld.color = energy, color
    if kind == "AREA":
        ld.size = size
    if kind == "SPOT":
        ld.spot_size, ld.spot_blend = math.radians(55), .6
        ld.shadow_soft_size = size
    ob = link(bpy.data.objects.new(name, ld))
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


light("lamp", "SPOT", (-3.2, -2.6, 5.2), 2600, (1, .72, .45), size=.6)
light("fill", "AREA", (4.5, -4, 2.5), 120, (.55, .6, .7), size=4)
light("rim", "AREA", (2.5, 4.5, 3.5), 500, (.8, .82, .9), size=3)

cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 58
cam_d.dof.use_dof = True
cam_d.dof.aperture_fstop = 4
cam = link(bpy.data.objects.new("cam", cam_d))
cam.location = (-5.6, -9.0, 5.0)
tgt = Vector((0.1, -0.15, 1.25))
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_d.dof.focus_distance = (tgt - cam.location).length
scn.camera = cam

# ------------------------------------------------------------------ render
scn.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scn.cycles.device = "GPU"
        break
    except Exception:
        continue
scn.cycles.samples = 64 if PREVIEW else 512
scn.cycles.use_denoising = True
scn.render.resolution_x, scn.render.resolution_y = (1200, 820)
scn.render.resolution_percentage = 50 if PREVIEW else 100
scn.view_settings.view_transform = "AgX"
scn.view_settings.look = "AgX - Medium High Contrast"
scn.render.film_transparent = False
scn.render.image_settings.file_format = "PNG"
os.makedirs(SRC, exist_ok=True)
scn.render.filepath = os.path.join(SRC, "typewriter_preview.png" if PREVIEW else "typewriter.png")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SRC, "typewriter.blend"))
bpy.ops.render.render(write_still=True)
print("RENDERED", scn.render.filepath)
