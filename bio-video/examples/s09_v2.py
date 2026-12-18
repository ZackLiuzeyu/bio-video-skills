"""S09 V2「GeneX：免疫与铁代谢的交点」13 s / 390 f — Blender 直出成片帧。
科学依据：
  · GeneX（蛋白X）为干扰素诱导蛋白，经 N 端两亲螺旋锚定于内质网膜胞质面（亦见于脂滴、线粒体）；
  · 属自由基 SAM 酶超家族，活性中心含 [4Fe-4S] 铁硫簇（Fe、S 交替位于立方烷顶点）——与铁相关的结构基础；
  免疫信号的传递路径为机制示意（画面标注）。
  f1–130   镜头掠过内质网膜，GeneX 分子锚定其上；推近其一，半透明蛋白表面内的 [4Fe-4S] 簇发出金光
  f130–250 金色铁离子微粒汇入铁硫簇；蓝色信号波沿膜传向 STING 二聚体，炎症因子颗粒释放（机制示意）
  f250–390 镜头后拉，团队实验数据图在三维空间中依次浮现
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from v2common import *
END = 390; sc = scene(END); rnd = random.Random(9)
OUT = os.path.join(V2, "blender/render/S09/final")
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)

# ---------- 内质网膜：起伏的大片双层膜 ----------
me = bpy.data.meshes.new("er"); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=160, y_segments=160, size=7)
for v in bm.verts:
    x, y = v.co.x, v.co.y; v.co.z = .18 * math.sin(x * .9 + .4) * math.cos(y * .7) + .07 * math.sin(x * 2.3 + y * 1.7)
bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True
er = bpy.data.objects.new("ER", me); sc.collection.objects.link(er)
sol = er.modifiers.new("bilayer", "SOLIDIFY"); sol.thickness = .09
erm = principled("ERmem", (.025, .09, .15), rough=.45, sss=.3, coat=.2, rim_col=CYAN, rim=.35)
nt = erm.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 160; tc = N.new("ShaderNodeTexCoord"); L.new(tc.outputs["Object"], vo.inputs["Vector"])
bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .55; L.new(vo.outputs["Distance"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
me.materials.append(erm)
def surf_z(x, y): return .18 * math.sin(x * .9 + .4) * math.cos(y * .7) + .07 * math.sin(x * 2.3 + y * 1.7) + .045

# ---------- GeneX（蛋白X）：示意性蛋白表面（metaball 聚合的结构域）+ [4Fe-4S] 立方烷 ----------
def protein(name, loc, scale, col, rim_col, alpha=None, seed=1, n=9):
    r_ = random.Random(seed); mb = bpy.data.metaballs.new(name); mb.resolution = .05; mb.render_resolution = .03
    for i in range(n):
        e = mb.elements.new(); e.co = (r_.uniform(-.28, .28), r_.uniform(-.28, .28), r_.uniform(0, .45)); e.radius = r_.uniform(.2, .3)
    h = mb.elements.new(); h.co = (0, 0, -.12); h.radius = .14; h.type = "CAPSULE"; h.size_x = .18   # N 端两亲螺旋（插入膜）
    o = bpy.data.objects.new(name, mb); sc.collection.objects.link(o); o.location = loc; o.scale = (scale,) * 3
    mb.materials.append(principled("M_" + name, col, rough=.45, sss=.4, coat=.3, rim_col=rim_col, rim=1.0, alpha=alpha, alpha_rim=.3))
    return o
def cubane(parent, size=.06):
    """[4Fe-4S]：Fe 与 S 交替占据立方体 8 个顶点，Fe–S 键沿棱。"""
    fe_m = principled("Fe", (.75, .42, .12), rough=.25, coat=.6, rim_col=GOLD, rim=2.5)
    s_m = principled("S", (.85, .78, .2), rough=.3, coat=.5, rim_col=(1, .9, .4), rim=1.6)
    bond_m = emit("FeS_bond", GOLD, 3.0)
    verts = [Vector(((i >> 0) & 1, (i >> 1) & 1, (i >> 2) & 1)) * 2 - Vector((1, 1, 1)) for i in range(8)]
    objs = []
    for v in verts:
        is_fe = (int(v.x > 0) + int(v.y > 0) + int(v.z > 0)) % 2 == 0
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=size * (.62 if is_fe else .72), location=v * size)
        o = bpy.context.object; o.data.materials.append(fe_m if is_fe else s_m); bpy.ops.object.shade_smooth(); objs.append(o)
    for i, a in enumerate(verts):
        for c in verts[i + 1:]:
            if (a - c).length < 2.01:
                mid = (a + c) / 2 * size; d = (c - a)
                bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=size * .16, depth=size * 2, location=mid)
                o = bpy.context.object; o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); o.data.materials.append(bond_m); objs.append(o)
    hub = bpy.data.objects.new("FeS_hub", None); sc.collection.objects.link(hub)
    for o in objs: o.parent = hub
    hub.parent = parent; return hub

HERO = Vector((0, 0, surf_z(0, 0)))
vip = []
spots = [(0, 0)] + [(rnd.uniform(-4, 4), rnd.uniform(-1.5, 5)) for _ in range(10)]
for i, (x, y) in enumerate(spots):
    hero = i == 0
    p = protein(f"蛋白X{i}", Vector((x, y, surf_z(x, y))), .55 if hero else rnd.uniform(.4, .55), (.10, .35, .55), ICE, alpha=.32 if hero else None, seed=20 + i)
    p.rotation_euler = (0, 0, rnd.uniform(0, 6.28)); vip.append(p)
    if hero:
        hub = cubane(p); hub.location = (0, 0, .42)   # 簇位于蛋白中心（局部坐标）
        hub.keyframe_insert("rotation_euler", frame=1); hub.rotation_euler = (0, 0, math.radians(70)); hub.keyframe_insert("rotation_euler", frame=END)
        glow = bpy.data.objects.new("FeS_glow", None)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=.22, location=(0, 0, .42)); g = bpy.context.object; g.parent = p
        g.data.materials.append(emit("FeS_halo", GOLD, 1.2, [(1, .05), (120, .05), (150, .35), (200, .2), (250, .3), (END, .15)]))
# STING 二聚体（另一种蛋白，示意）
STING = Vector((2.2, 1.6, surf_z(2.2, 1.6)))
st = [protein("STING_a", STING + Vector((-.12, 0, 0)), .42, (.06, .22, .42), CYAN, seed=71, n=6), protein("STING_b", STING + Vector((.12, 0, 0)), .42, (.06, .22, .42), CYAN, seed=72, n=6)]

# ---------- 金色铁离子微粒汇入铁硫簇 ----------
fe_p = emit("Fe_ion", GOLD, 6.0); ion_me = bpy.data.meshes.new("ion"); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1); bm.to_mesh(ion_me); bm.free(); ion_me.materials.append(fe_p)
target = HERO + Vector((0, 0, .42 * .55))
for i in range(60):
    o = bpy.data.objects.new(f"Ion{i}", ion_me); sc.collection.objects.link(o); o.scale = (.012,) * 3
    st0 = target + Vector((rnd.uniform(-3, 3), rnd.uniform(-2, 3), rnd.uniform(.8, 2.4))); f0 = 125 + rnd.randint(0, 70)
    for f in (1, f0):
        o.location = st0; o.keyframe_insert("location", frame=f)
    mid = st0.lerp(target, .6) + Vector((rnd.uniform(-.4, .4), rnd.uniform(-.4, .4), .3))
    o.location = mid; o.keyframe_insert("location", frame=f0 + 30); o.location = target; o.keyframe_insert("location", frame=f0 + 55)
    o.scale = (.012,) * 3; o.keyframe_insert("scale", frame=f0 + 50); o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=f0 + 56)
    o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=1); o.scale = (.012,) * 3; o.keyframe_insert("scale", frame=f0 + 5)

# ---------- 免疫信号波（蓝色环沿膜传向 STING）+ 炎症因子释放（机制示意）----------
for k in range(3):
    bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=.018, location=HERO + Vector((0, 0, .05)))
    w = bpy.context.object; w.name = f"Wave{k}"; f0 = 165 + k * 18
    w.data.materials.append(emit(f"WaveM{k}", CYAN, 2.4, [(1, 0), (f0, 0), (f0 + 6, .9), (f0 + 50, 0)]))
    for f, s in ((1, .05), (f0, .05), (f0 + 50, 3.0)): w.scale = (s, s, 1); w.keyframe_insert("scale", frame=f)
cyt = emit("Cytokine", (1.0, .38, .35), 4.0)
cy_me = bpy.data.meshes.new("cy"); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); bm.to_mesh(cy_me); bm.free(); cy_me.materials.append(cyt)
for i in range(70):
    o = bpy.data.objects.new(f"Cyt{i}", cy_me); sc.collection.objects.link(o); f0 = 205 + rnd.randint(0, 60)
    p0 = STING + Vector((rnd.uniform(-.2, .2), rnd.uniform(-.2, .2), .25)); p1 = p0 + Vector((rnd.uniform(-1.2, 1.2), rnd.uniform(-1.2, 1.2), rnd.uniform(1.2, 2.6)))
    o.location = p0; o.scale = (1e-4,) * 3; o.keyframe_insert("location", frame=f0); o.keyframe_insert("scale", frame=f0); o.keyframe_insert("scale", frame=1)
    o.scale = (rnd.uniform(.01, .018),) * 3; o.keyframe_insert("scale", frame=f0 + 8)
    o.location = p1; o.keyframe_insert("location", frame=min(END, f0 + 110))
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=.06, location=STING + Vector((0, 0, .32)))
h = bpy.context.object; h.name = "StingGlow"; h.data.materials.append(emit("StingHalo", CYAN, 6.0, [(1, 0), (190, 0), (215, 1), (END, .6)]))

# ---------- 三维文字标签 ----------
cam, tgt = camera(sc, 35, fstop=1.4)
labels = [text_panel(sc, "L_rsad2", "lbl_rsad2.png", .16, HERO + Vector((-.95, -.1, .95)), alpha_keys=[(1, 0), (40, 0), (60, 1), (150, 1), (170, 0)]),
          text_panel(sc, "L_fes", "lbl_fes.png", .085, HERO + Vector((-.42, -.35, .66)), alpha_keys=[(1, 0), (110, 0), (128, 1), (200, 1), (218, 0)]),
          text_panel(sc, "L_imm", "lbl_immune.png", .17, STING + Vector((-.6, -.3, 1.35)), alpha_keys=[(1, 0), (200, 0), (220, 1), (285, 1), (300, 0)])]
for l in labels: face_camera(l, cam)

# ---------- 团队实验数据图（后拉时依次浮现）----------
FIG = [("fig_image57.jpg", (-2.5, 4.4, 2.6)), ("fig_image58.jpg", (-.9, 4.8, 3.1)), ("fig_image54.jpg", (.8, 4.8, 3.1)), ("fig_image68.jpg", (2.6, 4.4, 2.6)), ("fig_image53.jpg", (0, 4.2, 1.8))]
for i, (f, loc) in enumerate(FIG):
    o = photo_panel(sc, f"Fig{i}", f, 1.05 if "68" not in f else .95, loc, (90, 0, 0), alpha_keys=[(1, 0), (272 + i * 14, 0), (292 + i * 14, 1), (END, 1)], bright=.85, edge=CYAN)
    face_camera(o, cam)
    o.keyframe_insert("location", frame=272 + i * 14); o.location = Vector(loc) + Vector((0, -.25, .12)); o.keyframe_insert("location", frame=END)
face = text_panel(sc, "L_data", "lbl_data.png", .2, (0, 3.9, 4.15), alpha_keys=[(1, 0), (300, 0), (320, 1), (END, 1)]); face_camera(face, cam)

dust(sc, 300, ((-6, 6), (-4, 7), (-.2, 5)), size=(.004, .012), strength=2.2)
area(sc, "key", (-3, -4, 5), (50, 0, -35), 520, 5, (1, .96, .92))
area(sc, "rim", (2, 6, 3), (-60, 0, 170), 800, 6, ICE)
area(sc, "gold", (1, -1, 1.6), (40, 0, 20), 60, 1, GOLD)

# ---------- 镜头 ----------
H = HERO + Vector((0, 0, .25))
keys(cam, tgt, [(1, (-3.2, -4.2, 1.6), (-.6, 0, .3), 30, 2.4), (70, (-1.0, -2.0, .95), H, 35, 1.6), (130, (-.25, -1.05, .62), H, 42, 1.0),
                (175, (.3, -1.3, .9), H.lerp(STING, .3), 38, 1.3), (235, (.9, -1.9, 1.5), H.lerp(STING, .6), 34, 1.6),
                (300, (0, -3.2, 3.2), Vector((0, 2.6, 1.9)), 30, 3.0), (END, (0, -2.6, 3.3), Vector((0, 4.0, 2.6)), 32, 4.0)])
comp_glow(sc, glare=.55, size=.55)
render(sc, OUT, (1, 60, 130, 165, 200, 240, 300, 350, 390))
