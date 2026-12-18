"""S15 V2「工程化外泌体递送 GeneX-siRNA」11 s / 330 f — Blender 直出成片帧。
  f1–100   工程化外泌体（表面金色靶向肽，腔内 siRNA 短双链）在组织间隙中漂向肾脏细胞
  f90–170  外泌体与细胞膜接触并内化，siRNA 释放进入胞质
  f160–245 siRNA 装载入 RISC（蓝色复合物），识别 GeneX mRNA（金色长链）并切割 → mRNA 断裂、降解（RNA 干扰 · 机制示意）
  f235–330 镜头后拉，团队动物实验图（小鼠活体成像、组织检测）在三维空间中浮现，“临床前研究”
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from v2common import *
import exosome
END = 330; sc = scene(END); rnd = random.Random(15)
OUT = os.path.join(V2, "blender/render/S15/final")
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)

coll = exosome.build(seed=31, cargo="sirna", ligand=True)
# 细胞膜（大片，朝 -Y），膜后为胞质
memb = bpy.data.meshes.new("memb"); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=140, y_segments=140, size=8)
for v in bm.verts:
    x, z = v.co.x, v.co.y; v.co = Vector((x, (x * x + z * z) / 40 + .05 * math.sin(x * 2.1) * math.cos(z * 1.7), z))
bm.to_mesh(memb); bm.free()
for p in memb.polygons: p.use_smooth = True
mo = bpy.data.objects.new("CellMembrane", memb); sc.collection.objects.link(mo); mo.location = (0, 2.0, 0)
mm = principled("Membrane", (.05, .18, .28), rough=.35, coat=.3, rim_col=CYAN, rim=.9, alpha=.3, alpha_rim=.3); memb.materials.append(mm)
# 内吞：膜上凹陷发光环
bpy.ops.mesh.primitive_torus_add(major_radius=.34, minor_radius=.008, location=(0, 1.98, 0), rotation=(math.radians(90), 0, 0)); pit = bpy.context.object
pit.data.materials.append(emit("Pit", ICE, 2.0, [(1, 0), (95, 0), (112, 1), (160, .3), (180, 0)]))

# 主角外泌体 + 若干陪衬
HERO = exosome.instance(sc, coll, "HeroExo", (0, -2.4, .25), .3, (.3, .2, .1))
for f, p, s in ((1, (-.5, -3.2, .5), .3), (90, (0, 1.55, 0), .3), (120, (0, 2.1, 0), .3), (140, (0, 2.4, 0), .0001)):
    HERO.location = p; HERO.keyframe_insert("location", frame=f); HERO.scale = (s,) * 3; HERO.keyframe_insert("scale", frame=f)
for i in range(12):
    p = Vector((rnd.uniform(-3.5, 3.5), rnd.uniform(-3.5, 1.2), rnd.uniform(-2, 2)))
    e = exosome.instance(sc, coll, f"Exo{i}", p, rnd.uniform(.16, .26), (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6)))
    e.keyframe_insert("location", frame=1); e.location = p + Vector((rnd.uniform(-.3, .3), rnd.uniform(.2, .8), rnd.uniform(-.2, .2))); e.keyframe_insert("location", frame=END)

# 胞质：释放的 siRNA → RISC → 切割 GeneX mRNA
si_m = emit("siFree", GOLD, 5.0); risc_m = principled("RISC", (.08, .3, .55), rough=.4, sss=.3, rim_col=ICE, rim=1.2)
MR = Vector((0, 3.4, .05))
# mRNA：两半，切割后分离
mr_m = emit("mRNA", (1.0, .62, .3), 3.0)
halves = []
for side in (-1, 1):
    pts = [MR + Vector((side * (.02 + t * .045), 0, .05 * math.sin(t * .7) + .03 * math.cos(t * 1.3))) for t in range(34)]
    cu = bpy.data.curves.new(f"mrna{side}", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .014; cu.bevel_resolution = 2
    sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1); sp.use_endpoint_u = True; sp.order_u = 4
    for i, q in enumerate(pts): sp.points[i].co = (*q, 1)
    o = bpy.data.objects.new(f"mRNA{side}", cu); sc.collection.objects.link(o); cu.materials.append(mr_m)
    o.keyframe_insert("location", frame=222); o.location = (side * .35, .05, -.12 * side); o.keyframe_insert("location", frame=290)
    o.keyframe_insert("rotation_euler", frame=222); o.rotation_euler = (0, side * .5, 0); o.keyframe_insert("rotation_euler", frame=290)
    halves.append(o)
for o in halves:   # 降解：缩短
    o.data.bevel_factor_start = 0; o.data.keyframe_insert("bevel_factor_start", frame=250); o.data.bevel_factor_start = .7; o.data.keyframe_insert("bevel_factor_start", frame=END)
cut = emit("Cut", ICE, 3.0, [(1, 0), (214, 0), (219, .45), (238, 0)])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=.06, location=MR); flash = bpy.context.object; flash.data.materials.append(cut)
for f, s in ((1, .2), (214, .2), (240, 1.4)): flash.scale = (s,) * 3; flash.keyframe_insert("scale", frame=f)
mb = bpy.data.metaballs.new("risc"); mb.resolution = .03; mb.render_resolution = .02
for i in range(6):
    e = mb.elements.new(); e.co = (rnd.uniform(-.06, .06), rnd.uniform(-.06, .06), rnd.uniform(-.06, .06)); e.radius = .09
risc = bpy.data.objects.new("RISC", mb); sc.collection.objects.link(risc); mb.materials.append(risc_m)
for f, p in ((1, (0, 2.5, .55)), (150, (0, 2.5, .55)), (205, MR + Vector((0, 0, .1))), (240, MR + Vector((0, -.05, .14))), (END, MR + Vector((.05, -.1, .4)))):
    risc.location = p; risc.keyframe_insert("location", frame=f)
risc.scale = (1e-4,) * 3; risc.keyframe_insert("scale", frame=1); risc.keyframe_insert("scale", frame=148); risc.scale = (1, 1, 1); risc.keyframe_insert("scale", frame=165)
for k in range(9):   # 释放的 siRNA 短链
    c = Vector((rnd.uniform(-.3, .3), 2.45, rnd.uniform(-.3, .3)))
    pts = [Vector((t * .012 - .12, .03 * math.cos(t * .6), .03 * math.sin(t * .6))) for t in range(21)]
    cu = bpy.data.curves.new(f"sif{k}", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .008
    sp = cu.splines.new("NURBS"); sp.points.add(20); sp.use_endpoint_u = True; sp.order_u = 4
    for i, q in enumerate(pts): sp.points[i].co = (*q, 1)
    o = bpy.data.objects.new(f"siF{k}", cu); sc.collection.objects.link(o); cu.materials.append(si_m)
    o.location = (0, 2.4, 0); o.scale = (1e-4,) * 3; o.keyframe_insert("location", frame=1); o.keyframe_insert("scale", frame=1); o.keyframe_insert("scale", frame=136)
    o.scale = (1, 1, 1); o.keyframe_insert("scale", frame=146); o.keyframe_insert("location", frame=140)
    dest = risc.location if k == 0 else c + Vector((0, rnd.uniform(.2, 1.2), 0))
    o.location = (0, 2.5, .55) if k == 0 else c; o.keyframe_insert("location", frame=175)
    o.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6)); o.keyframe_insert("rotation_euler", frame=140)
    o.rotation_euler.z += 2; o.keyframe_insert("rotation_euler", frame=END)
    if k == 0:
        o.parent = None; o.keyframe_insert("location", frame=150)
        o.location = MR + Vector((0, 0, .1)); o.keyframe_insert("location", frame=205); o.location = MR + Vector((.05, -.1, .4)); o.keyframe_insert("location", frame=END)

cam, tgt = camera(sc, 35, fstop=1.6)
labels = [text_panel(sc, "L_exo", "lbl_engexo.png", .12, (.25, -.4, .85), alpha_keys=[(1, 0), (20, 0), (38, 1), (90, 1), (105, 0)]),
          text_panel(sc, "L_rnai", "lbl_rnai.png", .1, MR + Vector((-.75, -.2, .45)), alpha_keys=[(1, 0), (180, 0), (196, 1), (250, 1), (262, 0)])]
for l in labels: face_camera(l, cam)
# 团队动物实验图
FIG = [("fig_image65.jpg", (-2.2, 6.6, 1.8), 2.0), ("fig_image68.jpg", (2.25, 6.6, 1.8), 1.65)]
for i, (f, loc, h) in enumerate(FIG):
    o = photo_panel(sc, f"Fig{i}", f, h, loc, (90, 0, 0), alpha_keys=[(1, 0), (250 + i * 14, 0), (272 + i * 14, 1), (END, 1)], bright=.85, edge=CYAN); face_camera(o, cam)
lab = text_panel(sc, "L_pre", "lbl_preclin.png", .24, (0, 6.2, 3.3), alpha_keys=[(1, 0), (270, 0), (290, 1), (END, 1)]); face_camera(lab, cam)
show_from(halves + [risc, flash], 120)
show_from([mo, pit] + [o for o in sc.objects if o.name.startswith(("Exo", "HeroExo"))], 1, 250)

dust(sc, 300, ((-5, 5), (-5, 8), (-3, 4)), size=(.004, .012), strength=2.2)
area(sc, "key", (-3, -4, 4), (55, 0, -35), 600, 5, (1, .96, .92))
area(sc, "rim", (2, 6, 3), (-60, 0, 170), 700, 6, ICE)
area(sc, "in", (0, 3.0, 1.5), (0, 0, 0), 60, 2, (1, .9, .8))
keys(cam, tgt, [(1, (-1.4, -4.6, .9), (-.4, -2.8, .4), 35, 1.8), (90, (-.6, -.2, .5), (0, 1.6, 0), 38, 1.6), (140, (-.2, 1.2, .45), (0, 2.6, .2), 36, 1.4),
                (200, (-.35, 2.45, .35), MR + Vector((0, 0, .08)), 42, 1.1), (245, (-.3, 2.6, .4), MR + Vector((0, 0, .1)), 44, 1.2),
                (290, (0, -.8, 2.6), Vector((0, 6.4, 2.0)), 32, 4.0), (END, (0, .2, 2.4), Vector((0, 6.4, 2.0)), 32, 5.0)])
comp_glow(sc, glare=.55, size=.55)
render(sc, OUT, (1, 50, 100, 140, 190, 225, 260, 300, 330))
