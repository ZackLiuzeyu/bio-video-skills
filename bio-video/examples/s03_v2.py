"""S03 V2「深入肾小球」— Blender 基础层（透明背景 PNG 序列），交给 Fusion 合成。9 s / 270 f
解剖逻辑：血液经入球小动脉进入肾小球毛细血管袢（小叶状分布于鲍曼囊内），出球小动脉离开。
  f1–60    镜头在入球小动脉腔内顺血流前进，红细胞（Evans–Fung 双凹圆盘轮廓）从两侧超越镜头
  f60–150  镜头穿出血管壁并后拉，展现整个毛细血管团与鲍曼囊的空间层次
  f150–210 免疫复合物沉积 + 局部炎症高亮（机制示意，非真实病灶定位），冰蓝光带扫过
  f210–270 镜头缓慢推近；Fusion 用圆形显微镜视野过渡到真实病理切片
图层（--layer）：body 全部；glow 仅沉积颗粒与炎症光晕（其余为 holdout，保留遮挡关系）
用法：Blender -b --factory-startup --python s03_v2.py -- --layer body [--test] [--res 1920x1080]
"""
import bpy, bmesh, sys, os, math, random
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(k, d): return argv[argv.index(k) + 1] if k in argv else d
LAYER = opt("--layer", "body"); TEST = "--test" in argv
RW, RH = map(int, opt("--res", "1920x1080").split("x")); END = 360
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = opt("--outdir", os.path.join(HERE, "render/S03", LAYER)); os.makedirs(OUT, exist_ok=True)
rnd = random.Random(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = RW, RH
sc.render.fps = 30; sc.frame_start, sc.frame_end = 1, END
sc.render.film_transparent = True; sc.view_settings.view_transform = "Standard"
try: sc.eevee.taa_render_samples = int(opt("--samples", "16" if (TEST or LAYER == "glow") else "32"))
except Exception: pass
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[1].default_value = 0

def hexc(h): h = h.lstrip("#"); return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
CYAN, ICE, GOLD = hexc("36B9D6"), hexc("A8E8F5"), hexc("D8A63A")
GLOW = LAYER == "glow"

def keyval(nt, name, keys):
    v = nt.nodes.new("ShaderNodeValue"); v.label = name
    for f, x in keys: v.outputs[0].default_value = x; v.outputs[0].keyframe_insert("default_value", frame=f)
    return v

def holdout_mat():
    m = bpy.data.materials.new("hold"); m.use_nodes = True; N = m.node_tree.nodes; N.clear()
    o = N.new("ShaderNodeOutputMaterial"); h = N.new("ShaderNodeHoldout"); m.node_tree.links.new(h.outputs[0], o.inputs[0]); return m
HOLD = holdout_mat()

# ---------- 几何工具：Catmull-Rom 致密采样 + 弧长参数 ----------
def catmull(P, per=16):
    P = [Vector(p) for p in P]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(per):
            t = k / per; t2, t3 = t * t, t * t * t
            out.append(.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2]); return out

class Path:
    def __init__(s, pts):
        s.p = pts; s.c = [0.0]
        for a, b in zip(pts, pts[1:]): s.c.append(s.c[-1] + (b - a).length)
        s.L = s.c[-1]
    def at(s, u):
        if u <= 0: return s.p[0] + (s.p[0] - s.p[1]).normalized() * (-u * s.L)
        if u >= 1: return s.p[-1].copy()
        d = u * s.L; lo, hi = 0, len(s.c) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if s.c[mid] < d: lo = mid
            else: hi = mid
        t = (d - s.c[lo]) / max(1e-9, s.c[hi] - s.c[lo]); return s.p[lo].lerp(s.p[hi], t)
    def tan(s, u): return (s.at(min(1, u + .004)) - s.at(max(0, u - .004))).normalized()

def tube(name, pts, r, mat, res=3):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = res; cu.use_fill_caps = True
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); cu.materials.append(mat); return o

# ---------- 材质 ----------
def vessel_mat(name, base, alpha=1.0, rim=.8):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    for k, v in (("Base Color", (*base, 1)), ("Roughness", .42), ("Subsurface Weight", .5), ("Subsurface Scale", .02),
                 ("Coat Weight", .25), ("Emission Color", (*CYAN, 1))):
        if k in b.inputs: b.inputs[k].default_value = v
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .35
    # 内皮细胞边界：Voronoi 边距 → 细亮线（真实内皮铺砌纹理）
    tc = N.new("ShaderNodeTexCoord"); vo = N.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 26
    L.new(tc.outputs["Object"], vo.inputs["Vector"])
    ed = N.new("ShaderNodeMapRange"); ed.inputs["From Min"].default_value = 0; ed.inputs["From Max"].default_value = .05
    ed.inputs["To Min"].default_value = 1; ed.inputs["To Max"].default_value = 0; L.new(vo.outputs["Distance"], ed.inputs["Value"])
    # 光带扫过（SWEEP 空物体 x 坐标）
    sw = N.new("ShaderNodeTexCoord"); sw.object = SWEEP; sp = N.new("ShaderNodeSeparateXYZ"); L.new(sw.outputs["Object"], sp.inputs[0])
    ab = N.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; L.new(sp.outputs["X"], ab.inputs[0])
    bd = N.new("ShaderNodeMapRange"); bd.inputs["From Min"].default_value = 0; bd.inputs["From Max"].default_value = .16
    bd.inputs["To Min"].default_value = 1; bd.inputs["To Max"].default_value = 0; L.new(ab.outputs[0], bd.inputs["Value"])
    e1 = N.new("ShaderNodeMath"); e1.operation = "MULTIPLY_ADD"; e1.inputs[1].default_value = rim
    L.new(lw.outputs["Fresnel"], e1.inputs[0]); L.new(ed.outputs["Result"], e1.inputs[2])
    e1b = N.new("ShaderNodeMath"); e1b.operation = "MULTIPLY"; e1b.inputs[1].default_value = .35; L.new(e1.outputs[0], e1b.inputs[0])
    e2 = N.new("ShaderNodeMath"); e2.operation = "MULTIPLY_ADD"; e2.inputs[1].default_value = 1.1
    L.new(bd.outputs["Result"], e2.inputs[0]); L.new(e1b.outputs[0], e2.inputs[2]); L.new(e2.outputs[0], b.inputs["Emission Strength"])
    if alpha < 1:
        al = N.new("ShaderNodeMath"); al.operation = "MULTIPLY_ADD"; al.inputs[1].default_value = .55; al.inputs[2].default_value = alpha
        L.new(lw.outputs["Fresnel"], al.inputs[0]); L.new(al.outputs[0], b.inputs["Alpha"]); m.surface_render_method = "DITHERED"
    return m

def rbc_mat():
    m = bpy.data.materials.new("RBC"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    for k, v in (("Base Color", (.36, .035, .035, 1)), ("Roughness", .5), ("Subsurface Weight", .6), ("Subsurface Radius", (1, .15, .1)),
                 ("Subsurface Scale", .01), ("Coat Weight", .12), ("Specular IOR Level", .35), ("Emission Color", (.5, .02, .02, 1)), ("Emission Strength", .15)):
        if k in b.inputs: b.inputs[k].default_value = v
    return m

def emit_mat(name, col, strength, alpha_keys=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    o = N.new("ShaderNodeOutputMaterial"); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = strength
    if alpha_keys:
        tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); k = keyval(nt, "A", alpha_keys)
        L.new(k.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs[0])
        m.surface_render_method = "BLENDED"
    else: L.new(e.outputs[0], o.inputs[0])
    return m

def capsule_mat():
    m = bpy.data.materials.new("Bowman"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    o = N.new("ShaderNodeOutputMaterial"); lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .15
    e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (*ICE, 1); e.inputs[1].default_value = 1.4
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    k = keyval(nt, "CAPS", [(1, 1), (END, 1)])
    p = N.new("ShaderNodeMath"); p.operation = "POWER"; p.inputs[1].default_value = 2.2; L.new(lw.outputs["Facing"], p.inputs[0])
    mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L.new(p.outputs[0], mu.inputs[0]); L.new(k.outputs[0], mu.inputs[1])
    mu2 = N.new("ShaderNodeMath"); mu2.operation = "MULTIPLY"; mu2.inputs[1].default_value = .55; L.new(mu.outputs[0], mu2.inputs[0])
    L.new(mu2.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs[0])
    m.surface_render_method = "BLENDED"; m.use_backface_culling = True; return m

# 光带空物体
SWEEP = bpy.data.objects.new("SWEEP", None); sc.collection.objects.link(SWEEP)
for f, x in ((1, -60), (267, -60), (268, -1.5), (322, 1.5), (323, 60)): SWEEP.location = (x, 0, 0); SWEEP.keyframe_insert("location", frame=f)

M_CAP = vessel_mat("Capillary", (.58, .19, .2), alpha=.72, rim=.7)
M_ART = vessel_mat("Arteriole", (.55, .16, .2), alpha=.18, rim=1.0)
M_RBC = rbc_mat()
def inflame(m, keys):   # 损伤阶段：毛细血管袢局部转为暗红并发出炎症红光（噪波区域随时间扩展）
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.2; nz.inputs["Detail"].default_value = 2
    L.new(tc.outputs["Object"], nz.inputs["Vector"]); k = keyval(nt, "INFL", keys)
    th = N.new("ShaderNodeMath"); th.operation = "SUBTRACT"; th.inputs[0].default_value = 1.0; L.new(k.outputs[0], th.inputs[1])   # 阈值随时间降低 → 区域扩大
    th2 = N.new("ShaderNodeMath"); th2.operation = "MULTIPLY_ADD"; th2.inputs[1].default_value = .3; th2.inputs[2].default_value = .56; L.new(th.outputs[0], th2.inputs[0])
    sub = N.new("ShaderNodeMath"); sub.operation = "SUBTRACT"; L.new(nz.outputs["Fac"], sub.inputs[0]); L.new(th2.outputs[0], sub.inputs[1])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0; mr.inputs["From Max"].default_value = .06; L.new(sub.outputs[0], mr.inputs["Value"])
    mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L.new(mr.outputs["Result"], mu.inputs[0]); L.new(k.outputs[0], mu.inputs[1])
    mc = N.new("ShaderNodeMix"); mc.data_type = "RGBA"; mc.inputs["A"].default_value = b.inputs["Base Color"].default_value[:]; mc.inputs["B"].default_value = (.16, .01, .015, 1)
    L.new(mu.outputs[0], mc.inputs["Factor"]); L.new(mc.outputs["Result"], b.inputs["Base Color"])
    ec = N.new("ShaderNodeMix"); ec.data_type = "RGBA"; ec.inputs["A"].default_value = (*CYAN, 1); ec.inputs["B"].default_value = (.7, .04, .03, 1)
    L.new(mu.outputs[0], ec.inputs["Factor"]); L.new(ec.outputs["Result"], b.inputs["Emission Color"])
    old = b.inputs["Emission Strength"].links[0].from_socket
    ad = N.new("ShaderNodeMath"); ad.operation = "MULTIPLY_ADD"; ad.inputs[1].default_value = .35; L.new(mu.outputs[0], ad.inputs[0]); L.new(old, ad.inputs[2])
    L.new(ad.outputs[0], b.inputs["Emission Strength"])
def fade_wrap(m, keys):   # 材质整体淡出（Mix 透明）
    nt = m.node_tree; N, L = nt.nodes, nt.links; out = [n for n in N if n.type == "OUTPUT_MATERIAL"][0]
    old = out.inputs[0].links[0].from_socket; tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); k = keyval(nt, "FADE", keys)
    L.new(k.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(old, mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
    m.surface_render_method = "DITHERED"; return m
for _n in M_ART.node_tree.nodes:   # 动脉壁透明度：腔内穿行时半透明，穿出后渐变为不透明肉色
    if _n.type == "MATH" and _n.operation == "MULTIPLY_ADD" and abs(_n.inputs[1].default_value - .55) < 1e-6:
        for f, v in ((1, .85), (100, .85), (124, .18), (250, .18), (290, .85)): _n.inputs[2].default_value = v; _n.inputs[2].keyframe_insert("default_value", frame=f)
if GLOW: M_CAP = M_ART = M_RBC = HOLD

# ---------- 红细胞网格（Evans–Fung 双凹圆盘）----------
def rbc_mesh(R=1.0, n=10, seg=28):
    c0, c1, c2 = .207, 2.003, -1.123
    def z(r): return .5 * math.sqrt(max(0, 1 - r * r)) * (c0 + c1 * r * r + c2 * r ** 4)
    bm = bmesh.new(); rings = []
    rs = [i / n for i in range(1, n + 1)]
    top = [bm.verts.new((0, 0, z(0)))]; bot = [bm.verts.new((0, 0, -z(0)))]
    ring_t = [[bm.verts.new((r * math.cos(a), r * math.sin(a), z(r))) for a in [2 * math.pi * j / seg for j in range(seg)]] for r in rs[:-1]]
    outer = [bm.verts.new((math.cos(a), math.sin(a), 0)) for a in [2 * math.pi * j / seg for j in range(seg)]]
    ring_b = [[bm.verts.new((r * math.cos(a), r * math.sin(a), -z(r))) for a in [2 * math.pi * j / seg for j in range(seg)]] for r in rs[:-1]]
    def fan(c, ring):
        for j in range(seg): bm.faces.new((c, ring[j], ring[(j + 1) % seg]))
    def band(a, b):
        for j in range(seg): bm.faces.new((a[j], b[j], b[(j + 1) % seg], a[(j + 1) % seg]))
    fan(top[0], ring_t[0]); fan(bot[0], ring_b[0])
    for a, b in zip(ring_t, ring_t[1:] + [outer]): band(a, b)
    for a, b in zip(ring_b, ring_b[1:] + [outer]): band(a, b)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("rbc"); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me
RBC_ME = rbc_mesh(); RBC_ME.materials.append(M_RBC)

def rbc(name, r):
    o = bpy.data.objects.new(name, RBC_ME); sc.collection.objects.link(o); o.scale = (r, r, r)
    o.rotation_euler = (rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), rnd.uniform(0, 6.28)); return o

def flow(o, path, u0, v, lat=Vector(), spin=.02, step=3):
    s0 = tuple(o.scale); o.keyframe_insert("scale", frame=1)
    for f in list(range(1, END + 1, step)) + [END]:
        u = u0 + v * (f - 1)
        p = path.at(min(u, 1.0)); t = path.tan(min(max(u, 0), 1))
        nrm = t.cross(Vector((0, 0, 1))); nrm = nrm.normalized() if nrm.length > 1e-4 else Vector((1, 0, 0)); bn = t.cross(nrm)
        o.location = p + nrm * lat.x + bn * lat.y; o.keyframe_insert("location", frame=f)
        o.rotation_euler.x += spin * step; o.keyframe_insert("rotation_euler", frame=f)
        if u >= 1:
            if f - step > 1: o.scale = s0; o.keyframe_insert("scale", frame=f - step)
            o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=f); break
    for fc in (o.animation_data.action.fcurves if hasattr(o.animation_data.action, "fcurves") else []):
        for k in fc.keyframe_points: k.interpolation = "LINEAR"

# ---------- 血管网络：入球小动脉 → 逐级分支 → 小叶动脉 → 毛细血管袢 → 出球收集支 → 出球小动脉 ----------
# 整个网络是一张骨架图（顶点带半径），用 Skin + Subdivision 生成单一网格：分叉处为平滑 Y 形过渡，没有管子互相插入
POLE = Vector((0, 0, .86))
GV, GR, GE = [], [], []
def gnode(p, r): GV.append(Vector(p)); GR.append(r); return len(GV) - 1
def resample(pts, step):
    P = Path([Vector(p) for p in pts]); n = max(2, int(P.L / step) + 1); return [P.at(i / (n - 1)) for i in range(n)]
def gpath(pts, r0, r1, a=None, b=None, step=None):
    pts = resample(pts, step or max(.012, .7 * min(r0, r1))); idx = []
    for i, p in enumerate(pts):
        if i == 0 and a is not None: idx.append(a); continue
        if i == len(pts) - 1 and b is not None: idx.append(b); continue
        idx.append(gnode(p, r0 + (r1 - r0) * i / (len(pts) - 1)))
    GE.extend(zip(idx, idx[1:])); return idx
def fib(n):
    out = []
    for i in range(n):
        y = 1 - 2 * (i + .5) / n; r = math.sqrt(1 - y * y); th = i * 2.39996
        out.append(Vector((r * math.cos(th), r * math.sin(th), y)))
    return out
AFF = Path(catmull([(-1.05, -1.95, 2.75), (-.72, -1.25, 2.15), (-.38, -.62, 1.55), (-.16, -.24, 1.12), (-.07, -.06, .93)], 24))
A0 = gnode(AFF.p[-1], .062); E0P = POLE + Vector((.08, .06, .04)); E0 = gnode(E0P, .05)
lob_dirs = [d for d in fib(9) if d.z < .72][:7]          # 小叶紧密排成球状，围绕血管极
SIDE = [0 if d.x < 0 else 1 for d in lob_dirs]
def side_avg(sd): v = sum((d for d, s_ in zip(lob_dirs, SIDE) if s_ == sd), Vector()); return v.normalized()
PA = [gnode(GV[A0] + (side_avg(k) * .17 + Vector((0, 0, -.07))), .05) for k in (0, 1)]
PE = [gnode(E0P + (side_avg(k) * .17 + Vector((0, 0, -.07))) + Vector((.03, .05, 0)), .04) for k in (0, 1)]
for k in (0, 1):
    gpath([GV[A0], GV[A0].lerp(GV[PA[k]], .5) + Vector((0, 0, -.035)), GV[PA[k]]], .062, .048, A0, PA[k])
    gpath([GV[PE[k]], GV[PE[k]].lerp(E0P, .5) + Vector((0, 0, -.02)), E0P], .04, .05, PE[k], E0)
LOOPS, ROUTES = [], []
AFF_TO_A0 = resample(AFF.p, .02)
for li, d in enumerate(lob_dirs):
    c = d * .42; rl = .40; ENT = c + (POLE - c).normalized() * rl * .72; ax = (c - ENT).normalized()
    e1 = ax.cross(Vector((0, 0, 1)) if abs(ax.z) < .9 else Vector((1, 0, 0))).normalized(); e2 = ax.cross(e1)
    ENT2 = ENT + e1 * .07; DEEP = c + ax * rl * .3; DEEP2 = c + ax * rl * .2 + e1 * .06
    pa, pe = PA[SIDE[li]], PE[SIDE[li]]
    a_idx = gpath([GV[pa], GV[pa].lerp(ENT, .5) + e2 * .03, ENT, c - ax * rl * .25, DEEP], .036, .02, pa, None)
    e_idx = gpath([DEEP2, c - ax * rl * .3 + e1 * .07, ENT2, GV[pe].lerp(ENT2, .5) + e1 * .02, GV[pe]], .018, .032, None, pe)
    n_ent = min(range(len(a_idx)), key=lambda i: (GV[a_idx[i]] - ENT).length)
    m_ent = min(range(len(e_idx)), key=lambda i: (GV[e_idx[i]] - ENT2).length)
    NL = 18
    for k in range(NL):
        t = (k + .5) / NL
        ai = a_idx[n_ent + int(t * (len(a_idx) - 1 - n_ent))]; ei = e_idx[int((1 - t) * m_ent)]
        psi0 = 2 * math.pi * k / NL + rnd.uniform(-.15, .15); shell = rl * (1.0, .88, .76)[k % 3]
        dpsi = rnd.uniform(.22, .34); amp = rnd.uniform(.14, .28); ph = rnd.uniform(0, 6.28)
        legs = []
        for side in (0, 1):
            leg = []
            for s_ in range(12):
                u = s_ / 11; a_ = math.radians(28 + 140 * u)
                ps = psi0 + side * dpsi + amp * math.sin(3 * math.pi * u + ph + side) + .09 * math.sin(8 * math.pi * u + 2 * ph)
                rr = shell * (1 + .07 * math.sin(6 * math.pi * u + ph)) * rnd.uniform(.96, 1.04)
                leg.append(c + (-ax * math.cos(a_) + (e1 * math.cos(ps) + e2 * math.sin(ps)) * math.sin(a_)) * rr)
            legs.append(leg)
        pts = catmull([GV[ai]] + legs[0] + legs[1][::-1] + [GV[ei]], 6)
        gpath(pts, .015, .015, ai, ei, step=.018); LOOPS.append(Path(pts))
        # 红细胞路线：入球小动脉 → 分支 → 小叶动脉 → 本袢 → 出球收集支 → 出球小动脉
        up = a_idx[:a_idx.index(ai) + 1]; down = e_idx[e_idx.index(ei):]
        route = AFF_TO_A0 + [GV[A0].lerp(GV[pa], .5), GV[pa]] + [GV[i] for i in up] + pts[1:-1] + [GV[i] for i in down] + [GV[pe].lerp(E0P, .5), E0P]
        ROUTES.append((route, len(AFF_TO_A0) + 2 + len(up)))
EFF_PTS = [E0P, (.2, .3, 1.12), (.45, .6, 1.6), (.8, .95, 2.2)]
gpath(catmull(EFF_PTS, 12), .05, .056, E0, None)
# 入球小动脉在镜头穿行段用高精度曲线管（内部可见），末段进入骨架网格（略粗的网格包住曲线末端，过渡无缝）
gpath(AFF.p, .085, .064, None, A0, step=.05)          # 入球小动脉整段并入网格（镜头穿行段同为此网格）
me = bpy.data.meshes.new("vasc"); me.from_pydata([tuple(v) for v in GV], GE, []); vasc = bpy.data.objects.new("VascularTree", me); sc.collection.objects.link(vasc)
sk = vasc.modifiers.new("skin", "SKIN"); sk.branch_smoothing = .8; sk.use_smooth_shade = True
for i, r in enumerate(GR): me.skin_vertices[0].data[i].radius = (r, r)
me.skin_vertices[0].data[len(GV) - 1].use_root = True
sd = vasc.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 2
bpy.context.view_layer.objects.active = vasc; bpy.ops.object.modifier_apply(modifier="skin")
vasc.data.materials.append(M_CAP); vasc.data.materials.append(M_ART)
from mathutils import kdtree
kd = kdtree.KDTree(len(AFF_TO_A0)); [kd.insert(p_, i) for i, p_ in enumerate(AFF_TO_A0)]; kd.balance()
for poly in vasc.data.polygons:   # 入球小动脉段用动脉壁材质（腔内半透明 → 穿出后不透明）
    co, i, dist = kd.find(poly.center)
    if dist < .14 and i < len(AFF_TO_A0) - 3: poly.material_index = 1
vasc.modifiers.move(0, 0); vasc.visible_shadow = True
print("tree verts", len(GV), "edges", len(GE), "loops", len(LOOPS), "faces", len(vasc.data.polygons))
# 鲍曼囊
bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1.05, location=(0, 0, -.02))
bc = bpy.context.object; bc.name = "Bowman"; bpy.ops.object.shade_smooth(); bc.data.materials.append(HOLD if GLOW else capsule_mat())
if GLOW: bc.hide_render = True
M_CAP_PROXY = fade_wrap(vessel_mat("CapProxy", (.62, .22, .24), rim=.5), [(1, 1), (150, 1), (190, 0)]) if not GLOW else HOLD
M_ART_PROXY = fade_wrap(vessel_mat("ArterioleProxy", (.55, .16, .2), alpha=.85, rim=1.0), [(1, 1), (150, 1), (190, 0)])
if not GLOW: inflame(M_CAP, [(1, 0), (272, 0), (335, 1), (END, 1)])

# ---------- 皮质视野：许多肾小体沿小叶间动脉排列（同一网格的低精度实例），镜头进入血管后淡出 ----------
from mathutils import Matrix
FIELD = []
corp = bpy.data.collections.new("CorpusclePrototype")
px = vasc.copy(); px.name = "TuftProxy"; px.modifiers.remove(px.modifiers["sub"])   # 远景：不细分（景深下看不出）
for i, mt in enumerate((M_CAP_PROXY, M_ART_PROXY)): px.material_slots[i].link = "OBJECT"; px.material_slots[i].material = mt
corp.objects.link(px)
cme = bpy.data.meshes.new("capsProxy"); _b = bmesh.new(); bmesh.ops.create_uvsphere(_b, u_segments=48, v_segments=24, radius=1.05); _b.to_mesh(cme); _b.free()
for _p in cme.polygons: _p.use_smooth = True
cpx = bpy.data.objects.new("CapsuleProxy", cme); cpx.location = (0, 0, -.02); corp.objects.link(cpx)
cmat = capsule_mat(); cme.materials.append(fade_wrap(cmat, [(1, 1), (150, 1), (190, 0)]))
PST = AFF.p[0]
glom_c = [Vector((0, 0, 0))]
def place(Q, th):
    M = Matrix.Translation(Q) @ Matrix.Rotation(th, 4, "Z") @ Matrix.Translation(-PST); c = M @ Vector((0, 0, 0))
    if min((c - g).length for g in glom_c) < 2.5: return
    glom_c.append(c); e = bpy.data.objects.new(f"Corp{len(glom_c):02d}", None); e.instance_type = "COLLECTION"; e.instance_collection = corp
    e.matrix_world = M; sc.collection.objects.link(e); FIELD.append(e)
ARTS = [(PST.x, PST.y), (5.5, 3.5), (-7.5, 4.0), (2.0, 9.5), (-3.5, 12.0), (8.5, -3.0), (10.0, 7.0)]
for j, (ax_, ay_) in enumerate(ARTS):
    base = PST.z if j == 0 else rnd.uniform(-1.5, 1.5)
    for k in (-1, 0, 1):
        if j == 0 and k == 0: continue
        place(Vector((ax_, ay_, base + 3.4 * k)), math.radians(180 + 70 * k) if j == 0 else rnd.uniform(0, 6.28))
    pts = [Vector((ax_ + rnd.uniform(-.15, .15), ay_ + rnd.uniform(-.15, .15), z)) for z in range(-14, 16, 4)]
    FIELD.append(tube(f"InterlobularA{j}", catmull(pts, 8), .15, M_ART_PROXY, res=5))
print("corpuscles", len(glom_c))
def vis(o, f_on=1, f_off=None):   # 渲染可见区间：不可见时完全不参与绘制（大幅减少每帧开销）
    o.hide_render = f_on > 1; o.keyframe_insert("hide_render", frame=1)
    if f_on > 1: o.hide_render = False; o.keyframe_insert("hide_render", frame=f_on)
    if f_off: o.hide_render = True; o.keyframe_insert("hide_render", frame=f_off)
if GLOW:
    for o in FIELD: o.hide_render = True
else:
    for o in FIELD: vis(o, 1, 192)

# ---------- 损伤（机制示意）：炎症细胞浸润、蛋白 / 红细胞漏出、新月体形成 ----------
def pmat(name, base, rim_col, rim, a=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    for k_, v in (("Base Color", (*base, 1)), ("Roughness", .45), ("Subsurface Weight", .4), ("Subsurface Scale", .02), ("Coat Weight", .2), ("Emission Color", (*rim_col, 1))):
        if k_ in b.inputs: b.inputs[k_].default_value = v
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .3; mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = rim
    L.new(lw.outputs["Fresnel"], mu.inputs[0]); L.new(mu.outputs[0], b.inputs["Emission Strength"]); return m
M_LEUK = pmat("Leukocyte", (.62, .68, .78), ICE, 1.2); M_CRES = pmat("Crescent", (.62, .36, .38), (.9, .6, .6), .35); M_PROT = emit_mat("Protein", ICE, 3.0)
DMG = []; front = [P for P in LOOPS if P.at(.5).y < -.05]
sph = bpy.data.meshes.new("cellS"); _b = bmesh.new(); bmesh.ops.create_icosphere(_b, subdivisions=3, radius=1); _b.to_mesh(sph); _b.free()
for _p in sph.polygons: _p.use_smooth = True
def grow(o, f0, s, dur=14):
    o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=1); o.keyframe_insert("scale", frame=f0); o.scale = (s,) * 3; o.keyframe_insert("scale", frame=f0 + dur)
# 炎症细胞（中性粒细胞 / 单核细胞）贴附于毛细血管袢
for i in range(46):
    P = rnd.choice(front); p0 = P.at(rnd.uniform(.15, .85))
    me_ = sph.copy(); me_.materials.append(M_LEUK); o = bpy.data.objects.new(f"Leuk{i:02d}", me_); sc.collection.objects.link(o)
    o.location = p0 + Vector((rnd.uniform(-.012, .012), rnd.uniform(-.02, -.01), rnd.uniform(-.012, .012))); grow(o, rnd.randint(282, 322), rnd.uniform(.011, .016)); DMG.append(o)
    tx = bpy.data.textures.new(f"lk{i}", "CLOUDS"); tx.noise_scale = .4; dm = o.modifiers.new("d", "DISPLACE"); dm.texture = tx; dm.strength = .25; dm.mid_level = .5
# 蛋白漏出（滤过屏障受损）：小颗粒自袢表面渗出，向鲍曼囊下方（尿极）漂移；少量红细胞随之漏出
pr = bpy.data.meshes.new("prot"); _b = bmesh.new(); bmesh.ops.create_icosphere(_b, subdivisions=1, radius=1); _b.to_mesh(pr); _b.free(); pr.materials.append(M_PROT)
for i in range(220):
    P = rnd.choice(LOOPS); p0 = P.at(rnd.uniform(.2, .8)); out_ = (p0 - Vector((0, 0, .1))).normalized()
    o = bpy.data.objects.new(f"Prot{i:03d}", pr); sc.collection.objects.link(o); f0 = rnd.randint(290, 345); s_ = rnd.uniform(.004, .007)
    o.location = p0; o.keyframe_insert("location", frame=f0); o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=1); o.keyframe_insert("scale", frame=f0)
    o.scale = (s_,) * 3; o.keyframe_insert("scale", frame=f0 + 6)
    o.location = p0 + out_ * rnd.uniform(.12, .22) + Vector((0, 0, -rnd.uniform(.05, .18))); o.keyframe_insert("location", frame=END); DMG.append(o)
for i in range(10):
    P = rnd.choice(front); p0 = P.at(rnd.uniform(.3, .7)); o = rbc(f"RLeak{i}", 1e-4); f0 = rnd.randint(300, 335)
    o.location = p0; o.keyframe_insert("location", frame=f0); o.keyframe_insert("scale", frame=f0); o.scale = (.014,) * 3; o.keyframe_insert("scale", frame=f0 + 8)
    o.location = p0 + (p0 - Vector((0, 0, .1))).normalized() * .2 + Vector((0, 0, -.12)); o.keyframe_insert("location", frame=END); DMG.append(o)
# 新月体：鲍曼囊壁层上皮增生，在囊腔一侧堆积成新月形
CA = Vector((-.75, -.35, -.55)).normalized(); CRES_ME = sph.copy(); CRES_ME.materials.append(M_CRES)
for i in range(4200):
    d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized(); ang = math.degrees(math.acos(max(-1, min(1, d.dot(CA)))))
    if ang > 58: continue
    layers = max(1, int(5 * (1 - ang / 58) ** .8 + .5)); lay = rnd.randint(0, layers - 1)
    o = bpy.data.objects.new(f"Cres{i:04d}", CRES_ME); sc.collection.objects.link(o)
    o.location = Vector((0, 0, -.02)) + d * (1.02 - .036 * lay - .02)
    grow(o, int(292 + ang * .6 + lay * 5 + rnd.randint(0, 6)), rnd.uniform(.02, .028), 16); DMG.append(o)
if GLOW:
    for o in DMG: o.hide_render = True
else:
    for o in DMG: vis(o, 278)

# ---------- 红细胞：沿完整路线流动（入球小动脉内从镜头两侧超越 → 进入毛细血管时缩小以适应管径）----------
def flow2(o, route, k_cap, u0, vw, lat, step=2):
    P = Path(route); ucap = Path(route[:k_cap]).L / P.L; s0 = o.scale[0]; v = vw / P.L
    o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=1)
    for f in list(range(1, END + 1, step)) + [END]:
        u = u0 + v * (f - 1)
        if u >= 1: o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=f); break
        if u < 0: o.scale = (1e-4,) * 3; o.keyframe_insert("scale", frame=f); continue
        uu = u; p = P.at(uu); t = P.tan(uu)
        nrm = t.cross(Vector((0, 0, 1))); nrm = nrm.normalized() if nrm.length > 1e-4 else Vector((1, 0, 0)); bn = t.cross(nrm)
        k = 1 - ss((uu - ucap * .93) / (ucap * .07 + 1e-6))          # 进入小叶后：尺寸与偏移随管径收窄
        sc_ = s0 * (.55 + .45 * k); o.location = p + (nrm * lat.x + bn * lat.y) * (.12 + .88 * k)
        o.scale = (sc_,) * 3; o.keyframe_insert("scale", frame=f); o.keyframe_insert("location", frame=f)
        o.rotation_euler.x += .02 * step; o.keyframe_insert("rotation_euler", frame=f)
def ss(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
for i in range(240):
    ang = rnd.uniform(0, 6.28); rad = rnd.uniform(.03, .056); route, kc = rnd.choice(ROUTES)
    o = rbc(f"RA{i:03d}", .02); flow2(o, route, kc, rnd.uniform(-2.0, .45), rnd.uniform(.042, .052), Vector((math.cos(ang) * rad, math.sin(ang) * rad)))
for i, (route, kc) in enumerate(ROUTES):
    for j in range(2):
        o = rbc(f"RC{i:03d}_{j}", .02); flow2(o, route, kc, rnd.uniform(.35, .8), rnd.uniform(.006, .009), Vector((0, 0)), step=4)

# ---------- 免疫复合物沉积（机制示意）+ 局部炎症光晕 ----------
gm = emit_mat("IC", (1.0, .32, .16), 7.0)
ico = bpy.data.meshes.new("ico"); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1); bm.to_mesh(ico); bm.free()
ico.materials.append(gm)
def halo_mat(name, keys):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    o = N.new("ShaderNodeOutputMaterial"); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (.75, .06, .07, 1); e.inputs[1].default_value = 1.8
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .5
    iv = N.new("ShaderNodeMath"); iv.operation = "SUBTRACT"; iv.inputs[0].default_value = 1; L.new(lw.outputs["Facing"], iv.inputs[1])
    pw = N.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 3; L.new(iv.outputs[0], pw.inputs[0])
    k = keyval(nt, "A", keys); mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L.new(pw.outputs[0], mu.inputs[0]); L.new(k.outputs[0], mu.inputs[1])
    L.new(mu.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs[0])
    m.surface_render_method = "BLENDED"; m.use_backface_culling = True; return m
HALO_ME = bpy.data.meshes.new("halo"); _b = bmesh.new(); bmesh.ops.create_uvsphere(_b, u_segments=32, v_segments=16, radius=1); _b.to_mesh(HALO_ME); _b.free()
for _p in HALO_ME.polygons: _p.use_smooth = True
HALO_ME.materials.append(None)
front = [P for P in LOOPS if P.at(.5).y < -.05]
for ci in range(26):
    P = rnd.choice(front); base = P.at(rnd.uniform(.25, .75)); f0 = 262 + int(ci * 1.6) + rnd.randint(0, 10)
    for j in range(rnd.randint(5, 9)):
        d = bpy.data.objects.new(f"IC{ci:02d}_{j}", ico); sc.collection.objects.link(d); vis(d, 255) if not GLOW else None
        d.location = base + Vector((rnd.uniform(-.018, .018), rnd.uniform(-.02, -.009), rnd.uniform(-.018, .018)))
        s = rnd.uniform(.0035, .006); fj = f0 + rnd.randint(0, 14)
        d.scale = (1e-4,) * 3; d.keyframe_insert("scale", frame=fj); d.scale = (s,) * 3; d.keyframe_insert("scale", frame=fj + 12)
    hm = halo_mat(f"Halo{ci}", [(1, 0), (f0, 0), (f0 + 25, .5), (f0 + 55, .32), (END, .4)])
    h = bpy.data.objects.new(f"Halo{ci:02d}", HALO_ME); sc.collection.objects.link(h); h.active_material = hm if not GLOW else hm
    h.material_slots[0].link = "OBJECT"; h.material_slots[0].material = hm
    h.location = base + Vector((0, -.014, 0)); h.scale = (.06,) * 3; vis(h, 255)

# 悬浮微粒（体积感）
dme = ico.copy(); dme.materials.clear(); dme.materials.append(HOLD if GLOW else emit_mat("Dust", ICE, 2.0))
for i in range(160):
    d = bpy.data.objects.new(f"Dust{i}", dme); sc.collection.objects.link(d)
    p = Vector((rnd.uniform(-2.2, 2.2), rnd.uniform(-3.2, 1.5), rnd.uniform(-1.4, 2.6)))
    if p.length < 1.15: p = p.normalized() * 1.25
    d.location = p; d.scale = (rnd.uniform(.003, .008),) * 3
    d.keyframe_insert("location", frame=1); d.location = p + Vector((rnd.uniform(-.08, .08), rnd.uniform(-.08, .08), rnd.uniform(-.05, .08)))
    d.keyframe_insert("location", frame=END)

# ---------- 灯光 ----------
def area(name, loc, rot, energy, size, col):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.size = size; l.color = col
    o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]; sc.collection.objects.link(o); return o
area("key", (-2.2, -3.0, 2.6), (55, 0, -35), 260, 2.5, (1, .95, .92))
area("rim", (2.0, 2.4, 1.8), (-60, 0, 145), 380, 2.0, ICE)
area("fill", (1.8, -2.6, -1.4), (115, 0, 40), 90, 3.0, CYAN)
_sl = bpy.data.lights.new("fieldSun", "SUN"); _sl.energy = 0; _sl.color = (1, .9, .88)   # 皮质全景的整体照明，镜头入血管后关闭
for f, v in ((1, 2.6), (120, 2.6), (150, 0)): _sl.energy = v; _sl.keyframe_insert("energy", frame=f)
_so = bpy.data.objects.new("fieldSun", _sl); _so.rotation_euler = (math.radians(55), 0, math.radians(-30)); sc.collection.objects.link(_so)

# ---------- 镜头 ----------
cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt)
tc = cam.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
cd.clip_start = .0008; cd.dof.use_dof = True; cd.dof.focus_object = tgt
hl = bpy.data.lights.new("head", "POINT"); hl.shadow_soft_size = .02; hl.color = (1, .92, .9)
head = bpy.data.objects.new("head", hl); sc.collection.objects.link(head)
G = Vector((0, 0, -.02)); VD = Vector((.06, -1, .12)).normalized(); RIGHT = (-VD).cross(Vector((0, 0, 1))).normalized()
LENS_END = 35; DIST = 1.05 * (LENS_END / 36) * 1920 / 470          # 鲍曼囊半径 470 px
TGT_END = G + RIGHT * (DIST * (1920 / 2 - 735) / 1920 * 36 / LENS_END); E2 = TGT_END + VD * DIST
E1, T1 = Vector((.34, -3.6, .5)), Vector((0, 0, .12))
C0, C0b, T0 = Vector((-9.5, -17, 6.5)), Vector((-7.2, -13.2, 5.0)), Vector((0, 0, 1))
UE = .08; TA = AFF.tan(UE); NS = (C0b - AFF.at(UE)); NS = (NS - TA * NS.dot(TA)).normalized(); PA_ = AFF.at(UE) + NS * .7
NEAR = min(glom_c[1:], key=lambda g: (g - C0).length); D_NEAR, D_HERO = (NEAR - C0).length, (T0 - C0).length
cd.dof.focus_object = None
for f in range(1, END + 1):
    if f <= 112:            # 皮质全景 → 对焦目标肾小体 → 靠近其入球小动脉
        s1 = ss((f - 1) / 60); s2 = ss((f - 60) / 52)
        cp = C0.lerp(C0b, s1).lerp(PA_, s2); tp = T0.lerp(AFF.at(UE), s2); lens = 30 - 6 * s2; fs = 1.1 + 2.5 * s2; he = 0
        fd = (D_NEAR + (D_HERO - D_NEAR) * ss((f - 18) / 40)) if f < 60 else (tp - cp).length
    elif f <= 135:          # 穿过血管壁进入管腔
        s3 = ss((f - 112) / 23); cp = PA_.lerp(AFF.at(UE + .02), s3); tp = AFF.at(UE).lerp(AFF.at(UE + .12), s3)
        lens = 24 - 2 * s3; fs = 3.5 + 3.5 * s3; he = .35 * s3; fd = (tp - cp).length
    elif f <= 250:          # 管腔内顺血流深入，红细胞从两侧超越
        u = UE + .02 + (.90 - UE - .02) * (f - 135) / 115; cp, tp = AFF.at(u), AFF.at(min(u + .10, 1)); lens, fs, he = 22, 7.0, .35; fd = (tp - cp).length
    else:                   # 抵达血管极，穿出后后拉展现整个肾小球，损伤逐步出现；结尾构图与真实切片对位
        s1 = ss((f - 250) / 70); s2 = ss((f - 305) / 45)
        p0, t0 = AFF.at(.90), AFF.at(1.0)
        cp = p0.lerp(E1, s1) + Vector((-.55, 0, .15)) * math.sin(math.pi * s1) * (1 - s2); cp = cp.lerp(E2, s2)
        tp = t0.lerp(T1, ss((f - 250) / 55)).lerp(TGT_END, s2)
        lens = 22 + 8 * s1 + (LENS_END - 30) * s2; fs = 7 + 9 * s1; he = .35 * (1 - ss((f - 250) / 40)); fd = (tp - cp).length
    cam.location = cp; cam.keyframe_insert("location", frame=f); tgt.location = tp; tgt.keyframe_insert("location", frame=f)
    cd.lens = lens; cd.keyframe_insert("lens", frame=f); cd.dof.aperture_fstop = fs; cd.dof.keyframe_insert("aperture_fstop", frame=f)
    cd.dof.focus_distance = fd; cd.dof.keyframe_insert("focus_distance", frame=f)
    head.location = cp.lerp(tp, .3); head.keyframe_insert("location", frame=f); hl.energy = he; hl.keyframe_insert("energy", frame=f)
# 动脉壁：镜头穿出后由半透明渐变为不透明的肉色血管壁
for _l in bpy.data.lights:   # 性能：仅主光投射阴影（红细胞每帧运动会触发所有光源阴影重算）
    if _l.name not in ("key",): _l.use_shadow = False
try: sc.eevee.shadow_resolution_scale = .5
except Exception: pass
for _o in sc.objects:
    if _o.name.startswith(("RA", "RC", "Dust", "Prot", "Cres", "Leuk", "IC", "Halo", "RLeak")): _o.visible_shadow = False
from bpy_extras.object_utils import world_to_camera_view
sc.frame_set(END); c0 = world_to_camera_view(sc, cam, Vector((0, 0, -.02)))
cam_r = (cam.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()
c1 = world_to_camera_view(sc, cam, Vector((0, 0, -.02)) + cam_r * 1.05)
with open(os.path.join(HERE, "render/S03/glom_screen.txt"), "w") as fp:   # Fusion 归一化坐标（左下为原点）
    fp.write(f"{c0.x:.4f} {c0.y:.4f} {abs(c1.x - c0.x):.4f}\n")
if TEST:
    for f in [int(x) for x in opt("--tf", "1,40,100,125,180,240,280,320,359").split(",")]:
        sc.frame_set(f); sc.render.filepath = os.path.join(OUT, f"test_{f:04d}.png"); bpy.ops.render.render(write_still=True)
else:
    sc.render.filepath = os.path.join(OUT, "f_"); bpy.ops.render.render(animation=True)
print("DONE", LAYER)
