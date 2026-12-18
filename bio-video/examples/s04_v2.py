"""S04 V2「免疫失衡 × 铁代谢紊乱」机制动画（机制示意，概念比例）。12 s / 360 f，Blender 直接出成片（深蓝背景 + 泛光）。
依据：项目项目材料（第 9–10 页、“疾病组 创新机制探究”）——
  免疫轴：过度活化的树突状细胞（DC）激活 T、B 淋巴细胞 → 自身抗体与炎症因子 → 免疫复合物（IgG、C3）在肾小球沉积；
  铁轴：  铁调素升高、铁外排受阻 → 细胞内铁蓄积 → ROS 升高、脂质过氧化 → 铁死亡 → Ⅰ型干扰素升高，反过来加剧炎症。
  f1–110 DC 与 T/B 细胞（炎症因子释放、DC 内铁颗粒蓄积）  f110–215 抗体生成、结合抗原、沉积于毛细血管壁（补体火花）
  f215–300 肾小管上皮细胞：转铁蛋白进入、铁调素封闭铁外排通道、铁蛋白与铁离子堆积、ROS、膜脂质过氧化与破裂
  f300–360 后拉全景：干扰素粒子流回免疫侧，两轴相互放大；Fusion 叠关键词
用法：Blender -b --factory-startup --python s04_v2.py -- [--test|--preview|--video] [--res 1920x1080]
"""
import bpy, bmesh, os, sys, math, random
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from v2common import *
END = 360; rnd = random.Random(21)
sc = scene(END, samples=32); OUT = os.path.join(V2, "blender/render/S04/final")

def sphere_me(name, sub=4, mat=None):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    if mat: me.materials.append(mat)
    return me
def obj(name, me, loc, s=1.0):
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = loc; o.scale = (s,) * 3 if not isinstance(s, tuple) else s; return o
def bumpy(o, scale=.35, strength=.08, seed=0):
    tx = bpy.data.textures.new(f"tx{o.name}", "CLOUDS"); tx.noise_scale = scale; tx.noise_depth = 2
    m = o.modifiers.new("d", "DISPLACE"); m.texture = tx; m.strength = strength; m.mid_level = .5
def grow(o, f0, s, dur=12):
    o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=1); o.keyframe_insert("scale", frame=f0)
    o.scale = (s,) * 3 if not isinstance(s, tuple) else s; o.keyframe_insert("scale", frame=f0 + dur)
def path_keys(o, pts, f0, f1, step=3):
    P = [Vector(p) for p in pts]
    for f in range(f0, f1 + 1, step):
        t = (f - f0) / max(1, f1 - f0); t = t * t * (3 - 2 * t); x = t * (len(P) - 1); i = min(int(x), len(P) - 2); u = x - i
        o.location = P[i].lerp(P[i + 1], u); o.keyframe_insert("location", frame=f)
def curve_tube(name, pts, radii, mat, res=4):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 1; cu.bevel_resolution = res; cu.use_fill_caps = True
    sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1); sp.use_endpoint_u = True; sp.order_u = min(4, len(pts))
    for i, (p, r) in enumerate(zip(pts, radii)): sp.points[i].co = (*p, 1); sp.points[i].radius = r
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); cu.materials.append(mat); return o
def pulse_emit(m, keys):
    b = m.node_tree.nodes["Principled BSDF"]; lk = b.inputs["Emission Strength"].links
    src = lk[0].from_socket if lk else None; k = keyval(m.node_tree, "P", keys)
    mu = m.node_tree.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"
    if src: m.node_tree.links.new(src, mu.inputs[0])
    else: mu.inputs[0].default_value = 1
    m.node_tree.links.new(k.outputs[0], mu.inputs[1]); m.node_tree.links.new(mu.outputs[0], b.inputs["Emission Strength"])

M_DC = principled("DC", (.05, .2, .32), rough=.45, sss=.4, coat=.3, rim_col=CYAN, rim=3.0); pulse_emit(M_DC, [(1, .8), (30, 1.6), (60, 1.1), (90, 1.7), (120, 1.2), (END, 1.2)])
M_NUC = principled("Nucleus", (.06, .1, .25), rough=.5, rim_col=ICE, rim=1.2)
M_T = principled("Tcell", (.1, .22, .3), rough=.5, sss=.4, coat=.2, rim_col=ICE, rim=2.2)
M_B = principled("Bcell", (.08, .16, .34), rough=.5, sss=.4, coat=.2, rim_col=CYAN, rim=2.4)
M_AB = principled("IgG", (.05, .18, .32), rough=.35, coat=.3, rim_col=CYAN, rim=3.0)
M_DNA = principled("DNAag", (.45, .42, .5), rough=.4, rim_col=ICE, rim=1.5)
M_CYTO = emit("Cytokine", (.95, .6, .25), 5.0)
M_C3 = emit("C3", GOLD, 9.0)
M_VES = principled("Capillary", (.5, .16, .18), rough=.4, sss=.5, coat=.25, rim_col=ICE, rim=.8, alpha=.28, alpha_rim=.5)
M_RBC = principled("RBC", (.42, .03, .03), rough=.45, sss=.6, coat=.15)
M_CELL = principled("TubCell", (.26, .17, .13), rough=.45, sss=.3, coat=.2, rim_col=GOLD, rim=1.6, alpha=.1, alpha_rim=.5)
M_FE = emit("Fe", GOLD, 7.0); M_FER = principled("Ferritin", (.35, .24, .07), rough=.35, coat=.3, rim_col=GOLD, rim=2.5)
M_TF = principled("Transferrin", (.5, .36, .12), rough=.35, rim_col=GOLD, rim=2.0)
M_FPN = principled("Ferroportin", (.12, .35, .4), rough=.35, rim_col=ICE, rim=2.0)
M_HEP = principled("Hepcidin", (.4, .12, .45), rough=.35, rim_col=(.8, .4, .9), rim=2.5)
M_ROS = emit("ROS", (1.0, .18, .1), 9.0)
M_IFN = emit("IFN", ICE, 6.0)
M_FLAKE = principled("Flake", (.5, .14, .1), rough=.4, rim_col=(1, .3, .2), rim=2.0)

# ================= 免疫轴（左） =================
DCP = Vector((-6.3, .6, 0))
dc = obj("DC", sphere_me("dc", 5, M_DC), DCP, .62); bumpy(dc, .3, .12)
obj("DCnuc", sphere_me("dcn", 4, M_NUC), DCP + Vector((.1, .05, .05)), .3)
for i in range(11):   # 树突：细长、逐渐变细、略弯曲
    d = Vector((rnd.uniform(-1, 1), rnd.uniform(-.5, .5), rnd.uniform(-1, 1))).normalized(); L_ = rnd.uniform(1.1, 2.0)
    side = d.cross(Vector((0, 1, 0))).normalized()
    pts = [DCP + d * (.45 + L_ * t) + side * (.15 * math.sin(t * 5 + i)) * t for t in (0, .25, .5, .75, 1)]
    curve_tube(f"Dendrite{i}", pts, [.17, .11, .07, .045, .02], M_DC)
# DC 内铁颗粒逐渐蓄积（GeneX 促进 DC 铁蓄积 —— 项目材料）
fe_me = sphere_me("fe", 2, M_FE)
for i in range(40):
    p = DCP + Vector((rnd.gauss(0, .22), rnd.gauss(0, .16) - .18, rnd.gauss(0, .22)))
    o = obj(f"DCFe{i}", fe_me, p, 1e-4); grow(o, rnd.randint(20, 100), rnd.uniform(.022, .034), 10)
TP, BP = Vector((-4.55, -.35, .75)), Vector((-4.1, .3, -.85))
tcell = obj("Tcell", sphere_me("t", 5, M_T), TP, .42); bumpy(tcell, .12, .05)
bcell = obj("Bcell", sphere_me("b", 5, M_B), BP, .46); bumpy(bcell, .12, .05)
for c, f0 in ((tcell, 45), (bcell, 75)):   # 激活：细胞膨大
    s0 = c.scale[0]; c.keyframe_insert("scale", frame=1); c.keyframe_insert("scale", frame=f0); c.scale = (s0 * 1.18,) * 3; c.keyframe_insert("scale", frame=f0 + 25)
spark = sphere_me("spark", 2, M_C3)   # 免疫突触接触处的信号火花
for i in range(14):
    q = (TP if i < 8 else BP).lerp(DCP, .38) + Vector((rnd.gauss(0, .06), rnd.gauss(0, .06), rnd.gauss(0, .06)))
    o = obj(f"Syn{i}", spark, q, 1e-4); f0 = rnd.randint(35, 85); grow(o, f0, .025, 6); o.keyframe_insert("scale", frame=f0 + 22); o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=f0 + 34)
cyto = sphere_me("cyto", 1, M_CYTO)   # 炎症因子：从 DC 与 T 细胞向外释放
for i in range(150):
    src = DCP if i < 90 else TP; d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
    o = obj(f"Cyto{i}", cyto, src, 1e-4); f0 = rnd.randint(25, 170); o.keyframe_insert("location", frame=f0); grow(o, f0, rnd.uniform(.014, .024), 5)
    o.location = src + d * rnd.uniform(1.6, 3.2) + Vector((.8, 0, 0)); o.keyframe_insert("location", frame=f0 + rnd.randint(70, 110))

# IgG（Y 形：Fc + 两个 Fab）
def igg_me():
    bm = bmesh.new()
    def blob(radii, mtx):
        t = bmesh.new(); bmesh.ops.create_uvsphere(t, u_segments=14, v_segments=8, radius=1)
        bmesh.ops.transform(t, matrix=mtx @ Matrix.Diagonal((*radii, 1)), verts=t.verts[:]); me = bpy.data.meshes.new("_"); t.to_mesh(me); t.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    D = (.105, .105, .16)
    for sd in (-1, 1):
        for z in (-.34, -.62): blob(D, Matrix.Translation((sd * .1, 0, z)))
    for arm in (-1, 1):
        R = Matrix.Rotation(arm * math.radians(58), 4, "Y")
        for d in (.18, .46):
            for sd in (-1, 1): blob(D, R @ Matrix.Translation((sd * .095, 0, d + .02)))
    blob((.06, .06, .08), Matrix.Translation((0, 0, -.12)))
    me = bpy.data.meshes.new("IgG"); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(M_AB); return me
IGG = igg_me()
def dna_me():   # 核抗原（dsDNA 片段）：两股螺旋
    bm = bmesh.new()
    for ph in (0, math.pi):
        pts = [Vector((.09 * math.cos(t * 6.28 * 1.5 + ph), .09 * math.sin(t * 6.28 * 1.5 + ph), -.35 + .7 * t)) for t in [i / 24 for i in range(25)]]
        for a, b in zip(pts, pts[1:]):
            t = bmesh.new(); bmesh.ops.create_cone(t, cap_ends=True, segments=6, radius1=.025, radius2=.025, depth=(b - a).length)
            q = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4(); bmesh.ops.transform(t, matrix=Matrix.Translation((a + b) / 2) @ q, verts=t.verts[:])
            me = bpy.data.meshes.new("_"); t.to_mesh(me); t.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new("dna"); bm.to_mesh(me); bm.free(); me.materials.append(M_DNA); return me
DNA = dna_me()
CAPX = .9                                 # 肾小球毛细血管段（竖直），免疫复合物沉积于其左侧壁
cap = curve_tube("Capillary", [(CAPX, .2, -3.2), (CAPX + .1, .25, -1), (CAPX - .05, .2, 1), (CAPX + .05, .2, 3.2)], [.55] * 4, M_VES, res=8)
rbc_me = sphere_me("rbc", 3, M_RBC)
for i in range(16):
    o = obj(f"RBC{i}", rbc_me, (CAPX, .2, -3.4), (.16, .16, .06)); o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), 0)
    z0 = rnd.uniform(-3.4, 3.4); lat = Vector((rnd.uniform(-.25, .25), rnd.uniform(-.2, .2), 0))
    for f in (1, END):
        z = z0 + (f - 1) * .02; z = (z + 3.4) % 6.8 - 3.4; o.location = Vector((CAPX, .2, z)) + lat; o.keyframe_insert("location", frame=f)
ICS = []
for i in range(14):   # 免疫复合物：抗原 + 3 个抗体，在空中组装后贴到毛细血管左壁
    zc = rnd.uniform(-1.4, 1.5); site = Vector((CAPX - .55, .2 + rnd.uniform(-.25, .1), zc)); mid = Vector((rnd.uniform(-2.4, -1.2), rnd.uniform(-.5, .6), zc + rnd.uniform(-.4, .4)))
    ag = obj(f"Ag{i}", DNA, mid, 1e-4); ag.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), 0); f_as = rnd.randint(150, 185); f_dep = f_as + rnd.randint(30, 45)
    grow(ag, 100 + i * 3, 1.0, 15); path_keys(ag, [mid, mid.lerp(site, .5) + Vector((0, -.2, .1)), site], f_as + 8, f_dep)
    for j in range(3):
        o = obj(f"IC{i}_{j}", IGG, BP, 1e-4); off = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() * .22
        o.rotation_euler = (rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), rnd.uniform(0, 6.28)); grow(o, 112 + i * 3 + j * 2, .3, 10)
        path_keys(o, [BP + off, BP.lerp(mid, .5) + Vector((0, -.3, .3)) + off, mid + off], 112 + i * 3 + j * 2, f_as)
        path_keys(o, [mid + off, mid.lerp(site, .5) + Vector((0, -.2, .1)) + off, site + off * .7], f_as + 8, f_dep)
    for k in range(5):   # 补体 C3 激活火花
        o = obj(f"C3_{i}_{k}", spark, site + Vector((rnd.gauss(0, .1), rnd.uniform(-.15, 0), rnd.gauss(0, .1))), 1e-4); grow(o, f_dep + rnd.randint(0, 10), .03, 6)
for i in range(26):   # 游离抗体（未结合）
    o = obj(f"IgGfree{i}", IGG, BP, 1e-4); o.rotation_euler = (rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), 0); f0 = rnd.randint(105, 190); grow(o, f0, rnd.uniform(.22, .3), 10)
    e = Vector((rnd.uniform(-3.0, .2), rnd.uniform(-.8, 1.4), rnd.uniform(-1.8, 1.8))); path_keys(o, [BP, BP.lerp(e, .5) + Vector((0, 0, .3)), e], f0, min(END, f0 + 110))

# ================= 铁轴（右）：肾小管上皮细胞 =================
CP = Vector((4.6, .5, 0)); R0 = 1.45
cell = obj("TubCell", sphere_me("cell", 5, M_CELL), CP, R0); bumpy(cell, .5, .05)
obj("TubNuc", sphere_me("tn", 4, M_NUC), CP + Vector((.35, .3, .3)), .42)
# 膜脂质过氧化：细胞膜材质随时间出现红色斑块
nt = M_CELL.node_tree; b = nt.nodes["Principled BSDF"]; tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.5
nt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); kk = keyval(nt, "PEROX", [(1, 0), (255, 0), (300, 1), (END, 1)])
mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = .55; mr.inputs["From Max"].default_value = .6; nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; nt.links.new(mr.outputs["Result"], mu.inputs[0]); nt.links.new(kk.outputs[0], mu.inputs[1])
ec = nt.nodes.new("ShaderNodeMix"); ec.data_type = "RGBA"; ec.inputs["A"].default_value = (*GOLD, 1); ec.inputs["B"].default_value = (1, .15, .08, 1)
nt.links.new(mu.outputs[0], ec.inputs["Factor"]); nt.links.new(ec.outputs["Result"], b.inputs["Emission Color"])
src = b.inputs["Emission Strength"].links[0].from_socket; ad = nt.nodes.new("ShaderNodeMath"); ad.operation = "MULTIPLY_ADD"; ad.inputs[1].default_value = 2.5
nt.links.new(mu.outputs[0], ad.inputs[0]); nt.links.new(src, ad.inputs[2]); nt.links.new(ad.outputs[0], b.inputs["Emission Strength"])
def on_surface(d): d = Vector(d).normalized(); return CP + d * R0, d
tf_me = sphere_me("tf", 3, M_TF); fpn_me = sphere_me("fpn", 3, M_FPN); hep_me = sphere_me("hep", 2, M_HEP)
for i in range(10):   # 转铁蛋白（携铁）自左侧进入细胞
    d = Vector((-1, rnd.uniform(-.5, .3), rnd.uniform(-.7, .7))); p, n = on_surface(d)
    o = obj(f"Tf{i}", tf_me, p + n * 1.3, 1e-4); f0 = 200 + i * 4; grow(o, f0, (.09, .06, .06), 8); path_keys(o, [p + n * 1.3, p + n * .1, CP + (p - CP) * .55], f0, f0 + 45)
FPN = []
for i in range(6):   # 铁转运蛋白（铁外排通道）位于右侧膜上，被铁调素封闭
    d = Vector((1, rnd.uniform(-.6, .6), rnd.uniform(-.8, .8))); p, n = on_surface(d)
    o = obj(f"Fpn{i}", fpn_me, p, (.07, .07, .13)); o.rotation_euler = n.to_track_quat("Z", "Y").to_euler(); FPN.append((p, n))
    for k in range(3):
        h = obj(f"Hep{i}_{k}", hep_me, p + n * 1.4 + Vector((0, rnd.uniform(-.3, .3), rnd.uniform(-.3, .3))), 1e-4); f0 = 215 + i * 5 + k * 3
        grow(h, f0, .045, 6); path_keys(h, [h.location.copy(), p + n * .5, p + n * .1 + Vector((0, (k - 1) * .06, .05))], f0, f0 + 30)
fer_me = sphere_me("fer", 1, M_FER)
for i in range(22):   # 铁蛋白笼 + 铁离子在胞内堆积
    p = CP + Vector((rnd.gauss(0, .5), rnd.gauss(0, .35) - .25, rnd.gauss(0, .5)))
    if (p - CP).length > R0 * .8: p = CP + (p - CP).normalized() * R0 * .75
    sh = obj(f"Fer{i}", fer_me, p, 1e-4); wf = sh.modifiers.new("w", "WIREFRAME"); wf.thickness = .16; grow(sh, rnd.randint(225, 285), .1, 10)
    co = obj(f"FerCore{i}", fe_me, p, 1e-4); grow(co, rnd.randint(235, 290), .055, 10)
for i in range(70):
    p = CP + Vector((rnd.gauss(0, .55), rnd.gauss(0, .4) - .2, rnd.gauss(0, .55)))
    if (p - CP).length > R0 * .85: p = CP + (p - CP).normalized() * R0 * .8
    o = obj(f"FeIon{i}", fe_me, p, 1e-4); grow(o, rnd.randint(230, 290), rnd.uniform(.02, .03), 6)
ros = sphere_me("ros", 1, M_ROS)
for i in range(90):   # ROS：自铁离子处向细胞膜闪烁扩散
    p = CP + Vector((rnd.gauss(0, .45), rnd.gauss(0, .35) - .2, rnd.gauss(0, .45))); d = (p - CP).normalized()
    o = obj(f"ROS{i}", ros, p, 1e-4); f0 = rnd.randint(255, 310); o.keyframe_insert("location", frame=f0); grow(o, f0, rnd.uniform(.018, .03), 4)
    o.location = CP + d * R0 * .98; o.keyframe_insert("location", frame=f0 + 22); o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=f0 + 26)
flk = sphere_me("flk", 2, M_FLAKE)
for i in range(40):   # 铁死亡：膜碎片脱落
    d = Vector((rnd.uniform(-.2, 1), rnd.uniform(-1, .3), rnd.uniform(-1, 1))).normalized(); p = CP + d * R0
    o = obj(f"Flake{i}", flk, p, 1e-4); f0 = rnd.randint(290, 330); grow(o, f0, (.07, .05, .015), 6); o.keyframe_insert("location", frame=f0)
    o.location = p + d * rnd.uniform(.5, 1.0) + Vector((0, -.2, -.3)); o.keyframe_insert("location", frame=END); o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), 0)
ifn = sphere_me("ifn", 1, M_IFN)
for i in range(120):   # Ⅰ型干扰素：流回免疫侧（DC 方向），形成正反馈
    p0 = CP + Vector((rnd.gauss(0, .5), -.6, rnd.gauss(0, .5))); f0 = rnd.randint(290, 345); tgt_ = DCP + Vector((rnd.gauss(0, .8), rnd.gauss(0, .4), rnd.gauss(0, .8)))
    o = obj(f"IFN{i}", ifn, p0, 1e-4); grow(o, f0, rnd.uniform(.016, .026), 5)
    path_keys(o, [p0, p0.lerp(tgt_, .5) + Vector((0, -1.2, rnd.uniform(.6, 1.4))), tgt_], f0, f0 + 75)

# 标签改由 Fusion 以 2D 字幕叠加（时间点见 build_s02_04_fusion.py）
cam, tgt = camera(sc, lens=35, fstop=2.8)

# ================= 灯光 / 尘埃 / 镜头 =================
area(sc, "keyL", (-6, -5, 4), (55, 0, -40), 900, 5, ICE); area(sc, "keyR", (6, -5, 3), (60, 0, 40), 700, 5, (1, .85, .6))
area(sc, "back", (0, 6, 1), (-90, 0, 0), 600, 10, CYAN)
dust(sc, 260, ((-10, 10), (-3, 6), (-4, 4)), size=(.006, .016), strength=2.0)
keys(cam, tgt, [(1, (-6.9, -4.3, .9), (-5.6, .2, 0), 35, 2.8), (95, (-5.4, -4.5, .6), (-4.9, .2, -.1), 35, 2.8),
                (150, (-2.9, -4.8, .6), (-2.4, .2, .1), 35, 3.2), (205, (-.4, -4.9, .5), (.1, .2, .2), 35, 3.2),
                (250, (3.0, -4.6, .5), (4.1, .4, .1), 35, 3.2), (295, (4.1, -4.2, .3), (4.4, .4, 0), 35, 3.2),
                (345, (-.4, -11.5, .9), (-.6, .3, 0), 33, 8), (END, (-.4, -11.8, .9), (-.6, .3, 0), 33, 8)])
for _l in bpy.data.lights:   # 性能：仅左主光投射阴影
    if _l.name != "keyL": _l.use_shadow = False
for _o in sc.objects:
    if _o.type == "MESH" and _o.name.startswith(("Cyto", "Syn", "IFN", "ROS", "FeIon", "Dust", "DCFe", "C3_", "Flake", "RBC", "Hep", "Tf")): _o.visible_shadow = False
comp_glow(sc, glare=.55, size=.6, vignette=.4)
render(sc, OUT, [int(x) for x in opt("--tf", "1,60,110,170,215,250,290,330,359").split(",")])
