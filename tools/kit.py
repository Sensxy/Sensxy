"""Shared Blender helpers for the README scenes (header, letter, items, memos).

Each scene script does `from kit import *`, builds its objects, then calls render().
Run a scene with:   blender -b --factory-startup --python tools/<scene>.py
Set PREVIEW=1 in the environment for a fast half-size, low-sample render.
"""
import math, os
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, "..", "assets", "src"))
FONT_DIR = os.environ.get("FONT_DIR", r"C:\Windows\Fonts")
PREVIEW = os.environ.get("PREVIEW") == "1"

_fonts = {}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _fonts.clear()
    return bpy.context.scene


def col():
    return bpy.context.scene.collection


def font(name="courbd.ttf"):
    if name not in _fonts:
        _fonts[name] = bpy.data.fonts.load(os.path.join(FONT_DIR, name))
    return _fonts[name]


# ------------------------------------------------------------------ colour & materials
def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92 for v in c)


def mat(name, color, rough=.4, metal=0., coat=0., emit=None, emit_strength=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*(srgb(color) if isinstance(color, str) else color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = .08
    if emit:
        b.inputs["Emission Color"].default_value = (*srgb(emit), 1)
        b.inputs["Emission Strength"].default_value = emit_strength
    return m


def noise_tex(nt, scale, detail=8, rough=.6, coords="Object", mapping=None):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if mapping:
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = mapping
        nt.links.new(tc.outputs[coords], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    else:
        nt.links.new(tc.outputs[coords], n.inputs["Vector"])
    return n


def paper_mat(name="paper", light="#ddd3bb", dark="#b9ab8a", scale=6):
    m = grime_mat(name, dark, light, scale=scale, rough=.92, bump=.04, pos0=.35)
    m.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value = .15
    return m


def wood_mat(name="wood", c0="#120a06", c1="#2a170c"):
    m = bpy.data.materials.new(name)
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
    ramp.color_ramp.elements[0].color = (*srgb(c0), 1)
    ramp.color_ramp.elements[1].color = (*srgb(c1), 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .08
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def grime_mat(name, c0, c1, scale=4, rough=.8, bump=.3, pos0=.3, metal=None, mapping=None):
    """Two-colour noise material: plaster, concrete, asphalt, rust, chipped paint."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    tex = noise_tex(nt, scale, mapping=mapping)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb(c0), 1)
    ramp.color_ramp.elements[1].color = (*srgb(c1), 1)
    ramp.color_ramp.elements[0].position = pos0
    nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    if bump:
        bn = nt.nodes.new("ShaderNodeBump")
        bn.inputs["Strength"].default_value = bump
        nt.links.new(tex.outputs["Fac"], bn.inputs["Height"])
        nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
    if metal is not None:
        mr = nt.nodes.new("ShaderNodeMath")
        mr.operation = "LESS_THAN"
        mr.inputs[1].default_value = metal
        nt.links.new(tex.outputs["Fac"], mr.inputs[0])
        nt.links.new(mr.outputs[0], b.inputs["Metallic"])
    return m


def image_mat(name, path, tint=None, rough=.5):
    """A material showing an image file (UV-mapped), optionally pushed toward sepia."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(path)
    out = img.outputs["Color"]
    if tint:
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(out, bw.inputs["Color"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (*srgb(tint[0]), 1)
        ramp.color_ramp.elements[1].color = (*srgb(tint[1]), 1)
        nt.links.new(bw.outputs["Val"], ramp.inputs["Fac"])
        out = ramp.outputs["Color"]
    nt.links.new(out, b.inputs["Base Color"])
    return m


# ------------------------------------------------------------------ geometry
def link(ob, m=None):
    col().objects.link(ob)
    if m:
        ob.data.materials.append(m)
    return ob


def smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def bevel(ob, w=.03, seg=3):
    md = ob.modifiers.new("bevel", "BEVEL")
    md.width, md.segments, md.limit_method = w, seg, "ANGLE"
    return smooth(ob)


def box(name, loc, size, m, bw=.02, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(me)
    ob = link(bpy.data.objects.new(name, me), m)
    ob.location, ob.rotation_euler = loc, rot
    return bevel(ob, bw) if bw else ob


def cyl(name, loc, r, depth, m, rot=(0, 0, 0), verts=48, bw=.01, r2=None, caps=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=depth)
    bm.to_mesh(me)
    ob = link(bpy.data.objects.new(name, me), m)
    ob.location, ob.rotation_euler = loc, rot
    smooth(ob)
    if bw:
        bevel(ob, bw, 2)
    return ob


def torus(name, loc, R, r, m, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    segs, rings = 64, 16
    grid = []
    for i in range(segs):
        a = i / segs * math.tau
        ring = []
        for j in range(rings):
            b = j / rings * math.tau
            ring.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        grid.append(ring)
    for i in range(segs):
        for j in range(rings):
            bm.faces.new((grid[i][j], grid[(i + 1) % segs][j], grid[(i + 1) % segs][(j + 1) % rings], grid[i][(j + 1) % rings]))
    bm.to_mesh(me)
    ob = link(bpy.data.objects.new(name, me), m)
    ob.location, ob.rotation_euler = loc, rot
    return smooth(ob)


def rod(name, a, b, r, m, verts=16):
    a, b = Vector(a), Vector(b)
    d = b - a
    ob = cyl(name, (a + b) / 2, r, d.length, m, verts=verts, bw=0)
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = d.to_track_quat("Z", "Y")
    return ob


def tube(name, pts, r, m, res=6):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution = r, res
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for p, co in zip(sp.bezier_points, pts):
        p.co = co
        p.handle_left_type = p.handle_right_type = "AUTO"
    return link(bpy.data.objects.new(name, cu), m)


def sheet(name, w, h, m, loc=(0, 0, 0), rot=(0, 0, 0), cuts=24, warp=None, thick=.004):
    """A subdivided rectangle in the XY plane, UV-mapped 0..1, with an optional warp(x, y) -> z."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    nx, ny = cuts, max(2, round(cuts * h / w))
    vs = [[bm.verts.new(((i / nx - .5) * w, (j / ny - .5) * h, warp((i / nx - .5) * w, (j / ny - .5) * h) if warp else 0))
           for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            for loop, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                loop[uv].uv = (u / nx, v / ny)
    bm.to_mesh(me)
    ob = link(bpy.data.objects.new(name, me), m)
    ob.location, ob.rotation_euler = loc, rot
    if thick:
        ob.modifiers.new("solid", "SOLIDIFY").thickness = thick
    return smooth(ob)


def label(s, loc, size, rot=(0, 0, 0), m=None, align="CENTER", fnt="courbd.ttf", extrude=0., width=None, spacing=1.):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.font, cu.size, cu.align_x, cu.extrude = s, font(fnt), size, align, extrude
    cu.align_y = "TOP" if width else "CENTER"
    cu.space_line = spacing
    if width:
        cu.text_boxes[0].width = width
    ob = link(bpy.data.objects.new("t", cu), m)
    ob.location, ob.rotation_euler = loc, rot
    return ob


def parent(children, p):
    for c in children:
        c.parent = p
    return p


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    col().objects.link(e)
    e.location, e.rotation_euler = loc, rot
    return e


def fog_box(center, size, density=.03, color="#d6d1c6", glow=.25, anisotropy=.3):
    """A block of fog. glow is how bright the fog reads far away (lit by itself, the way fog looks at dusk)."""
    m = bpy.data.materials.new("fog")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (*srgb(color), 1)
    v.inputs["Density"].default_value = density
    v.inputs["Anisotropy"].default_value = anisotropy
    v.inputs["Emission Color"].default_value = (*srgb(color), 1)
    v.inputs["Emission Strength"].default_value = glow * density
    nt.links.new(v.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    return box("fogbox", center, size, m, bw=0)


# ------------------------------------------------------------------ light, camera, world, render
def light(name, kind, loc, energy, color=(1, 1, 1), size=1., target=(0, 0, 0), spot=55, blend=.6):
    ld = bpy.data.lights.new(name, kind)
    ld.energy, ld.color = energy, color
    if kind == "AREA":
        ld.size = size
    if kind == "SPOT":
        ld.spot_size, ld.spot_blend = math.radians(spot), blend
    if kind in ("SPOT", "POINT"):
        ld.shadow_soft_size = size
    if kind == "SUN":
        ld.angle = math.radians(size)
    ob = link(bpy.data.objects.new(name, ld))
    ob.visible_camera = False
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def camera(loc, target, lens=50, fstop=None, ortho=None, focus=None, shift=(0, 0), rot=None):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.shift_x, cd.shift_y = shift
    if ortho:
        cd.type, cd.ortho_scale = "ORTHO", ortho
    cam = link(bpy.data.objects.new("cam", cd))
    cam.location = loc
    cam.rotation_euler = rot or (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if fstop:
        cd.dof.use_dof, cd.dof.aperture_fstop = True, fstop
        cd.dof.focus_distance = focus or (Vector(target) - Vector(loc)).length
    bpy.context.scene.camera = cam
    return cam


def world(color="#120d0b", strength=.25, fog_density=0., fog_color="#cfcac0", anisotropy=.3):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes["Background"].inputs["Color"].default_value = (*srgb(color), 1)
    nt.nodes["Background"].inputs["Strength"].default_value = strength
    if fog_density:
        v = nt.nodes.new("ShaderNodeVolumePrincipled")
        v.inputs["Color"].default_value = (*srgb(fog_color), 1)
        v.inputs["Density"].default_value = fog_density
        v.inputs["Anisotropy"].default_value = anisotropy
        nt.links.new(v.outputs[0], nt.nodes["World Output"].inputs["Volume"])
    return w


def render(name, w, h, samples=384, look="AgX - Medium High Contrast", exposure=0.):
    scn = bpy.context.scene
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
    scn.cycles.samples = 48 if PREVIEW else samples
    scn.cycles.use_denoising = True
    scn.cycles.volume_step_rate = 4
    scn.render.resolution_x, scn.render.resolution_y = w, h
    scn.render.resolution_percentage = 50 if PREVIEW else 100
    scn.view_settings.view_transform = "AgX"
    scn.view_settings.look = look
    scn.view_settings.exposure = exposure
    scn.render.image_settings.file_format = "PNG"
    os.makedirs(SRC, exist_ok=True)
    scn.render.filepath = os.path.join(SRC, f"{name}_preview.png" if PREVIEW else f"{name}.png")
    if not PREVIEW:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SRC, f"{name}.blend"))
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scn.render.filepath)
