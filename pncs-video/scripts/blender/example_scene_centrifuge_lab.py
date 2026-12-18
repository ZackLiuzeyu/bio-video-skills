"""S11 V2「从样本到指标」12 s / 360 f — Blender 直出成片帧。
流程与项目方法一致：血浆/尿液样本 → 超速离心富集外泌体 → 裂解提取 RNA → qPCR 定量 GeneX → 可分析指标。
  f1–110   固定角转子高速旋转（运动模糊），离心管发出冰蓝光
  f100–200 推近管底：外泌体沉淀（集合实例）
  f190–280 外泌体裂解，RNA 释放，其中一条（GeneX mRNA，金色）被高亮
  f270–360 金色扩增曲线（S 形）在三维网格上绘出，越过阈值线 → “可分析的指标”
用法：Blender -b --factory-startup --python s11_v2.py -- [--test] [--res 1920x1080]
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from v2common import *
import exosome
END = 360; sc = scene(END); rnd = random.Random(13)
sc.render.use_motion_blur = True
OUT = os.path.join(V2, "blender/render/S11/final")
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)

# ---------- 转子 + 离心管 ----------
ROT = bpy.data.objects.new("Rotor", None); sc.collection.objects.link(ROT)
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.6, depth=.7, location=(0, 0, 0)); body = bpy.context.object
bev = body.modifiers.new("b", "BEVEL"); bev.width = .08; bev.segments = 4
body.data.materials.append(principled("RotorMetal", (.16, .2, .25), rough=.18, coat=.6, rim_col=CYAN, rim=.9)); body.parent = ROT
bpy.ops.object.shade_smooth()
tube_glass = principled("Tube", (.6, .8, .9), rough=.08, coat=.8, rim_col=ICE, rim=1.4, alpha=.18, alpha_rim=.5)
plasma = principled("Plasma", (.75, .55, .18), rough=.2, sss=.5, rim_col=GOLD, rim=.6, alpha=.75)
TUBES = []
for i in range(6):
    a = i * math.pi / 3; c = Vector((math.cos(a) * 1.26, math.sin(a) * 1.26, .2))
    t = bpy.data.objects.new(f"TubeHub{i}", None); sc.collection.objects.link(t); t.parent = ROT; t.location = c
    t.rotation_euler = (0, math.radians(-28), a); t.rotation_mode = "XYZ"
    t.rotation_euler = Vector((0, 0, a)).copy(); t.rotation_euler.rotate_axis("Y", math.radians(-28)) if False else None
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=.16, depth=1.4, location=(0, 0, .2)); g = bpy.context.object; g.parent = t; g.data.materials.append(tube_glass)
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=.145, depth=.8, location=(0, 0, -.05)); p = bpy.context.object; p.parent = t; p.data.materials.append(plasma)
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=.19, depth=.12, location=(0, 0, .95)); cp = bpy.context.object; cp.parent = t
    cp.data.materials.append(principled("Cap", (.1, .3, .45), rough=.3, rim_col=CYAN, rim=.8)); bpy.ops.object.shade_smooth()
    t.rotation_euler = (math.radians(28) * math.sin(a + math.pi / 2) * 0, 0, 0)
    t.rotation_mode = "XYZ"; t.rotation_euler = (0, math.radians(-22), a)   # 先在管自身坐标里向内倾（管底朝外），再绕转轴分布 → 六支管呈放射状
    TUBES.append(t)
# 旋转：加速 → 高速 → 减速（线性插值的大角度关键帧）
spin = [(1, 0), (40, .9), (85, 3.6), (110, 4.8)]
for f, turns in spin:
    ROT.rotation_euler = (0, 0, turns * 2 * math.pi); ROT.keyframe_insert("rotation_euler", frame=f)
ROT.rotation_euler = (0, 0, 4.8 * 2 * math.pi + .3); ROT.keyframe_insert("rotation_euler", frame=END)
spin_light = bpy.data.objects.new("SpinGlow", None)
bpy.ops.mesh.primitive_torus_add(major_radius=1.15, minor_radius=.02, location=(0, 0, .38)); ring = bpy.context.object
ring.data.materials.append(emit("SpinRing", ICE, 5.0, [(1, 0), (30, .2), (80, 1), (110, .2), (140, 0)]))
show_from([body, ring] + [c for t in TUBES for c in t.children] , 1, 150)

# ---------- 管底外泌体沉淀（独立场景位置：x=12）----------
coll = exosome.build(seed=21)
PEL = Vector((12, 0, 0))

exos = []
for i in range(46):
    d = Vector((rnd.uniform(-1.1, 1.1), rnd.uniform(-1.1, 1.1), 0)); d.z = rnd.uniform(-.25, .1) + .12 * (1.2 - d.length)
    if d.length > 1.2: d = d.normalized() * 1.2
    e = exosome.instance(sc, coll, f"Pel{i:02d}", PEL + d, rnd.uniform(.13, .18), (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6)))
    top = PEL + d + Vector((rnd.uniform(-.3, .3), rnd.uniform(-.3, .3), rnd.uniform(1.6, 3.2)))
    e.location = top; e.keyframe_insert("location", frame=100); e.location = PEL + d; e.keyframe_insert("location", frame=165 + rnd.randint(0, 20))
    exos.append(e)
HERO = exos[0]; HERO.location = PEL + Vector((0, -.6, .35)); HERO.keyframe_insert("location", frame=190); HERO.scale = (.2,) * 3
# 裂解：主角外泌体放大后外壳淡出，RNA 释放；GeneX mRNA 金色高亮
burst = emit("Burst", ICE, 3.0, [(1, 0), (226, 0), (231, .35), (256, 0)])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=.3, location=HERO.location); bb = bpy.context.object; bb.data.materials.append(burst)
for f, s in ((1, .1), (226, .1), (256, 1.3)): bb.scale = (s,) * 3; bb.keyframe_insert("scale", frame=f)
HERO.keyframe_insert("scale", frame=226); HERO.scale = (1e-4,) * 3; HERO.keyframe_insert("scale", frame=236)
rna_m = emit("RNAfree", (1.0, .55, .35), 2.2); gold_m = emit("GeneXmRNA", GOLD, 6.0)
for k in range(14):
    pts = []; p = HERO.location.copy(); d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-.3, 1))).normalized()
    for j in range(30):
        d = (d + Vector((rnd.uniform(-.6, .6), rnd.uniform(-.6, .6), rnd.uniform(-.6, .6)))).normalized(); p = p + d * .016; pts.append(p.copy())
    cu = bpy.data.curves.new(f"frna{k}", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .005 if k else .014; cu.bevel_resolution = 2
    sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1); sp.use_endpoint_u = True; sp.order_u = 4
    for i, q in enumerate(pts): sp.points[i].co = (*q, 1)
    o = bpy.data.objects.new(f"frna{k}", cu); sc.collection.objects.link(o); cu.materials.append(gold_m if k == 0 else rna_m)
    cu.bevel_factor_end = 0; cu.keyframe_insert("bevel_factor_end", frame=230); cu.bevel_factor_end = 1; cu.keyframe_insert("bevel_factor_end", frame=262 + rnd.randint(0, 10))
    o.scale = (1, 1, 1); o.keyframe_insert("scale", frame=262)
lab_rna = text_panel(sc, "L_rna", "lbl_mrna.png", .09, HERO.location + Vector((.3, -.25, .45)), alpha_keys=[(1, 0), (248, 0), (262, 1), (290, 1), (300, 0)])

# ---------- qPCR 扩增曲线（x=24）----------
Q = Vector((24, 0, 0))
grid_m = emit("Grid", CYAN, .6)
for i in range(11):
    for horiz in (True, False):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=.006, depth=4 if horiz else 2.4,
            location=Q + (Vector((0, 0, -1.2 + i * .24)) if horiz else Vector((-2 + i * .4, 0, 0))), rotation=(0, math.radians(90), 0) if horiz else (0, 0, 0))
        bpy.context.object.data.materials.append(grid_m)
def sig(x): return 1 / (1 + math.exp(-(x - .55) * 14))
pts = [Q + Vector((-2 + 4 * i / 80, -.02, -1.2 + 2.2 * sig(i / 80))) for i in range(81)]
cu = bpy.data.curves.new("amp", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .025; cu.bevel_resolution = 3
sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
for i, q in enumerate(pts): sp.points[i].co = (*q, 1)
amp = bpy.data.objects.new("AmpCurve", cu); sc.collection.objects.link(amp); cu.materials.append(emit("Amp", GOLD, 5.0))
cu.bevel_factor_end = 0; cu.keyframe_insert("bevel_factor_end", frame=285); cu.bevel_factor_end = 1; cu.keyframe_insert("bevel_factor_end", frame=345)
bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=.01, depth=4, location=Q + Vector((0, -.02, -.55)), rotation=(0, math.radians(90), 0))
bpy.context.object.data.materials.append(emit("Thr", ICE, 3.0, [(1, 0), (290, 0), (305, .9), (END, .9)]))
lab_q = text_panel(sc, "L_q", "lbl_qpcr.png", .2, Q + Vector((-1.9, -.1, .95)), alpha_keys=[(1, 0), (295, 0), (312, 1), (END, 1)], rot=(90, 0, 0))
lab_t = text_panel(sc, "L_t", "lbl_rotor.png", .2, (0, -1.2, 1.9), alpha_keys=[(1, 0), (25, 0), (45, 1), (100, 1), (118, 0)])
lab_p = text_panel(sc, "L_p", "lbl_pellet.png", .16, PEL + Vector((-1.2, -1.2, 1.25)), alpha_keys=[(1, 0), (165, 0), (182, 1), (220, 1), (232, 0)])

dust(sc, 360, ((-4, 28), (-4, 4), (-2.5, 3)), size=(.004, .012), strength=2.2)
area(sc, "key", (-3, -4, 5), (50, 0, -35), 700, 5, (1, .96, .92))
area(sc, "rim", (2, 4, 3), (-60, 0, 170), 600, 6, ICE)
area(sc, "key2", (9, -4, 4), (50, 0, -20), 600, 5, (1, .96, .92))
area(sc, "key3", (22, -5, 3), (60, 0, 0), 400, 6, (1, .96, .92))

cam, tgt = camera(sc, 35, fstop=2.0)
cam.data.clip_start = .01
H = HERO.location
keys(cam, tgt, [(1, (0, -5.4, 3.6), (0, 0, .2), 35, 4.0), (100, (.5, -4.4, 2.5), (0, 0, .2), 36, 3.0),
                (101, PEL + Vector((0, -4.2, 2.4)), PEL + Vector((0, 0, .3)), 35, 2.2), (170, PEL + Vector((0, -2.6, 1.0)), PEL + Vector((0, 0, .1)), 38, 1.6),
                (215, H + Vector((.15, -1.1, .35)), H, 40, 1.2), (270, H + Vector((.1, -1.0, .3)), H + Vector((0, 0, .05)), 45, 1.4),
                (271, Q + Vector((0, -5.6, .3)), Q + Vector((0, 0, -.05)), 35, 6.0), (END, Q + Vector((.3, -5.0, .25)), Q + Vector((.1, 0, -.05)), 36, 6.0)])
hard_cuts([cam, tgt, cam.data], (100, 270))
comp_glow(sc, glare=.55, size=.55)
render(sc, OUT, (1, 60, 100, 140, 200, 240, 265, 300, 360))
