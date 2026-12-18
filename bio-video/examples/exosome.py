"""可复用的外泌体模型（半径 1 的主模型集合，用集合实例化复制）：
脂质双层（两层同心壳，外层有磷脂头基纹理）、表面四跨膜蛋白（CD63/CD81/CD9 类，4 螺旋束）、腔内 RNA 货物。"""
import bpy, bmesh, math, random
from mathutils import Vector
from v2common import principled, emit, CYAN, ICE, GOLD

def _sphere(name, r, coll, seg=64):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); coll.objects.link(o); return o

def _tetraspanin_mesh():
    bm = bmesh.new()
    for i in range(4):   # 4 条跨膜螺旋，轻微扭转成束
        a = i * math.pi / 2; c = Vector((math.cos(a) * .022, math.sin(a) * .022, 0))
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=.014, radius2=.014, depth=.16)
        bmesh.ops.translate(bm, verts=r["verts"], vec=c + Vector((0, 0, .03)))
    r = bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=8, radius=.034)   # 胞外大环（EC2）
    bmesh.ops.translate(bm, verts=r["verts"], vec=Vector((0, 0, .12)))
    me = bpy.data.meshes.new("tspan"); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me

def build(seed=5, n_markers=40, cargo="rna", ligand=False):
    rnd = random.Random(seed)
    coll = bpy.data.collections.new("EXO_MASTER")
    outer = _sphere("exo_outer", 1.0, coll); inner = _sphere("exo_inner", .9, coll, 48)
    m_out = principled("ExoOuter", (.06, .2, .28), rough=.35, coat=.4, rim_col=ICE, rim=.9, alpha=.16, alpha_rim=.35)
    # 磷脂头基：Voronoi 细点凹凸
    nt = m_out.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 90; tc = N.new("ShaderNodeTexCoord"); L.new(tc.outputs["Object"], vo.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .5; L.new(vo.outputs["Distance"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    outer.data.materials.append(m_out)
    inner.data.materials.append(principled("ExoInner", (.04, .12, .2), rough=.5, rim_col=CYAN, rim=.4, alpha=.05, alpha_rim=.2))
    # 四跨膜蛋白：Geometry Nodes 在外壳上随机分布并沿法线对齐
    ts = bpy.data.objects.new("tspan_proto", _tetraspanin_mesh()); coll.objects.link(ts); ts.hide_render = True; ts.hide_viewport = True
    ts.data.materials.append(principled("Tetraspanin", (.55, .75, .85), rough=.3, rim_col=ICE, rim=1.6))
    holder = bpy.data.objects.new("exo_markers", bpy.data.meshes.new("mk")); coll.objects.link(holder)
    gm = holder.modifiers.new("GN", "NODES"); ng = bpy.data.node_groups.new("markers", "GeometryNodeTree"); gm.node_group = ng
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    oi = N.new("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = outer; oi.transform_space = "RELATIVE"
    ds = N.new("GeometryNodeDistributePointsOnFaces"); ds.distribute_method = "POISSON"
    ds.inputs["Distance Min"].default_value = .22; ds.inputs["Density Max"].default_value = n_markers / 12.5; ds.inputs["Seed"].default_value = seed
    L.new(oi.outputs["Geometry"], ds.inputs["Mesh"])
    al = N.new("FunctionNodeAlignRotationToVector"); al.axis = "Z"; L.new(ds.outputs["Normal"], al.inputs["Vector"])
    ti = N.new("GeometryNodeObjectInfo"); ti.inputs["Object"].default_value = ts
    ip = N.new("GeometryNodeInstanceOnPoints"); L.new(ds.outputs["Points"], ip.inputs["Points"]); L.new(ti.outputs["Geometry"], ip.inputs["Instance"])
    L.new(al.outputs["Rotation"], ip.inputs["Rotation"])
    rs = N.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"; rs.inputs["Min"].default_value = .8; rs.inputs["Max"].default_value = 1.25
    L.new(rs.outputs["Value"], ip.inputs["Scale"])
    go = N.new("NodeGroupOutput"); L.new(ip.outputs["Instances"], go.inputs[0])
    # RNA 货物：腔内卷曲短链（暖色自发光）
    if ligand:   # 工程化：表面靶向肽（金色短链）
        lg = bpy.data.objects.new("lig_holder", bpy.data.meshes.new("lg")); coll.objects.link(lg)
        g2 = lg.modifiers.new("GN", "NODES"); g2.node_group = ng.copy(); n2 = g2.node_group.nodes
        n2["Distribute Points on Faces"].inputs["Seed"].default_value = seed + 99
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=.03, radius2=.012, depth=.2, location=(0, 0, .1))
        lp = bpy.context.object; lp.name = "lig_proto"; bpy.context.scene.collection.objects.unlink(lp); coll.objects.link(lp); lp.hide_render = True
        lp.data.materials.append(emit("Ligand", GOLD, 3.5))
        n2["Object Info.001"].inputs["Object"].default_value = lp
    if cargo == "sirna":   # siRNA：21 bp 短双链（两条缠绕的短螺旋）
        m_si = emit("siRNA", GOLD, 4.0)
        for k in range(9):
            c = Vector((rnd.uniform(-.45, .45), rnd.uniform(-.45, .45), rnd.uniform(-.45, .45))); ax = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized()
            e1 = ax.orthogonal().normalized(); e2 = ax.cross(e1)
            for strand in (0, 1):
                pts = [c + ax * (t * .012 - .12) + (e1 * math.cos(t * .6 + strand * math.pi) + e2 * math.sin(t * .6 + strand * math.pi)) * .03 for t in range(21)]
                cu = bpy.data.curves.new(f"si{k}{strand}", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .008; cu.bevel_resolution = 2
                sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1); sp.use_endpoint_u = True; sp.order_u = 4
                for i, q in enumerate(pts): sp.points[i].co = (*q, 1)
                o = bpy.data.objects.new(f"si{k}{strand}", cu); coll.objects.link(o); cu.materials.append(m_si)
        return coll
    m_rna = emit("RNA", (1.0, .55, .35), 2.2)
    for k in range(6):
        p = Vector((rnd.uniform(-.4, .4), rnd.uniform(-.4, .4), rnd.uniform(-.4, .4))); pts = []
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized()
        for j in range(26):
            d = (d + Vector((rnd.uniform(-.7, .7), rnd.uniform(-.7, .7), rnd.uniform(-.7, .7)))).normalized()
            p = p + d * .045
            if p.length > .7: p = p.normalized() * .7; d = -d
            pts.append(p.copy())
        cu = bpy.data.curves.new(f"rna{k}", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .016; cu.bevel_resolution = 2
        sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1); sp.use_endpoint_u = True; sp.order_u = 4
        for i, q in enumerate(pts): sp.points[i].co = (*q, 1)
        o = bpy.data.objects.new(f"rna{k}", cu); coll.objects.link(o); cu.materials.append(m_rna)
    return coll

def instance(sc, coll, name, loc, r, rot=None):
    e = bpy.data.objects.new(name, None); e.instance_type = "COLLECTION"; e.instance_collection = coll
    sc.collection.objects.link(e); e.location = loc; e.scale = (r, r, r)
    if rot: e.rotation_euler = rot
    return e
