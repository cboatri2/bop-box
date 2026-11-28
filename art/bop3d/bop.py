"""Bop, the Bop Box mascot, as a parametric Blender model (same pipeline as the TopperSwap reel-3d renders:
everything is built from code, rendered in Cycles on a transparent background, every frame a pure function of
its frame number, so any frame can be re-rendered on its own and re-renders are identical).

Bop is drawn in layers that the app stacks on top of each other, so a handful of sprite sheets covers every kid
theme, mood, accessory and holiday hat:

    body/<theme>/<clip>      the blob, arms and feet in the kid's theme color, with a soft ground shadow
    face/<mood>/<clip>       eyes, cheeks and mouth (the body is a holdout, so only what shows is drawn)
    acc/<accessory>/<clip>   headphones, bow, crown, kitty ears (ears come per theme: acc/ears-<theme>)
    hat/<hat>/<clip>         holiday hats (Santa and the beanie cover the headphones; the rest sit with them)

Every layer of a clip is rendered from the same animated rig, so the sheets play in lockstep in the browser.

Run (renders PNG frames; pack.py turns them into the app's sprite sheets):
    blender -b -P art/bop3d/bop.py -- --out /tmp/bop3d/frames --jobs all [--shard 0/2] [--samples 32]
    blender -b -P art/bop3d/bop.py -- --out /tmp/bop3d/frames --jobs body:mint:bop,hat:santa:bop
Preview one finished look as a single picture:
    blender -b -P art/bop3d/bop.py -- --still theme=bubblegum,acc=headphones,hat=santa,mood=happy,clip=bop,frame=4 \
        --res 640x672 --out /tmp/bop3d/still.png

Model space: 1 unit = 10 px of the old SVG mascot (whose body spans x 18..102, y 22..108 on a 120 box).
X right, Z up, Bop faces -Y (toward the camera). The rendered frame covers SVG x -20..140, y -44..124.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Quaternion, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default
OUT = arg("--out", "/tmp/bop3d/frames")
JOBS = arg("--jobs", "")
SHARD = arg("--shard", "0/1")
SAMPLES = int(arg("--samples", "32"))
STILL = arg("--still", "")
RES = [int(v) for v in arg("--res", "320x336").split("x")]
R = math.radians

# ---------------- what gets drawn ----------------
THEMES = {  # accent, accent-deep (src/styles.css)
    "bubblegum": ("#ff6fa8", "#e0447f"),
    "ocean": ("#4aa8ff", "#2a7fd6"),
    "mint": ("#2fc79c", "#1a9e79"),
    "grape": ("#9b7bff", "#7652e6"),
    "sunshine": ("#ffb020", "#e08a00"),
}
MOODS = ["happy", "singing", "wow", "sleepy"]
ACCESSORIES = ["headphones", "bow", "crown", "ears"]
HATS = ["santa", "party", "beanie", "hearts", "shamrock", "bunny", "flower", "sunglasses", "leaf", "witch", "pilgrim"]
HIDES_HEADPHONES = {"santa"}            # the Santa hat is pulled down over Bop's ears, headphones and all
CLIPS = {"idle": (40, 20), "bop": (20, 20), "sleep": (36, 12)}   # frames, fps (bop = two hops a second)
FACES_FOR = {"idle": ["happy", "singing", "wow"], "bop": ["singing", "happy", "wow"], "sleep": ["sleepy"]}

# ---------------- body dimensions ----------------
ZC = 4.0                 # height of the widest point (SVG y 68)
RX, RY = 4.2, 3.6        # half width, half depth
RZT, RZB = 4.6, 4.0      # top half (to SVG y 22) and bottom half (to SVG y 108)
GROUND = -0.45           # under the feet
INK = "#3A2648"

def sv(x, y):
    """SVG mascot coordinates -> model X, Z."""
    return (x - 60) / 10, (108 - y) / 10

def lin(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (a,)

# ---------------- scene ----------------
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
scene = bpy.context.scene

def link(ob):
    scene.collection.objects.link(ob); return ob

def empty(name, loc=(0, 0, 0), parent=None):
    e = link(bpy.data.objects.new(name, None)); e.location = loc
    if parent: attach(e, parent)
    return e

def attach(ob, parent):
    bpy.context.view_layer.update()
    mw = ob.matrix_world.copy()
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()
    ob.matrix_world = mw
    return ob

# ---------------- materials ----------------
MATS = {}
def mat(name, color, rough=0.45, coat=0.0, metal=0.0, sheen=0.0, sss=0.0, alpha=1.0, emit=0.0, bump=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get("Principled BSDF")
    def put(k, v):
        if k in b.inputs: b.inputs[k].default_value = v
    put("Base Color", lin(color) if isinstance(color, str) else color)
    put("Roughness", rough); put("Metallic", metal)
    put("Coat Weight", coat); put("Coat Roughness", 0.06)
    put("Sheen Weight", sheen); put("Sheen Roughness", 0.4)
    put("Subsurface Weight", sss); put("Subsurface Radius", (0.3, 0.12, 0.08)); put("Subsurface Scale", 0.25)
    put("Alpha", alpha)
    if emit:
        put("Emission Color", lin(color) if isinstance(color, str) else color); put("Emission Strength", emit)
    if bump:  # (kind, scale, strength): 'fuzz' for fur and pompoms, 'knit' for ribbed knit
        kind, scale, strength = bump
        tc = nt.nodes.new("ShaderNodeTexCoord")
        if kind == "knit":
            tx = nt.nodes.new("ShaderNodeTexWave"); tx.wave_type = "BANDS"; tx.bands_direction = "X"
            tx.inputs["Scale"].default_value = scale; tx.inputs["Distortion"].default_value = 1.5
        else:
            tx = nt.nodes.new("ShaderNodeTexNoise"); tx.inputs["Scale"].default_value = scale
            tx.inputs["Detail"].default_value = 8
        nt.links.new(tc.outputs["Object"], tx.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength
        nt.links.new(tx.outputs[1 if kind == "knit" else 0], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    MATS[name] = (m, b)
    return m

def set_color(name, hexc):
    MATS[name][1].inputs["Base Color"].default_value = lin(hexc)

M_BODY = mat("body", "#ff6fa8", rough=0.42, coat=0.55, sss=0.12)
M_DEEP = mat("deep", "#e0447f", rough=0.4, coat=0.5)
M_EARS = mat("ears", "#ff6fa8", rough=0.42, coat=0.55, sss=0.12)
M_INK = mat("ink", INK, rough=0.18, coat=1.0)
M_EYE = mat("eye", "#241830", rough=0.08, coat=1.0)
M_SHINE = mat("shine", "#ffffff", emit=1.6)
M_CHEEK = mat("cheek", "#ff5c95", rough=0.6, alpha=0.55)
M_TONGUE = mat("tongue", "#ff7fa8", rough=0.35)
M_WHITE = mat("white", "#fbf8ff", rough=0.32, coat=0.6)
M_PINK = mat("pink", "#ff5c9a", rough=0.38, coat=0.5)
M_PINKSOFT = mat("pinksoft", "#ffb3cf", rough=0.5)
M_GOLD = mat("gold", "#ffc93c", rough=0.22, metal=0.85)
M_MINT = mat("mintgem", "#7de3c3", rough=0.1, coat=1.0)
M_SKY = mat("skygem", "#8cc8ff", rough=0.1, coat=1.0)
M_RED = mat("santa", "#e8344e", rough=0.62, sheen=0.6, bump=("fuzz", 60, 0.08))
M_FUR = mat("fur", "#ffffff", rough=0.9, sheen=1.0, bump=("fuzz", 26, 0.35))
M_YEL = mat("yellow", "#ffc93c", rough=0.4, coat=0.4)
M_TEAL = mat("teal", "#7de3c3", rough=0.7, sheen=0.8, bump=("fuzz", 30, 0.3))
M_PARTY = mat("party", "#ffc93c", rough=0.4, coat=0.4)
M_BLUE = mat("beanie", "#5aa9ff", rough=0.75, sheen=0.6, bump=("knit", 14, 0.5))
M_HEART = mat("heart", "#ff4f8b", rough=0.25, coat=0.8)
M_GREEN = mat("green", "#2fa35a", rough=0.5, coat=0.3)
M_DKGREEN = mat("dkgreen", "#1d6b3b", rough=0.5)
M_ORANGE = mat("orange", "#f08a24", rough=0.45, coat=0.4)
M_BROWN = mat("stem", "#8a5a2b", rough=0.6)
M_PURPLE = mat("witch", "#6a4bb0", rough=0.55, sheen=0.3)
M_AMBER = mat("amber", "#ffb020", rough=0.45)
M_PILGRIM = mat("pilgrim", "#4b3d55", rough=0.55, sheen=0.3)
M_PILBAND = mat("pilband", "#2e2436", rough=0.5)
M_SHADES = mat("shades", "#2b2140", rough=0.05, coat=1.0)

# party-hat stripes: a pink band pattern up the cone
_m, _b = MATS["party"]; _nt = _m.node_tree
_tc = _nt.nodes.new("ShaderNodeTexCoord"); _sep = _nt.nodes.new("ShaderNodeSeparateXYZ")
_nt.links.new(_tc.outputs["Object"], _sep.inputs[0])
_mth = _nt.nodes.new("ShaderNodeMath"); _mth.operation = "MULTIPLY"; _mth.inputs[1].default_value = 1.35
_nt.links.new(_sep.outputs["Z"], _mth.inputs[0])
_fr = _nt.nodes.new("ShaderNodeMath"); _fr.operation = "FRACT"; _nt.links.new(_mth.outputs[0], _fr.inputs[0])
_gt = _nt.nodes.new("ShaderNodeMath"); _gt.operation = "GREATER_THAN"; _gt.inputs[1].default_value = 0.55
_nt.links.new(_fr.outputs[0], _gt.inputs[0])
_mix = _nt.nodes.new("ShaderNodeMix"); _mix.data_type = "RGBA"
_mix.inputs["A"].default_value = lin("#ffc93c"); _mix.inputs["B"].default_value = lin("#ff5c9a")
_nt.links.new(_gt.outputs[0], _mix.inputs["Factor"]); _nt.links.new(_mix.outputs["Result"], _b.inputs["Base Color"])

# outline (a hull around the mesh): its near side is see-through, its far (back-facing) side shows as an ink rim
M_LINE = bpy.data.materials.new("line"); M_LINE.use_nodes = True
_nt = M_LINE.node_tree; _nt.nodes.clear()
_out = _nt.nodes.new("ShaderNodeOutputMaterial"); _geo = _nt.nodes.new("ShaderNodeNewGeometry")
_em = _nt.nodes.new("ShaderNodeEmission"); _em.inputs["Color"].default_value = lin(INK); _em.inputs["Strength"].default_value = 1.0
_tr = _nt.nodes.new("ShaderNodeBsdfTransparent"); _mx = _nt.nodes.new("ShaderNodeMixShader")
_nt.links.new(_geo.outputs["Backfacing"], _mx.inputs["Fac"])
_nt.links.new(_tr.outputs[0], _mx.inputs[1]); _nt.links.new(_em.outputs[0], _mx.inputs[2])
_nt.links.new(_mx.outputs[0], _out.inputs["Surface"])

# ---------------- geometry helpers ----------------
def mesh_obj(name, bm, material, loc=(0, 0, 0), smooth=True):
    me = bpy.data.meshes.new(name); bm.normal_update(); bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    me.materials.append(material)
    ob = link(bpy.data.objects.new(name, me)); ob.location = loc
    return ob

def ellipsoid(name, material, c, r, rot=None, seg=40, cut_below=None):
    """Ellipsoid centred at c (the object origin), radii r, rotated by quaternion rot."""
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(12, seg // 2), radius=1)
    q = rot or Quaternion()
    for v in bm.verts:
        v.co = q @ Vector((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2]))
    if cut_below is not None:
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < cut_below], context="VERTS")
    return mesh_obj(name, bm, material, loc=Vector(c))

def loft(name, material, rings, tip=None, cap_base=False, loc=(0, 0, 0)):
    """Mesh through rings of points (each the same length); optionally closed by a tip point."""
    o = Vector(loc)
    bm = bmesh.new(); vs = [[bm.verts.new(p - o) for p in ring] for ring in rings]
    m = len(rings[0])
    for a, b in zip(vs[:-1], vs[1:]):
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if tip is not None:
        t = bm.verts.new(Vector(tip) - o)
        for i in range(m):
            bm.faces.new((vs[-1][i], vs[-1][(i + 1) % m], t))
    if cap_base:
        bm.faces.new(list(reversed(vs[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, bm, material, loc=o)

def tube(name, material, pts, r, caps=True):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p, v in zip(sp.points, pts): p.co = (v[0], v[1], v[2], 1)
    cu.bevel_depth = r; cu.bevel_resolution = 6; cu.use_fill_caps = False
    cu.materials.append(material)
    ob = link(bpy.data.objects.new(name, cu))
    parts = [ob]
    if caps:
        for i, v in enumerate((pts[0], pts[-1])):
            parts.append(ellipsoid(f"{name}_cap{i}", material, v, (r, r, r), seg=16))
    return parts

def flat_shape(name, material, outline2d, thick, bevel, loc, rot):
    """A flat cookie-cutter shape (heart, leaf) with rounded edges. outline2d is in the shape's own X/Y plane."""
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"
    sp = cu.splines.new("POLY"); sp.points.add(len(outline2d) - 1); sp.use_cyclic_u = True
    for p, (x, y) in zip(sp.points, outline2d): p.co = (x, y, 0, 1)
    cu.extrude = thick; cu.bevel_depth = bevel; cu.bevel_resolution = 5
    cu.materials.append(material)
    ob = link(bpy.data.objects.new(name, cu)); ob.location = loc; ob.rotation_euler = rot
    return ob

def bezier(p0, p1, p2, p3, t):
    u = 1 - t
    return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3

def outline(ob, t=0.11):
    """Ink rim around a mesh object: a copy of its mesh pushed out along the normals (see M_LINE)."""
    if ob.type != "MESH": return None
    bm = bmesh.new()
    if ob.modifiers:   # outline what's rendered (bevels, subdivision, thickness), not the bare cage
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        tmp = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
        bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    else:
        bm.from_mesh(ob.data)
    bm.normal_update()
    for v in bm.verts: v.co += v.normal * t
    me = bpy.data.meshes.new(ob.name + "_line"); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(M_LINE)
    ln = link(bpy.data.objects.new(ob.name + "_line", me))
    ln.parent = ob; ln.matrix_parent_inverse = Matrix.Identity(4)
    # camera only: to light the shell would be a closed box around the body and leave it in the dark
    ln.visible_shadow = ln.visible_diffuse = ln.visible_glossy = ln.visible_transmission = ln.visible_volume_scatter = False
    return ln

# ---------------- rig ----------------
ROOT = empty("ROOT")                 # hops
PIV = empty("PIV", parent=ROOT)      # squash, stretch and lean, from the feet
GROUPS = {}                          # group name -> objects

def add(group, *obs, line=0.0, parent=None):
    for ob in obs:
        if ob is None: continue
        if ob.parent is None: attach(ob, parent or PIV)
        GROUPS.setdefault(group, []).append(ob)
        ln = outline(ob, line) if line else None
        if ln is not None:
            GROUPS[group].append(ln)
    return obs[0] if obs else None

# body: two half-ellipsoids (taller on top), like the old SVG blob
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=72, v_segments=40, radius=1)
for v in bm.verts:
    x, y, z = v.co
    v.co = Vector((x * RX, y * RY, z * (RZT if z > 0 else RZB)))
BODY = mesh_obj("BODY", bm, M_BODY, loc=(0, 0, ZC))
add("body", BODY, line=0.12)

def surface(x, y, lift=0.0, view=(0, -1, 0)):
    """Point on the body's skin at SVG (x, y), seen from the direction `view` (default: from the front);
    returns (point, outward normal)."""
    X, Z = sv(x, y)
    v = Vector(view).normalized()
    o = Vector((X, 0, Z)) + v * 20 - Vector((0, 0, ZC))
    hit, loc, nor, _ = BODY.ray_cast(o, -v)
    if not hit:
        raise RuntimeError(f"no skin at {x},{y}")
    p = loc + Vector((0, 0, ZC))
    return p + nor * lift, nor

def facing(nor, roll=0.0):
    """Rotation that turns an object's -Y (its front) to the given normal, keeping it upright."""
    q = nor.to_track_quat("-Y", "Z")
    return q @ Quaternion((0, 1, 0), roll) if roll else q

# arms (rotate about the shoulder) and feet
ARMS = {}
for side, sx in (("L", -1), ("R", 1)):
    sh = empty(f"SHOULDER_{side}", (sx * 3.75, -0.25, 3.2))
    arm = ellipsoid(f"ARM_{side}", M_BODY, (0, 0, 0), (0.46, 0.44, 1.0), seg=32)
    for v in arm.data.vertices: v.co.z -= 0.78
    arm.location = sh.location
    attach(arm, PIV); ARMS[side] = arm
    add("body", arm, line=0.1)
    sh.parent = None
FEET = {}
for side, sx in (("L", -1), ("R", 1)):
    ft = ellipsoid(f"FOOT_{side}", M_DEEP, (sx * 1.75, -0.95, GROUND + 0.55), (0.98, 1.18, 0.55), seg=32)
    attach(ft, ROOT); FEET[side] = ft
    GROUPS.setdefault("body", []).append(ft); GROUPS["body"].append(outline(ft, 0.1))

# soft shadow under the feet (body layer only): an ink ellipse facing the camera, behind the feet, fading out at
# its edge; it shrinks while Bop is in the air. (A shadow catcher can't work here: the camera sees the ground edge-on.)
bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0.4, GROUND + 0.02), rotation=(R(90), 0, 0))
SHADOW = bpy.context.active_object; SHADOW.name = "SHADOW"; SHADOW.scale = (3.3, 0.62, 1)
M_SHADOW = bpy.data.materials.new("shadow"); M_SHADOW.use_nodes = True
_nt = M_SHADOW.node_tree; _nt.nodes.clear()
_out = _nt.nodes.new("ShaderNodeOutputMaterial"); _tc = _nt.nodes.new("ShaderNodeTexCoord")
_len = _nt.nodes.new("ShaderNodeVectorMath"); _len.operation = "LENGTH"
_nt.links.new(_tc.outputs["Object"], _len.inputs[0])
_fall = _nt.nodes.new("ShaderNodeMapRange"); _fall.inputs["From Min"].default_value = 1.0; _fall.inputs["From Max"].default_value = 0.15
_fall.inputs["To Min"].default_value = 0.0; _fall.inputs["To Max"].default_value = 0.2
_nt.links.new(_len.outputs["Value"], _fall.inputs["Value"])
_em = _nt.nodes.new("ShaderNodeEmission"); _em.inputs["Color"].default_value = lin(INK)
_tr = _nt.nodes.new("ShaderNodeBsdfTransparent"); _mx = _nt.nodes.new("ShaderNodeMixShader")
_nt.links.new(_fall.outputs["Result"], _mx.inputs["Fac"])
_nt.links.new(_tr.outputs[0], _mx.inputs[1]); _nt.links.new(_em.outputs[0], _mx.inputs[2])
_nt.links.new(_mx.outputs[0], _out.inputs["Surface"])
SHADOW.data.materials.append(M_SHADOW)
SHADOW.visible_shadow = SHADOW.visible_diffuse = SHADOW.visible_glossy = SHADOW.visible_transmission = False
CATCHER = SHADOW

# ---------------- faces ----------------
EYES = {}      # mood -> eye objects (blink by squashing them)
MOUTHS = {}    # mood -> mouth pivot (sing by stretching it)

def eye(mood, x, y, big=False):
    rx, rz = (0.72, 0.88) if big else (0.58, 0.72)
    p, n = surface(x, y)
    e = ellipsoid(f"EYE_{mood}_{x}", M_EYE, p - n * 0.1, (rx, 0.34, rz), rot=facing(n), seg=32)
    q = facing(n)
    s1 = ellipsoid(f"SHINE_{mood}_{x}", M_SHINE, p + q @ Vector((0.24, -0.27, 0.3)), (0.2, 0.08, 0.2), rot=q, seg=16)
    s2 = ellipsoid(f"SHINE2_{mood}_{x}", M_SHINE, p + q @ Vector((-0.2, -0.25, -0.3)), (0.09, 0.05, 0.09), rot=q, seg=12)
    add(f"face:{mood}", e)
    attach(s1, e); attach(s2, e)
    GROUPS[f"face:{mood}"] += [s1, s2]
    EYES.setdefault(mood, []).append(e)

def cheeks(mood):
    for x in (36, 84):
        p, n = surface(x, 75)
        add(f"face:{mood}", ellipsoid(f"CHEEK_{mood}_{x}", M_CHEEK, p - n * 0.02, (0.68, 0.08, 0.42), rot=facing(n), seg=24))

def skin_curve(mood, name, pts2d, r=0.17):
    pts = [surface(x, y, lift=0.06)[0] for x, y in pts2d]
    for ob in tube(f"{name}_{mood}", M_INK, pts, r):
        add(f"face:{mood}", ob)

def quad(p0, c, p1, n=14):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1]) for t in (i / n for i in range(n + 1))]

def open_mouth(mood, w, h):
    p, n = surface(60, 79)
    top = p + Vector((0, 0, h))
    piv = empty(f"MOUTH_{mood}", top); attach(piv, PIV)
    q = facing(n)
    m = ellipsoid(f"MOUTHO_{mood}", M_INK, p - n * 0.12, (w, 0.3, h), rot=q, seg=32)
    t = ellipsoid(f"TONGUE_{mood}", M_TONGUE, p + q @ Vector((0, -0.12, -h * 0.5)), (w * 0.62, 0.16, h * 0.38), rot=q, seg=24)
    attach(m, piv); attach(t, piv)
    GROUPS.setdefault(f"face:{mood}", []).extend([m, t])
    MOUTHS[mood] = piv

for mood in MOODS:
    if mood == "sleepy":
        skin_curve(mood, "LID_L", quad((40, 62), (46, 68), (52, 62)))
        skin_curve(mood, "LID_R", quad((68, 62), (74, 68), (80, 62)))
        skin_curve(mood, "MOUTH", quad((55, 79), (60, 82), (65, 79)), r=0.15)
    else:
        eye(mood, 46, 61, big=(mood == "wow")); eye(mood, 74, 61, big=(mood == "wow"))
        if mood == "happy":
            skin_curve(mood, "SMILE", quad((51, 73), (60, 83), (69, 73)))
        elif mood == "singing":
            open_mouth(mood, 0.62, 0.72)
        else:
            open_mouth(mood, 0.55, 0.68)
    cheeks(mood)

# ---------------- accessories ----------------
# headphones: an ink band over the head, white ear cups on the sides
band = []
for i in range(41):
    a = math.pi * i / 40
    band.append(Vector((math.cos(a) * 4.62, 0.15, 4.25 + math.sin(a) * 5.0)))
add("acc:headphones", *tube("PHONE_band", M_INK, band, 0.32, caps=False), line=0)
for side, sx in (("L", -1), ("R", 1)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=1, radius2=1, depth=1)
    for v in bm.verts:
        y, z = v.co.x, v.co.y
        v.co = Vector((v.co.z * 1.0, y * 1.2, z * 1.45))
    cup = mesh_obj(f"PHONE_cup_{side}", bm, M_WHITE, loc=(sx * 4.55, 0.0, 4.05))
    bev = cup.modifiers.new("bevel", "BEVEL"); bev.width = 0.38; bev.segments = 6
    sub = cup.modifiers.new("sub", "SUBSURF"); sub.levels = 2; sub.render_levels = 2
    disc = ellipsoid(f"PHONE_pad_{side}", M_PINK, (sx * 5.08, 0.0, 4.05), (0.12, 0.72, 0.95), seg=24)
    add("acc:headphones", cup, line=0.09); add("acc:headphones", disc)

# bow
bx, bz = 2.5, 7.95
for i, s in enumerate((-1, 1)):
    q = Quaternion((0, 1, 0), R(-22 * s)) @ Quaternion((0, 0, 1), R(-15))
    add("acc:bow", ellipsoid(f"BOW_{i}", M_PINK, (bx + s * 1.05, -0.8, bz + 0.35), (1.08, 0.48, 0.72), rot=q, seg=32), line=0.08)
add("acc:bow", ellipsoid("BOW_knot", M_PINK, (bx, -1.15, bz + 0.3), (0.5, 0.42, 0.48), seg=24), line=0.08)

# crown
rings = []
for k in range(7):
    t = k / 6
    ring = []
    for i in range(80):
        a = 2 * math.pi * i / 80
        spike = max(0.0, math.cos(5 * (a - math.pi / 2))) ** 3     # five points, one at the front
        top = 0.95 + 1.15 * spike
        z = 7.65 + t * top
        r = 2.0 + 0.18 * t
        ring.append(Vector((r * math.cos(a), 0.88 * r * math.sin(a), z)))
    rings.append(ring)
crown = loft("CROWN", M_GOLD, rings)
sol = crown.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.12
add("acc:crown", crown)
for i in range(5):
    a = -math.pi / 2 + 2 * math.pi * i / 5
    add("acc:crown", ellipsoid(f"CROWN_ball_{i}", M_GOLD, (2.18 * math.cos(a), 0.88 * 2.18 * math.sin(a), 9.82), (0.24, 0.24, 0.24), seg=16))
for i, (a, m_) in enumerate(((-math.pi / 2, M_PINK), (-math.pi / 2 - 0.62, M_MINT), (-math.pi / 2 + 0.62, M_SKY))):
    add("acc:crown", ellipsoid(f"CROWN_gem_{i}", m_, (2.12 * math.cos(a), 0.88 * 2.12 * math.sin(a) - 0.05, 8.2),
                               (0.3, 0.14, 0.3), rot=facing(Vector((math.cos(a), math.sin(a), 0))), seg=20))

# kitty ears (theme colored)
for side, sx in (("L", -1), ("R", 1)):
    base_c = Vector((sx * 2.55, 0.0, 7.05)); tip = Vector((sx * 3.55, -0.1, 10.05))
    rings = []
    for k in range(6):
        t = k / 5
        c = base_c.lerp(tip, t); r = 1.25 * (1 - t) + 0.12
        rings.append([c + Vector((r * math.cos(2 * math.pi * i / 32), 0.55 * r * math.sin(2 * math.pi * i / 32), 0)) for i in range(32)])
    add("acc:ears", loft(f"EAR_{side}", M_EARS, rings, tip=tip + Vector((0, 0, 0.05)), loc=base_c), line=0.1)
    inner = []
    for k in range(5):
        t = k / 4
        c = (base_c + Vector((0, -0.62, 0.45))).lerp(tip + Vector((0, -0.4, -0.45)), t); r = 0.68 * (1 - t) + 0.06
        inner.append([c + Vector((r * math.cos(2 * math.pi * i / 24), 0.25 * r * math.sin(2 * math.pi * i / 24), 0)) for i in range(24)])
    add("acc:ears", loft(f"EARIN_{side}", M_PINKSOFT, inner, tip=tip + Vector((0, -0.4, -0.35)), loc=base_c))

# ---------------- hats ----------------
def head_pt(phi, z, out=0.0):
    """Point on the head at height z, around the head at angle phi (0 = Bop's left/screen right, -90 = front)."""
    f = max(0.0, 1 - ((z - ZC) / RZT) ** 2) ** 0.5
    return Vector(((RX * f + out) * math.cos(phi), (RY * f + out) * math.sin(phi), z))

def hat_on_spine(name, material, base, spine, taper, n_rings=28):
    """A soft cone lofted from a loop of points (its rim) along a bezier spine to a point."""
    p0 = spine[0]
    rings = []
    for k in range(n_rings + 1):
        t = k / n_rings
        c = bezier(*spine, t)
        d = (bezier(*spine, min(1, t + 0.01)) - bezier(*spine, max(0, t - 0.01))).normalized()
        q = Vector((0, 0, 1)).rotation_difference(d)
        s = taper(t)
        rings.append([c + q @ ((b - p0) * s) for b in base])
    return loft(name, material, rings, tip=bezier(*spine, 1.0) + (bezier(*spine, 1.0) - bezier(*spine, 0.97)).normalized() * 0.15)

# Santa: a red cap over the whole top of the head, pulled down over the ears (and the headphones), a short floppy
# tip with a pompom on Bop's left, and a fur brim
brim_z = lambda phi: 6.3 - 1.3 * math.cos(phi) ** 2           # lower at the sides, over the ears
CAP = (RX * 1.1, RY * 1.12, RZT * 1.08)
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=72, v_segments=40, radius=1)
for v in bm.verts:
    v.co = Vector((v.co.x * CAP[0], v.co.y * CAP[1], v.co.z * CAP[2]))
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z + ZC < brim_z(math.atan2(v.co.y, v.co.x)) - 0.25], context="VERTS")
cap = mesh_obj("SANTA_cap", bm, M_RED, loc=(0, 0, ZC))
add("hat:santa", cap, line=0.1)
tip_z = 7.9                                                    # where the tip grows out of the cap
f = (1 - ((tip_z - ZC) / CAP[2]) ** 2) ** 0.5
tip_base = [Vector((0.96 * CAP[0] * f * math.cos(2 * math.pi * i / 48), 0.96 * CAP[1] * f * math.sin(2 * math.pi * i / 48), tip_z)) for i in range(48)]
spine = (Vector((0, 0, tip_z)), Vector((0, 0, 9.8)), Vector((2.0, 0, 10.25)), Vector((3.75, -0.45, 8.55)))
add("hat:santa", hat_on_spine("SANTA_tip", M_RED, tip_base, spine, lambda t: (1 - t) ** 1.1 * 0.9 + 0.1), line=0.1)
loop = [head_pt(2 * math.pi * i / 64, brim_z(2 * math.pi * i / 64), out=0.62) for i in range(64)]
add("hat:santa", *tube("SANTA_brim", M_FUR, loop + [loop[0], loop[1]], 0.66, caps=False))
add("hat:santa", ellipsoid("SANTA_pom", M_FUR, spine[3] + Vector((0.1, -0.05, -0.45)), (0.8, 0.8, 0.8), seg=32))

# party hat
q = Quaternion((0, 1, 0), R(12))
pc = Vector((0.6, -0.15, 7.75)); top = pc + q @ Vector((0, 0, 3.9))
rings = [[pc + q @ Vector((1.75 * math.cos(2 * math.pi * i / 48), 1.5 * math.sin(2 * math.pi * i / 48), 0)) for i in range(48)]]
party = loft("PARTY", M_PARTY, rings, tip=top, cap_base=True, loc=pc)
add("hat:party", party, line=0.09)
add("hat:party", ellipsoid("PARTY_pom", M_TEAL, top + q @ Vector((0, 0, 0.35)), (0.6, 0.6, 0.6), seg=24))

# beanie: knit cap over the top of the head, white cuff and pompom
add("hat:beanie", ellipsoid("BEANIE", M_BLUE, (0, 0, ZC), (RX * 1.09, RY * 1.1, RZT * 1.07), seg=64, cut_below=2.3), line=0.1)
cuff = [head_pt(2 * math.pi * i / 64, 6.75, out=0.45) for i in range(64)]
add("hat:beanie", *tube("BEANIE_cuff", M_FUR, cuff + [cuff[0], cuff[1]], 0.55, caps=False))
add("hat:beanie", ellipsoid("BEANIE_pom", M_FUR, (0, 0, ZC + RZT * 1.07 + 0.55), (0.85, 0.85, 0.85), seg=32))

# hearts boppers
def heart_outline(s):
    pts = []
    for i in range(60):
        t = 2 * math.pi * i / 60
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x * s / 16, y * s / 16))
    return pts
for side, sx in (("L", -1), ("R", 1)):
    base = Vector((sx * 1.35, -0.2, 8.15))
    end = Vector((sx * 3.15, -0.35, 11.0))
    pts = [bezier(base, base + Vector((0, 0, 1.4)), end + Vector((-sx * 0.8, 0, -0.9)), end, i / 20) for i in range(21)]
    add("hat:hearts", *tube(f"BOPPER_{side}", M_INK, pts, 0.14))
    hc = end + Vector((0, -0.1, 0.6))      # a puffy heart: two tilted lobes meeting in a point
    for k, lx in enumerate((-1, 1)):
        qh = Quaternion((0, 1, 0), R(lx * 42))
        add("hat:hearts", ellipsoid(f"HEART_{side}_{k}", M_HEART, hc + Vector((lx * 0.34, 0, 0.12)), (0.42, 0.3, 0.82), rot=qh, seg=28), line=0.07)
add("hat:hearts", *tube("BOPPER_band", M_INK, [head_pt(math.pi * i / 30, ZC + RZT * 0.8 * (1 - 0.0), out=0.12) for i in range(31)], 0.16, caps=True))

# shamrock: a little green top hat, tipped
q = Quaternion((0, 1, 0), R(-10)) @ Quaternion((1, 0, 0), R(-4))
hc = Vector((-0.6, 0.0, 8.15))
brim = [[hc + q @ Vector((2.7 * math.cos(2 * math.pi * i / 48), 2.3 * math.sin(2 * math.pi * i / 48), 0)) for i in range(48)]]
brim_ob = loft("SHAM_brim", M_GREEN, brim, tip=hc + q @ Vector((0, 0, 0.05)), cap_base=True, loc=hc)
bs = brim_ob.modifiers.new("thick", "SOLIDIFY"); bs.thickness = 0.22
add("hat:shamrock", brim_ob, line=0.07)
crown_r = [[hc + q @ Vector((r * math.cos(2 * math.pi * i / 48), 0.88 * r * math.sin(2 * math.pi * i / 48), z)) for i in range(48)]
           for r, z in ((1.45, 0.0), (1.42, 1.2), (1.5, 2.6))]
add("hat:shamrock", loft("SHAM_crown", M_GREEN, crown_r, tip=hc + q @ Vector((0, 0, 2.62)), loc=hc), line=0.08)
band_r = [[hc + q @ Vector((r * math.cos(2 * math.pi * i / 48), 0.88 * r * math.sin(2 * math.pi * i / 48), z)) for i in range(48)]
          for r, z in ((1.5, 0.35), (1.5, 0.95))]
add("hat:shamrock", loft("SHAM_band", M_DKGREEN, band_r, loc=hc))
add("hat:shamrock", ellipsoid("SHAM_buckle", M_GOLD, hc + q @ Vector((0, -1.36, 0.65)), (0.42, 0.12, 0.36), rot=q, seg=16))

# bunny ears
for side, sx in (("L", -1), ("R", 1)):
    qq = Quaternion((0, 1, 0), R(sx * 14))
    c = Vector((sx * 1.55, 0.1, 8.25)) + qq @ Vector((0, 0, 1.9))
    add("hat:bunny", ellipsoid(f"BUNNY_{side}", M_WHITE, c, (0.82, 0.42, 2.15), rot=qq, seg=32), line=0.09)
    add("hat:bunny", ellipsoid(f"BUNNYIN_{side}", M_PINKSOFT, c + Vector((0, -0.3, 0.1)), (0.42, 0.14, 1.55), rot=qq, seg=24))

# flower crown: three daisies
for i, (x, y, petal) in enumerate(((36, 33, M_WHITE), (60, 25, M_PINKSOFT), (84, 33, M_WHITE))):
    p, n = surface(x, y, lift=0.55, view=(0, -1, 0.35))
    q = facing(n)
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.3
        add("hat:flower", ellipsoid(f"PETAL_{i}_{k}", petal, p + q @ Vector((0.95 * math.cos(a), -0.1, 0.95 * math.sin(a))),
                                    (0.62, 0.2, 0.5), rot=q @ Quaternion((0, 1, 0), -a), seg=20), line=0.06)
    add("hat:flower", ellipsoid(f"DAISY_{i}", M_YEL, p + q @ Vector((0, -0.3, 0)), (0.52, 0.26, 0.52), rot=q, seg=20), line=0.06)

# sunglasses
for x in (46, 74):
    p, n = surface(x, 60)
    add("hat:sunglasses", ellipsoid(f"LENS_{x}", M_SHADES, p + n * 0.12, (1.12, 0.2, 0.82), rot=facing(n), seg=32), line=0.08)
bp = [surface(x, 57, lift=0.28)[0] for x in (55, 58, 60, 62, 65)]
add("hat:sunglasses", *tube("SHADES_bridge", M_INK, bp, 0.13))
for x, sx in ((35, -1), (85, 1)):
    p0 = surface(x, 58, lift=0.2)[0]
    p1 = surface(19 if sx < 0 else 101, 60, lift=0.1)[0]
    add("hat:sunglasses", *tube(f"SHADES_arm_{x}", M_INK, [p0, p0.lerp(p1, 0.5) + Vector((0, 0.3, 0)), p1 + Vector((0, 0.9, 0))], 0.1))

# leaf
leaf_pts = []
for i in range(41):
    t = i / 40
    w = math.sin(math.pi * t) ** 0.8 * 0.95
    leaf_pts.append((t * 2.9, w))
leaf_pts += [(x, -y) for x, y in reversed(leaf_pts[1:-1])]
add("hat:leaf", flat_shape("LEAF", M_ORANGE, leaf_pts, 0.08, 0.08, Vector((0.25, -0.1, 8.35)), (R(90), R(-38), 0)), line=0.07)
add("hat:leaf", *tube("LEAF_stem", M_BROWN, [Vector((0.1, -0.1, 8.25)), Vector((-0.25, -0.1, 8.75)), Vector((-0.35, -0.1, 9.2))], 0.12))
add("hat:leaf", *tube("LEAF_vein", M_BROWN, [Vector((0.35, -0.32, 8.45)), Vector((1.1, -0.32, 9.0)), Vector((2.35, -0.32, 10.1))], 0.05))

# witch hat
q = Quaternion((0, 1, 0), R(-6))
wc = Vector((0.2, 0.0, 7.75))
brim = [[wc + q @ Vector((3.9 * math.cos(2 * math.pi * i / 64), 3.2 * math.sin(2 * math.pi * i / 64), 0)) for i in range(64)]]
wb = loft("WITCH_brim", M_PURPLE, brim, tip=wc + q @ Vector((0, 0, 0.12)), cap_base=True, loc=wc)
ws = wb.modifiers.new("thick", "SOLIDIFY"); ws.thickness = 0.18
add("hat:witch", wb, line=0.07)
wbase = [wc + q @ Vector((2.15 * math.cos(2 * math.pi * i / 48), 1.85 * math.sin(2 * math.pi * i / 48), 0)) for i in range(48)]
wsp = (wc, wc + q @ Vector((0, 0, 2.6)), wc + q @ Vector((0.2, 0, 4.0)), wc + q @ Vector((1.9, -0.2, 4.6)))
add("hat:witch", hat_on_spine("WITCH", M_PURPLE, wbase, wsp, lambda t: (1 - t) ** 0.9 * 0.95 + 0.05), line=0.08)
band_r = [[wc + q @ Vector((r * math.cos(2 * math.pi * i / 48), 0.86 * r * math.sin(2 * math.pi * i / 48), z)) for i in range(48)]
          for r, z in ((2.08, 0.18), (1.9, 0.72))]
add("hat:witch", loft("WITCH_band", M_AMBER, band_r, loc=wc))

# pilgrim hat
q = Quaternion((0, 1, 0), R(4))
pc = Vector((0.0, 0.0, 7.85))
brim = [[pc + q @ Vector((3.0 * math.cos(2 * math.pi * i / 48), 2.6 * math.sin(2 * math.pi * i / 48), 0)) for i in range(48)]]
pb = loft("PILGRIM_brim", M_PILGRIM, brim, tip=pc + q @ Vector((0, 0, 0.05)), cap_base=True, loc=pc)
ps = pb.modifiers.new("thick", "SOLIDIFY"); ps.thickness = 0.2
add("hat:pilgrim", pb, line=0.07)
crown_r = [[pc + q @ Vector((r * math.cos(2 * math.pi * i / 48), 0.88 * r * math.sin(2 * math.pi * i / 48), z)) for i in range(48)]
           for r, z in ((1.7, 0.0), (1.5, 2.55))]
add("hat:pilgrim", loft("PILGRIM_crown", M_PILGRIM, crown_r, tip=pc + q @ Vector((0, 0, 2.58)), loc=pc), line=0.08)
band_r = [[pc + q @ Vector((r * math.cos(2 * math.pi * i / 48), 0.88 * r * math.sin(2 * math.pi * i / 48), z)) for i in range(48)]
          for r, z in ((1.7, 0.28), (1.63, 0.95))]
add("hat:pilgrim", loft("PILGRIM_band", M_PILBAND, band_r, loc=pc))
bk = [pc + q @ Vector((x, -1.6, z)) for x, z in ((-0.5, 0.3), (0.5, 0.3), (0.5, 1.0), (-0.5, 1.0), (-0.5, 0.3))]
add("hat:pilgrim", *tube("PILGRIM_buckle", M_GOLD, bk, 0.11, caps=False))

# ---------------- lights, camera, render ----------------
def area(name, loc, size, power, color=(1, 1, 1), aim=(0, 0, 4.5)):
    d = bpy.data.lights.new(name, "AREA"); d.shape = "DISK"; d.size = size; d.energy = power; d.color = color
    ob = link(bpy.data.objects.new(name, d)); ob.location = loc
    ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob
area("KEY", (-9, -16, 15), 12, 5200, (1.0, 0.97, 0.94))
area("FILL", (13, -14, 4), 14, 2000, (0.95, 0.96, 1.0))
area("RIM", (6, 12, 13), 8, 3200, (0.92, 0.95, 1.0))
area("UNDER", (0, -12, -6), 10, 500, (1.0, 0.92, 0.96))
world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 0.98, 1, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55

cam_d = bpy.data.cameras.new("CAM"); cam_d.type = "ORTHO"; cam_d.ortho_scale = 16.8
cam = link(bpy.data.objects.new("CAM", cam_d)); scene.camera = cam
cam.location = (0, -60, (108 - 40) / 10); cam.rotation_euler = (R(90), 0, 0)
cam_d.clip_start = 1; cam_d.clip_end = 200

scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"; prefs.get_devices()
    for d in prefs.devices: d.use = True
    scene.cycles.device = "GPU"
except Exception as e:
    print("GPU setup skipped:", e)
scene.cycles.samples = SAMPLES; scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8; scene.cycles.transparent_max_bounces = 24
scene.render.film_transparent = True
scene.render.use_persistent_data = True     # keep the scene on the GPU between frames (only transforms change)
scene.render.resolution_x, scene.render.resolution_y = RES; scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "Standard"
try: scene.render.image_settings.media_type = "IMAGE"
except Exception: pass
scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGBA"

# ---------------- animation: every pose is a function of (clip, frame) ----------------
BASE_SCALE = {ob.name: ob.scale.copy() for ob in bpy.data.objects}

def smooth(t): return t * t * (3 - 2 * t)

def pose(clip, i, mood):
    n, _fps = CLIPS[clip]
    p = i / n
    hop, sz, roll, pitch = 0.0, 1.0, 0.0, 0.0
    arm = {"L": 32.0, "R": 32.0}
    foot = {"L": 0.0, "R": 0.0}
    blink, mouth = 1.0, 1.0
    if clip == "idle":
        sz = 1 + 0.03 * math.sin(2 * math.pi * p)
        roll = 2.5 * math.sin(2 * math.pi * p + math.pi / 2)
        arm = {"L": 30 + 9 * math.sin(2 * math.pi * p), "R": 30 + 9 * math.sin(2 * math.pi * p + math.pi)}
        if 0.78 <= p <= 0.9:  # one blink a loop
            blink = 1 - 0.88 * math.sin(math.pi * (p - 0.78) / 0.12)
        mouth = 0.62 + 0.42 * abs(math.sin(2 * math.pi * p * 2))
    elif clip == "bop":
        beat = int(p * 2); q = p * 2 - beat
        side = "R" if beat == 0 else "L"
        other = "L" if side == "R" else "R"
        contact = max(0.0, 1 - min(q, 1 - q) / 0.16)
        air = math.sin(math.pi * q)
        hop = 1.05 * air
        sz = 1 - 0.12 * smooth(contact) + 0.05 * air
        roll = (8.5 if side == "L" else -8.5) * air
        arm[side] = 34 + 112 * smooth(air)
        arm[other] = 32 + 14 * air
        foot[side] = 0.32 * air
        mouth = 0.5 + 0.55 * air
    elif clip == "sleep":
        b = math.sin(2 * math.pi * p)
        sz = 1 + 0.04 * b
        roll = -5 + 1.2 * b
        pitch = 3 + 1.5 * b
        arm = {"L": 20 + 3 * b, "R": 20 + 3 * b}
    sx = 1 / math.sqrt(sz)
    ROOT.location = (0, 0, hop)
    SHADOW.scale = (3.3 * (1 - 0.22 * hop), 0.62 * (1 - 0.22 * hop), 1)
    PIV.scale = (sx, sx, sz)
    PIV.rotation_euler = (R(pitch), R(roll), 0)
    ARMS["L"].rotation_euler = (0, R(arm["L"]), 0)
    ARMS["R"].rotation_euler = (0, R(-arm["R"]), 0)
    for s in ("L", "R"):
        FEET[s].location.z = GROUND + 0.55 + foot[s]
    for e in EYES.get(mood, []):
        b0 = BASE_SCALE[e.name]; e.scale = (b0.x, b0.y, b0.z * blink)
    if mood in MOUTHS:
        MOUTHS[mood].scale = (1, 1, mouth if mood == "singing" else 1.0)
    bpy.context.view_layer.update()

# ---------------- layers ----------------
ALL = [ob for g in GROUPS.values() for ob in g]

def theme_colors(theme):
    acc, deep = THEMES[theme]
    set_color("body", acc); set_color("deep", deep); set_color("ears", acc)

def show(visible=(), holdout=(), catcher=False):
    for ob in ALL:
        ob.hide_render = True; ob.is_holdout = False
    for g in visible:
        for ob in GROUPS[g]: ob.hide_render = False
    for g in holdout:
        for ob in GROUPS[g]: ob.hide_render = False; ob.is_holdout = True
    CATCHER.hide_render = not catcher

def layer(kind, variant):
    """Set up one layer; returns the mood whose face animates (for blinks and singing)."""
    if kind == "body":
        theme_colors(variant); show(["body"], catcher=True); return None
    if kind == "face":
        show([f"face:{variant}"], ["body"]); return variant
    if kind == "acc":
        name, _, theme = variant.partition("-")
        if theme: theme_colors(theme)
        show([f"acc:{name}"], ["body"]); return None
    if kind == "hat":
        under = ["body"] + ([] if variant in HIDES_HEADPHONES else ["acc:headphones"])
        show([f"hat:{variant}"], under); return None
    raise ValueError(kind)

def all_jobs():
    jobs = []
    for clip in CLIPS:
        jobs += [f"body:{t}:{clip}" for t in THEMES]
        jobs += [f"face:{m}:{clip}" for m in FACES_FOR[clip]]
        jobs += [f"acc:{a}:{clip}" for a in ACCESSORIES if a != "ears"]
        jobs += [f"acc:ears-{t}:{clip}" for t in THEMES]
        jobs += [f"hat:{h}:{clip}" for h in HATS]
    return jobs

def run_jobs(jobs):
    k, n = (int(v) for v in SHARD.split("/"))
    jobs = jobs[k::n]
    for job in jobs:
        kind, variant, clip = job.split(":")
        d = os.path.join(OUT, kind, variant, clip); os.makedirs(d, exist_ok=True)
        mood = layer(kind, variant)
        frames, _ = CLIPS[clip]
        for i in range(frames):
            path = os.path.join(d, f"{i:03d}.png")
            if os.path.exists(path): continue
            pose(clip, i, mood or "happy")
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
        print("DONE", job, flush=True)

def run_still(spec, path):
    o = dict(kv.split("=") for kv in spec.split(","))
    theme_colors(o.get("theme", "bubblegum"))
    mood = o.get("mood", "happy"); clip = o.get("clip", "idle"); hat = o.get("hat", "")
    acc = o.get("acc", "headphones")
    if hat and acc != "headphones": acc = ""
    if hat in HIDES_HEADPHONES: acc = ""
    groups = ["body", f"face:{mood}"] + ([f"acc:{acc}"] if acc else []) + ([f"hat:{hat}"] if hat else [])
    show(groups, catcher=True)
    pose(clip, int(o.get("frame", "0")), mood)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

if STILL:
    specs = STILL.split(";")
    for k, s in enumerate(specs):
        path = OUT if len(specs) == 1 else OUT.replace(".png", f"_{k}.png")
        run_still(s, path)
elif JOBS:
    run_jobs(all_jobs() if JOBS == "all" else JOBS.split(","))
