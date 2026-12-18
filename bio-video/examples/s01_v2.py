"""S01 V2「生命苏醒」— Blender 基础层（透明背景 PNG 序列），交给 Fusion 合成。
人体结构：BodyParts3D 真实网格（CC BY 4.0，复用 blender/anatomy/anatomy_cache.blend）。
图层（--layer）：
  body      半透明组织 + 自肾区向外扩散的“点亮”显现（显现前沿带冰蓝光边），镜头推进，结尾除双肾外整体压暗
  particles 蓝色粒子从两侧与纵深飞向皮肤表面采样点，汇聚成人体轮廓（Geometry Nodes）
  mask      仅双肾的白色遮罩，供 Fusion ORGAN_HIGHLIGHT 使用
用法：Blender -b --factory-startup --python s01_v2.py -- --layer body [--test] [--res 1280x720] [--frames 1-240]
"""
import bpy, sys, os, math
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(k, d):
    return argv[argv.index(k) + 1] if k in argv else d
LAYER = opt("--layer", "body"); TEST = "--test" in argv; SHOT = opt("--shot", "S01")   # S01 生命苏醒 / S02 锁定肾脏（同一场景续拍）
RW, RH = map(int, opt("--res", "1280x720").split("x"))
F0, F1 = map(int, opt("--frames", "1-240").split("-"))
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "../../blender/anatomy/anatomy_cache.blend")
OUT = opt("--outdir", os.path.join(HERE, "render", SHOT, LAYER)); os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = RW, RH
sc.render.fps = 30; sc.frame_start, sc.frame_end = F0, F1
sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"          # 线性交给 Fusion 统一调色
sc.render.use_motion_blur = LAYER == "particles"
try: sc.eevee.taa_render_samples = int(opt("--samples", "16" if TEST else "48"))
except Exception: pass
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[1].default_value = 0.0

def hexc(h): h = h.lstrip("#"); return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
CYAN, ICE, GOLD = hexc("36B9D6"), hexc("A8E8F5"), hexc("D8A63A")

def fetch(name):
    with bpy.data.libraries.load(CACHE, link=False) as (src, dst):
        dst.objects = [name] if name in src.objects else []
    if not dst.objects: print("SKIP", name); return None
    o = dst.objects[0]; sc.collection.objects.link(o); o.data.materials.clear(); return o

def subdiv(o, lv=2):
    if o and len(o.data.vertices) < 20000:
        m = o.modifiers.new("s", "SUBSURF"); m.levels = m.render_levels = lv
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier=m.name)

names = ["skin", "bones", "kidney_R", "kidney_L", "aorta", "ivc", "renal_art", "iliac_art", "iliac_vein", "ureter",
         "adrenal", "bladder", "liver", "heart", "lungs"]
OB = {n: fetch(n) for n in names}
for n in ("kidney_R", "kidney_L", "aorta", "ivc", "renal_art", "ureter", "adrenal"): subdiv(OB[n], 2 if "kidney" in n else 1)
for o in OB.values():
    if o:
        for p in o.data.polygons: p.use_smooth = True

def centroid(o):
    vs = [o.matrix_world @ v.co for v in o.data.vertices]; return sum(vs, Vector()) / len(vs)
KC = (centroid(OB["kidney_R"]) + centroid(OB["kidney_L"])) / 2

# ---------- 显现控制：一个空物体，其缩放 = 显现半径（m），材质用其物体坐标的长度判断内外 ----------
rev = bpy.data.objects.new("REVEAL", None); sc.collection.objects.link(rev); rev.location = KC
def key_scale(o, pairs):
    for f, v in pairs:
        o.scale = (v, v, v); o.keyframe_insert("scale", frame=f)
key_scale(rev, [(1, .001), (118, .001), (190, 1.25), (240, 1.4)] if SHOT == "S01" else [(1, 1.4)])

def fac_nodes(nt, name, pairs):
    """材质内可关键帧的系数节点。"""
    v = nt.nodes.new("ShaderNodeValue"); v.name = name
    for f, x in pairs:
        v.outputs[0].default_value = x; v.outputs[0].keyframe_insert("default_value", frame=f)
    return v

def tissue(name, col, alpha, rim, edge=True, dim=True, base_emit=0.0, reveal=True, edge_k=1.0):
    """半透明组织：菲涅尔边缘光 + 透明；alpha × 显现 × 压暗；显现前沿冰蓝光带。"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial")
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = .35
    pw = N.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 1.6; L.new(lw.outputs["Facing"], pw.inputs[0])
    # 颜色：主体色 → 边缘冰蓝
    em = N.new("ShaderNodeEmission"); mixc = N.new("ShaderNodeMix"); mixc.data_type = "RGBA"
    mixc.inputs["A"].default_value = (*col, 1); mixc.inputs["B"].default_value = (*ICE, 1); L.new(pw.outputs[0], mixc.inputs["Factor"])
    L.new(mixc.outputs["Result"], em.inputs["Color"])
    st = N.new("ShaderNodeMath"); st.operation = "MULTIPLY_ADD"; st.inputs[1].default_value = rim; st.inputs[2].default_value = .25 + base_emit
    L.new(pw.outputs[0], st.inputs[0]); L.new(st.outputs[0], em.inputs["Strength"])
    # alpha = (base + rim*facing) × reveal × dim
    a = N.new("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"; a.inputs[1].default_value = alpha * 2.2; a.inputs[2].default_value = alpha * .35
    L.new(pw.outputs[0], a.inputs[0]); cur = a.outputs[0]
    if reveal:
        tc = N.new("ShaderNodeTexCoord"); tc.object = rev
        ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; L.new(tc.outputs["Object"], ln.inputs[0])
        mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
        mr.inputs["From Min"].default_value = 1.0; mr.inputs["From Max"].default_value = .82
        L.new(ln.outputs["Value"], mr.inputs["Value"])
        mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; L.new(cur, mul.inputs[0]); L.new(mr.outputs["Result"], mul.inputs[1]); cur = mul.outputs[0]
        if edge:   # 显现前沿光带：|len-0.93| 小于 0.07 时发光
            d = N.new("ShaderNodeMath"); d.operation = "SUBTRACT"; d.inputs[1].default_value = .93; L.new(ln.outputs["Value"], d.inputs[0])
            ab = N.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; L.new(d.outputs[0], ab.inputs[0])
            bd = N.new("ShaderNodeMapRange"); bd.inputs["From Min"].default_value = .07; bd.inputs["From Max"].default_value = 0
            L.new(ab.outputs[0], bd.inputs["Value"])
            em2 = N.new("ShaderNodeEmission"); em2.inputs["Color"].default_value = (*ICE, 1)
            s2 = N.new("ShaderNodeMath"); s2.operation = "MULTIPLY"; s2.inputs[1].default_value = 1.6 * edge_k; L.new(bd.outputs["Result"], s2.inputs[0])
            L.new(s2.outputs[0], em2.inputs["Strength"])
            ad = N.new("ShaderNodeAddShader"); L.new(em.outputs[0], ad.inputs[0]); L.new(em2.outputs[0], ad.inputs[1]); shader = ad.outputs[0]
            ea = N.new("ShaderNodeMath"); ea.operation = "MAXIMUM"; L.new(cur, ea.inputs[0])
            eb = N.new("ShaderNodeMath"); eb.operation = "MULTIPLY"; eb.inputs[1].default_value = .45 * edge_k; L.new(bd.outputs["Result"], eb.inputs[0])
            L.new(eb.outputs[0], ea.inputs[1]); cur = ea.outputs[0]
        else: shader = em.outputs[0]
    else: shader = em.outputs[0]
    if dim:
        dv = fac_nodes(nt, "DIM", [(1, 1.0), (185, 1.0), (235, .28)] if SHOT == "S01" else [(1, .28), (60, .12), (240, .07)])
        mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; L.new(cur, mul.inputs[0]); L.new(dv.outputs[0], mul.inputs[1]); cur = mul.outputs[0]
    cl = N.new("ShaderNodeMath"); cl.operation = "MINIMUM"; cl.inputs[1].default_value = 1.0; L.new(cur, cl.inputs[0])
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    L.new(cl.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(shader, mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
    m.surface_render_method = "BLENDED"; m.use_backface_culling = False
    return m

def kidney_mat():
    """肾脏：真实组织色（带次表面）+ 青蓝边缘辉光；随显现出现，不压暗。"""
    m = bpy.data.materials.new("kidney"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]
    for k, v in (("Base Color", (.45, .12, .10, 1)), ("Roughness", .58), ("Subsurface Weight", .45), ("Subsurface Scale", .004),
                 ("Coat Weight", .12), ("Coat Roughness", .4), ("Specular IOR Level", .3), ("Emission Color", (*CYAN, 1))):
        if k in b.inputs: b.inputs[k].default_value = v
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = .3
    gl = fac_nodes(nt, "GLOW", [(1, 0), (175, 0), (235, .8)] if SHOT == "S01" else [(1, .8), (90, .55), (240, .35)])   # 辉光收敛，保留肾组织本色
    mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L.new(lw.outputs["Facing"], mu.inputs[0]); L.new(gl.outputs[0], mu.inputs[1])
    L.new(mu.outputs[0], b.inputs["Emission Strength"])
    tco = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 180; nz.inputs["Detail"].default_value = 8
    L.new(tco.outputs["Object"], nz.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .35; bp.inputs["Distance"].default_value = .0012
    nzc = N.new("ShaderNodeTexNoise"); nzc.inputs["Scale"].default_value = 70; nzc.inputs["Detail"].default_value = 6
    L.new(tco.outputs["Object"], nzc.inputs["Vector"])
    mot = N.new("ShaderNodeMix"); mot.data_type = "RGBA"; mot.inputs["A"].default_value = (.36, .08, .07, 1); mot.inputs["B"].default_value = (.52, .16, .13, 1)
    L.new(nzc.outputs["Fac"], mot.inputs["Factor"]); L.new(mot.outputs["Result"], b.inputs["Base Color"])
    L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    if SHOT == "S02":   # 局部暗红炎症信号：大尺度噪波取高值区，随时间出现，叠加到基色与自发光
        nz2 = N.new("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = 55; nz2.inputs["Detail"].default_value = 3
        L.new(tco.outputs["Object"], nz2.inputs["Vector"])
        cr = N.new("ShaderNodeMapRange"); cr.inputs["From Min"].default_value = .68; cr.inputs["From Max"].default_value = .76
        L.new(nz2.outputs["Fac"], cr.inputs["Value"])
        inf = fac_nodes(nt, "INFLAM", [(1, 0), (110, 0), (170, 1), (240, 1)])
        im = N.new("ShaderNodeMath"); im.operation = "MULTIPLY"; L.new(cr.outputs["Result"], im.inputs[0]); L.new(inf.outputs[0], im.inputs[1])
        mc = N.new("ShaderNodeMix"); mc.data_type = "RGBA"; L.new(mot.outputs["Result"], mc.inputs["A"]); mc.inputs["B"].default_value = (.16, .01, .02, 1)
        L.new(im.outputs[0], mc.inputs["Factor"]); L.new(mc.outputs["Result"], b.inputs["Base Color"])
        ec = N.new("ShaderNodeMix"); ec.data_type = "RGBA"; ec.inputs["A"].default_value = (*CYAN, 1); ec.inputs["B"].default_value = (.40, .02, .04, 1)
        L.new(im.outputs[0], ec.inputs["Factor"]); L.new(ec.outputs["Result"], b.inputs["Emission Color"])
        ad = N.new("ShaderNodeMath"); ad.operation = "MULTIPLY_ADD"; ad.inputs[1].default_value = .9
        L.new(im.outputs[0], ad.inputs[0]); L.new(mu.outputs[0], ad.inputs[2]); L.new(ad.outputs[0], b.inputs["Emission Strength"])
    tc = N.new("ShaderNodeTexCoord"); tc.object = rev
    ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; L.new(tc.outputs["Object"], ln.inputs[0])
    mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; mr.inputs["From Min"].default_value = 1.0; mr.inputs["From Max"].default_value = .8
    L.new(ln.outputs["Value"], mr.inputs["Value"]); L.new(mr.outputs["Result"], b.inputs["Alpha"])
    m.surface_render_method = "DITHERED"; m.use_backface_culling = True   # 抖动透明：避免混合排序造成的碎面
    return m

def flat(name, col, strength=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes
    for n in list(N): N.remove(n)
    e = N.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*col, 1); e.inputs["Strength"].default_value = strength
    o = N.new("ShaderNodeOutputMaterial"); m.node_tree.links.new(e.outputs[0], o.inputs[0]); return m

def holdout():
    m = bpy.data.materials.new("holdout"); m.use_nodes = True; N = m.node_tree.nodes
    for n in list(N): N.remove(n)
    h = N.new("ShaderNodeHoldout"); o = N.new("ShaderNodeOutputMaterial"); m.node_tree.links.new(h.outputs[0], o.inputs[0]); return m

def assign(o, m):
    if o: o.data.materials.clear(); o.data.materials.append(m)

# ---------- 皮肤：先由粒子勾勒，随后整体淡入（不受显现球约束），结尾压暗 ----------
def skin_mat():
    m = tissue("skin", hexc("0B2B50"), .10, 1.4, edge=False, dim=False, reveal=False)
    nt = m.node_tree; N = nt.nodes; L = nt.links
    mx = [n for n in N if n.type == "MIX_SHADER"][0]; src = mx.inputs[0].links[0].from_socket
    fv = fac_nodes(nt, "SKIN_FADE", [(1, 0), (105, 0), (150, 1), (185, 1), (235, .35)] if SHOT == "S01" else [(1, .35), (60, .1), (240, .04)])
    mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L.new(src, mu.inputs[0]); L.new(fv.outputs[0], mu.inputs[1]); L.new(mu.outputs[0], mx.inputs[0])
    return m

# ---------- 蓝色粒子（Geometry Nodes）：皮肤表面采样 → 从两侧/纵深飞入汇聚 ----------
def particles(src):
    ob = bpy.data.objects.new("PARTICLES_BLUE", bpy.data.meshes.new("p")); sc.collection.objects.link(ob)
    mod = ob.modifiers.new("gn", "NODES"); ng = bpy.data.node_groups.new("conv", "GeometryNodeTree"); mod.node_group = ng
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes; L = ng.links
    oi = N.new("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = src; oi.transform_space = "RELATIVE"
    ds = N.new("GeometryNodeDistributePointsOnFaces"); ds.distribute_method = "RANDOM"; ds.inputs["Density"].default_value = 1400
    L.new(oi.outputs["Geometry"], ds.inputs["Mesh"])
    pos = N.new("GeometryNodeInputPosition")
    rv = N.new("FunctionNodeRandomValue"); rv.data_type = "FLOAT_VECTOR"
    rv.inputs["Min"].default_value = (-1, -1, -1); rv.inputs["Max"].default_value = (1, 1, 1); rv.inputs["Seed"].default_value = 3
    sc_ = N.new("ShaderNodeVectorMath"); sc_.operation = "MULTIPLY"; sc_.inputs[1].default_value = (2.6, 2.4, 1.1)
    L.new(rv.outputs["Value"], sc_.inputs[0])
    bias = N.new("ShaderNodeVectorMath"); bias.operation = "ADD"; bias.inputs[1].default_value = (0, -.9, 0)   # 偏向镜头侧（纵深）
    L.new(sc_.outputs[0], bias.inputs[0])
    start = N.new("ShaderNodeVectorMath"); start.operation = "ADD"; L.new(pos.outputs[0], start.inputs[0]); L.new(bias.outputs[0], start.inputs[1])
    dl = N.new("FunctionNodeRandomValue"); dl.data_type = "FLOAT"; dl.inputs["Min"].default_value = 0; dl.inputs["Max"].default_value = 45; dl.inputs["Seed"].default_value = 7
    t = N.new("GeometryNodeInputSceneTime")
    a0 = N.new("ShaderNodeMath"); a0.operation = "ADD"; a0.inputs[1].default_value = 52; L.new(dl.outputs["Value"], a0.inputs[0])
    a1 = N.new("ShaderNodeMath"); a1.operation = "ADD"; a1.inputs[1].default_value = 118; L.new(dl.outputs["Value"], a1.inputs[0])
    mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
    L.new(t.outputs["Frame"], mr.inputs["Value"]); L.new(a0.outputs[0], mr.inputs["From Min"]); L.new(a1.outputs[0], mr.inputs["From Max"])
    mix = N.new("ShaderNodeMix"); mix.data_type = "VECTOR"
    L.new(mr.outputs["Result"], mix.inputs["Factor"]); L.new(start.outputs[0], mix.inputs[4]); L.new(pos.outputs[0], mix.inputs[5])
    sp = N.new("GeometryNodeSetPosition"); L.new(ds.outputs["Points"], sp.inputs["Geometry"]); L.new(mix.outputs[1], sp.inputs["Position"])
    # 尺寸：出现时淡入，汇聚后渐隐至残留微光
    sz0 = N.new("ShaderNodeMapRange"); L.new(t.outputs["Frame"], sz0.inputs["Value"])
    L.new(a0.outputs[0], sz0.inputs["From Min"]); sz0.inputs["To Min"].default_value = 0; sz0.inputs["To Max"].default_value = 1
    a0b = N.new("ShaderNodeMath"); a0b.operation = "ADD"; a0b.inputs[1].default_value = 12; L.new(a0.outputs[0], a0b.inputs[0]); L.new(a0b.outputs[0], sz0.inputs["From Max"])
    sz1 = N.new("ShaderNodeMapRange"); L.new(t.outputs["Frame"], sz1.inputs["Value"])
    sz1.inputs["From Min"].default_value = 150; sz1.inputs["From Max"].default_value = 200; sz1.inputs["To Min"].default_value = 1; sz1.inputs["To Max"].default_value = .12
    rs = N.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"; rs.inputs["Min"].default_value = .5; rs.inputs["Max"].default_value = 1.5; rs.inputs["Seed"].default_value = 11
    m1 = N.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; L.new(sz0.outputs["Result"], m1.inputs[0]); L.new(sz1.outputs["Result"], m1.inputs[1])
    m2 = N.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; L.new(m1.outputs[0], m2.inputs[0]); L.new(rs.outputs["Value"], m2.inputs[1])
    ico = N.new("GeometryNodeMeshIcoSphere"); ico.inputs["Radius"].default_value = .0042; ico.inputs["Subdivisions"].default_value = 1
    inst = N.new("GeometryNodeInstanceOnPoints"); L.new(sp.outputs[0], inst.inputs["Points"]); L.new(ico.outputs["Mesh"], inst.inputs["Instance"])
    L.new(m2.outputs[0], inst.inputs["Scale"])
    sm = N.new("GeometryNodeSetMaterial"); sm.inputs["Material"].default_value = flat("p_cyan", CYAN, 6.0)
    L.new(inst.outputs[0], sm.inputs["Geometry"])
    go = N.new("NodeGroupOutput"); L.new(sm.outputs[0], go.inputs[0])
    return ob

# ---------- 图层装配 ----------
TIS = {"bones": (hexc("A8C8DA"), .10, 1.2), "liver": (hexc("6B3C4A"), .10, .9), "heart": (hexc("7A2E3A"), .12, .9),
       "lungs": (hexc("5C8FB0"), .05, .9), "aorta": (hexc("36B9D6"), .55, 1.8), "renal_art": (hexc("36B9D6"), .6, 1.8),
       "iliac_art": (hexc("36B9D6"), .55, 1.8), "ivc": (hexc("4C6FD0"), .55, 1.6), "iliac_vein": (hexc("4C6FD0"), .55, 1.6),
       "ureter": (hexc("A8E8F5"), .30, .8), "adrenal": (hexc("D8A63A"), .35, .8), "bladder": (hexc("A8E8F5"), .12, .8)}
if LAYER == "body":
    assign(OB["skin"], skin_mat())
    for n, (c, a, r) in TIS.items(): assign(OB[n], tissue(n, c, a, r, edge_k=.3 if n == "bones" else 1.0))   # 骨骼细小密集，前沿光带减弱，避免手/面部闪白块
    km = kidney_mat(); assign(OB["kidney_R"], km); assign(OB["kidney_L"], km)
    if SHOT in ("S01", "S02"):   # 肾门血管：S01 第 6 秒起由全息风格渐变为写实动脉红 / 静脉蓝（S02 全程保持），并补上左右肾静脉
        REAL = [(1, 0), (150, 0), (180, 1), (240, 1)] if SHOT == "S01" else [(1, 1), (240, 1)]
        def realistic(m, col, keys=REAL, local=False, fade_out=False):
            nt = m.node_tree; N = nt.nodes; L = nt.links; out = [n for n in N if n.type == "OUTPUT_MATERIAL"][0]
            old = out.inputs[0].links[0].from_socket; b = N.new("ShaderNodeBsdfPrincipled")
            for k, v in (("Base Color", (*col, 1)), ("Roughness", .38), ("Subsurface Weight", .35), ("Subsurface Scale", .002), ("Coat Weight", .35),
                         ("Emission Color", (*ICE, 1))):
                if k in b.inputs: b.inputs[k].default_value = v
            lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = .25
            em = N.new("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = .35; L.new(lw.outputs["Fresnel"], em.inputs[0]); L.new(em.outputs[0], b.inputs["Emission Strength"])
            mx = N.new("ShaderNodeMixShader"); fk = fac_nodes(nt, "REAL", keys); fac = fk.outputs[0]
            if local:   # 仅肾门高度附近写实，向上下渐回全息风格（避免露出模型截断端）
                gp = N.new("ShaderNodeNewGeometry"); sx = N.new("ShaderNodeSeparateXYZ"); L.new(gp.outputs["Position"], sx.inputs[0])
                dz = N.new("ShaderNodeMath"); dz.operation = "SUBTRACT"; dz.inputs[1].default_value = KC.z; L.new(sx.outputs["Z"], dz.inputs[0])
                az = N.new("ShaderNodeMath"); az.operation = "ABSOLUTE"; L.new(dz.outputs[0], az.inputs[0])
                mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; mr.inputs["From Min"].default_value = .06; mr.inputs["From Max"].default_value = .12
                mr.inputs["To Min"].default_value = 1; mr.inputs["To Max"].default_value = 0; L.new(az.outputs[0], mr.inputs["Value"])
                mm = N.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; L.new(fac, mm.inputs[0]); L.new(mr.outputs["Result"], mm.inputs[1]); fac = mm.outputs[0]
            new = b.outputs[0]
            if fade_out: new = N.new("ShaderNodeBsdfTransparent").outputs[0]
            L.new(fac, mx.inputs[0]); L.new(old, mx.inputs[1]); L.new(new, mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
            m.surface_render_method = "DITHERED"; return m
        ART, VEIN = (.40, .025, .035), (.05, .07, .24)
        for n, col in (("aorta", ART), ("ivc", VEIN)):
            if OB[n]: realistic(OB[n].active_material, col, local=True)
        if OB["renal_art"]: realistic(OB["renal_art"].active_material, ART, fade_out=True)   # 模型自带的肾动脉为截断短段：淡出，改用下方重建的完整肾动脉
        def band(o, z, tol=.004):
            vs = [o.matrix_world @ v.co for v in o.data.vertices if abs((o.matrix_world @ v.co).z - z) < tol]
            return sum(vs, Vector()) / len(vs), min(v.y for v in vs)
        def hilum(o):
            vs = [o.matrix_world @ v.co for v in o.data.vertices]; c = sum(vs, Vector()) / len(vs)
            med = min([v for v in vs if abs(v.z - c.z) < .008], key=lambda v: abs(v.x)); return c.lerp(med, .72)
        vm = bpy.data.materials.new("renal_vein"); vm.use_nodes = True; vb = vm.node_tree.nodes["Principled BSDF"]
        out = [n for n in vm.node_tree.nodes if n.type == "OUTPUT_MATERIAL"][0]
        tr = vm.node_tree.nodes.new("ShaderNodeBsdfTransparent"); hold = vm.node_tree.nodes.new("ShaderNodeMixShader")
        vm.node_tree.links.new(tr.outputs[0], out.inputs[0])   # 占位，下方 realistic() 以透明为“旧”着色器实现淡入
        realistic(vm, VEIN)
        am = bpy.data.materials.new("renal_artery"); am.use_nodes = True; _o = [n for n in am.node_tree.nodes if n.type == "OUTPUT_MATERIAL"][0]
        am.node_tree.links.new(am.node_tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0], _o.inputs[0]); realistic(am, ART)
        def vessel(name, pts, r, mat=None):
            cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 6; cu.use_fill_caps = True
            sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1); sp.use_endpoint_u = True; sp.order_u = 4
            for i, p_ in enumerate(pts): sp.points[i].co = (*p_, 1)
            o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); cu.materials.append(mat or vm); return o
        for side, kn in (("L", "kidney_L"), ("R", "kidney_R")):
            H = hilum(OB[kn]); ic, _ = band(OB["ivc"], H.z); Hv = H + Vector((0, -.006, -.002))
            if side == "L":
                ac, af = band(OB["aorta"], H.z)
                pts = [ic, ic + Vector((.006, -.005, .002)), Vector((ac.x, af - .0065, H.z + .003)), Hv.lerp(Vector((ac.x, af, H.z)), .45) + Vector((0, -.007, -.003)), Hv + Vector((-.009, -.003, -.001)), Hv]
                r = .0042
            else:
                pts = [ic, ic.lerp(Hv, .35) + Vector((0, -.005, -.002)), ic.lerp(Hv, .7) + Vector((0, -.004, -.003)), Hv + Vector((.006, -.001, -.001)), Hv]; r = .005
            vessel("renal_vein_" + side, pts, r)
            sgn = 1 if side == "L" else -1
            # 肾动脉：自主动脉侧壁发出，走在肾静脉后方（右侧经下腔静脉后方），入肾门后分为前、后支
            ac, af = band(OB["aorta"], H.z + .012); Ha = H + Vector((0, .004, .004))
            st = ac + Vector((sgn * .006, .003, 0))
            vessel("renal_artery_" + side, [ac, st, st.lerp(Ha, .4) + Vector((0, .007, .004)), st.lerp(Ha, .8) + Vector((0, .006, .001)), Ha], .0034, am)
            for dy in (-.004, .005):
                vessel(f"renal_artery_{side}_br{dy:+.3f}", [Ha, Ha + Vector((sgn * .004, dy * .5, .003)), Ha + Vector((sgn * .009, dy, .006))], .0021, am)
            for dz in (.009, -.009):   # 肾门内的分支
                vessel(f"renal_vein_{side}_br{dz:+.3f}", [Hv, Hv + Vector((sgn * .004, .002, dz * .5)), Hv + Vector((sgn * .009, .004, dz))], .0026)
elif LAYER == "particles":
    hm = holdout()
    for o in OB.values():
        if o: o.hide_render = True
    particles(OB["skin"])
else:  # mask
    for n, o in OB.items():
        if o and not n.startswith("kidney"): o.hide_render = True
    wm = flat("white", (1, 1, 1), 1.0); assign(OB["kidney_R"], wm); assign(OB["kidney_L"], wm)

# ---------- 灯光（肾脏用的 Principled 需要）----------
def area(name, loc, rot, energy, size, col):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.size = size; l.color = col
    o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]; sc.collection.objects.link(o)
area("key", (-1.6, -2.4, 2.2), (60, 0, -35), 220, 2.0, (1, .95, .9))
area("rim", (1.0, 1.8, 1.6), (-60, 0, 150), 420, 1.5, ICE)

# ---------- 镜头：双肾中点始终位于画面中心（与 Fusion 中金色光点位置一致）；结尾机位 = S02 开头 ----------
cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt); tgt.location = KC
tc = cam.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
cd.lens = 40; cd.dof.use_dof = False; cd.dof.focus_object = tgt; cd.clip_start = .01   # 半透明表面不写深度，EEVEE 景深会误糊；景深在 Fusion 中处理
S02_START = (KC.x + .20, KC.y - 1.15, KC.z + .09)
if SHOT == "S01":
    for f, loc, fs in ((1, (KC.x, -4.9, KC.z), 11), (120, (KC.x + .02, -4.3, KC.z + .01), 11), (240, S02_START, 3.2)):
        cam.location = loc; cam.keyframe_insert("location", frame=f); cd.dof.aperture_fstop = fs; cd.dof.keyframe_insert("aperture_fstop", frame=f)
else:
    KL = centroid(OB["kidney_L"])
    def around(d, az, el):   # 以左肾为中心的球面机位
        return Vector((KL.x + d * math.sin(az) * math.cos(el), KL.y - d * math.cos(az) * math.cos(el), KL.z + d * math.sin(el)))
    v = Vector((.62, -.76, .18)).normalized()
    seq = [(1, Vector(S02_START), KC), (60, Vector(S02_START).lerp(KC, .35), KC.lerp(KL, .5)),
           (110, around(.34, math.radians(12), math.radians(6)), KL), (165, around(.24, math.radians(34), math.radians(9)), KL),
           (200, KL + v * .17, KL), (222, KL + v * .11, KL), (234, KL + v * .075, KL), (240, KL + v * .058, KL)]   # 停在皮质表面附近，冲入由 Fusion 径向模糊完成
    for f, loc, tg in seq:
        cam.location = loc; cam.keyframe_insert("location", frame=f); tgt.location = tg; tgt.keyframe_insert("location", frame=f)
    cd.lens = 40; cd.keyframe_insert("lens", frame=160); cd.lens = 30; cd.keyframe_insert("lens", frame=240); cd.clip_start = .001
with open(os.path.join(HERE, "render", SHOT, "camera_end.txt"), "w") as fp:
    fp.write(f"S02_START={tuple(round(x, 4) for x in S02_START)}\nTARGET={tuple(round(x, 4) for x in KC)}\nLENS=40\n")

if TEST:
    for f in ((1, 60, 90, 120, 150, 180, 210, 240) if SHOT == "S01" else (1, 60, 110, 165, 200, 225, 238)):
        if F0 <= f <= F1:
            sc.frame_set(f); sc.render.filepath = os.path.join(OUT, f"test_{f:04d}.png"); bpy.ops.render.render(write_still=True)
else:
    sc.render.filepath = os.path.join(OUT, "f_"); bpy.ops.render.render(animation=True)
print("DONE", LAYER)
