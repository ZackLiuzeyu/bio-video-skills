"""V2 中段镜头（S05–S16）共用的 Blender 工具：场景、配色、材质、照片面板、镜头、背景合成（Blender 合成器直接出成片 PNG，无需 Resolve 渲染弹窗）。"""
import bpy, bmesh, sys, os, math, random
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(k, d): return argv[argv.index(k) + 1] if k in argv else d
TEST = "--test" in argv
PREVIEW = "--preview" in argv          # 预览：540p、低采样，直接出 mp4，供确认后再正式渲染
RW, RH = map(int, opt("--res", "960x540" if PREVIEW else "1920x1080").split("x"))
V2 = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PHOTOS = os.path.join(V2, "photos")

def hexc(h): h = h.lstrip("#"); return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
NAVY, NAVY2, CYAN, ICE, GOLD = hexc("071A33"), hexc("0B2B50"), hexc("36B9D6"), hexc("A8E8F5"), hexc("D8A63A")
RED = (.55, .04, .05)

def scene(end, samples=48):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = RW, RH
    sc.render.fps = 30; sc.frame_start, sc.frame_end = 1, end
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    try: sc.eevee.taa_render_samples = 8 if PREVIEW else 16 if TEST else samples
    except Exception: pass
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bgn = w.node_tree.nodes["Background"]; bgn.inputs[0].default_value = (*NAVY, 1); bgn.inputs[1].default_value = 1.0
    return sc

def keyval(nt, name, keys):
    v = nt.nodes.new("ShaderNodeValue"); v.label = name
    for f, x in keys: v.outputs[0].default_value = x; v.outputs[0].keyframe_insert("default_value", frame=f)
    return v

def emit(name, col, strength, alpha_keys=None, blend=True):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    o = N.new("ShaderNodeOutputMaterial"); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = strength
    if alpha_keys:
        tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); k = keyval(nt, "A", alpha_keys)
        L.new(k.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs[0])
        m.surface_render_method = "BLENDED" if blend else "DITHERED"
    else: L.new(e.outputs[0], o.inputs[0])
    return m

def principled(name, base, rough=.4, sss=0.0, coat=.2, rim_col=None, rim=0.0, alpha=None, ior_level=.5, alpha_rim=.6):
    """Principled + 菲涅尔边缘自发光（统一的“医学可视化”质感）；alpha<1 时用抖动透明（写深度，景深正确）。"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    for k, v in (("Base Color", (*base, 1)), ("Roughness", rough), ("Subsurface Weight", sss), ("Subsurface Scale", .05),
                 ("Coat Weight", coat), ("Specular IOR Level", ior_level)):
        if k in b.inputs: b.inputs[k].default_value = v
    if rim_col:
        b.inputs["Emission Color"].default_value = (*rim_col, 1)
        lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .3
        mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = rim
        L.new(lw.outputs["Fresnel"], mu.inputs[0]); L.new(mu.outputs[0], b.inputs["Emission Strength"])
        if alpha is not None:
            al = N.new("ShaderNodeMath"); al.operation = "MULTIPLY_ADD"; al.inputs[1].default_value = alpha_rim; al.inputs[2].default_value = alpha
            L.new(lw.outputs["Fresnel"], al.inputs[0]); L.new(al.outputs[0], b.inputs["Alpha"]); m.surface_render_method = "DITHERED"
    elif alpha is not None:
        b.inputs["Alpha"].default_value = alpha; m.surface_render_method = "DITHERED"
    return m

def photo_panel(sc, name, file, height, loc, rot=(90, 0, 0), alpha_keys=None, edge=ICE, bright=1.0):
    """团队照片 → 3D 面板（自发光贴图 + 细边框光），可做纵深视差。"""
    img = bpy.data.images.load(os.path.join(PHOTOS, file)); w, h = img.size; asp = w / h
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object; o.name = name; o.scale = (height * asp, height, 1)
    m = bpy.data.materials.new("M_" + name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    out = N.new("ShaderNodeOutputMaterial"); tx = N.new("ShaderNodeTexImage"); tx.image = img
    e = N.new("ShaderNodeEmission"); e.inputs[1].default_value = bright; L.new(tx.outputs[0], e.inputs[0])
    # 边框光：UV 距边缘
    uv = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs["UV"], sp.inputs[0])
    def edge_d(c):
        a = N.new("ShaderNodeMath"); a.operation = "SUBTRACT"; a.inputs[0].default_value = .5; L.new(c, a.inputs[1])
        b_ = N.new("ShaderNodeMath"); b_.operation = "ABSOLUTE"; L.new(a.outputs[0], b_.inputs[0]); return b_
    mx_ = N.new("ShaderNodeMath"); mx_.operation = "MAXIMUM"; L.new(edge_d(sp.outputs["X"]).outputs[0], mx_.inputs[0]); L.new(edge_d(sp.outputs["Y"]).outputs[0], mx_.inputs[1])
    band = N.new("ShaderNodeMapRange"); band.inputs["From Min"].default_value = .493; band.inputs["From Max"].default_value = .5; L.new(mx_.outputs[0], band.inputs["Value"])
    ee = N.new("ShaderNodeEmission"); ee.inputs[0].default_value = (*edge, 1); ee.inputs[1].default_value = 3.0
    ms = N.new("ShaderNodeMixShader"); L.new(band.outputs["Result"], ms.inputs[0]); L.new(e.outputs[0], ms.inputs[1]); L.new(ee.outputs[0], ms.inputs[2])
    if alpha_keys:
        tr = N.new("ShaderNodeBsdfTransparent"); m2 = N.new("ShaderNodeMixShader"); k = keyval(nt, "A", alpha_keys)
        L.new(k.outputs[0], m2.inputs[0]); L.new(tr.outputs[0], m2.inputs[1]); L.new(ms.outputs[0], m2.inputs[2]); L.new(m2.outputs[0], out.inputs[0])
        m.surface_render_method = "BLENDED"
    else: L.new(ms.outputs[0], out.inputs[0])
    o.data.materials.append(m); return o

def camera(sc, lens=35, fstop=None):
    cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt)
    tc = cam.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
    cd.lens = lens; cd.clip_start = .005
    if fstop: cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = fstop
    return cam, tgt

def keys(cam, tgt, seq):
    """seq: (frame, cam_loc, tgt_loc[, lens][, fstop])"""
    for k in seq:
        f, c, t = k[:3]; cam.location = c; cam.keyframe_insert("location", frame=f); tgt.location = t; tgt.keyframe_insert("location", frame=f)
        if len(k) > 3 and k[3]: cam.data.lens = k[3]; cam.data.keyframe_insert("lens", frame=f)
        if len(k) > 4 and k[4]: cam.data.dof.aperture_fstop = k[4]; cam.data.dof.keyframe_insert("aperture_fstop", frame=f)

def area(sc, name, loc, rot, energy, size, col):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.size = size; l.color = col
    o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]; sc.collection.objects.link(o); return o

def dust(sc, n, box, col=ICE, size=(.004, .012), strength=3.0, seed=3, drift=.15):
    rnd = random.Random(seed); m = emit("dust", col, strength)
    me = bpy.data.meshes.new("dust_me"); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); bm.to_mesh(me); bm.free(); me.materials.append(m)
    for i in range(n):
        o = bpy.data.objects.new(f"Dust{i}", me); sc.collection.objects.link(o)
        p = Vector([rnd.uniform(*r) for r in box]); o.location = p; o.scale = (rnd.uniform(*size),) * 3
        o.keyframe_insert("location", frame=1); o.location = p + Vector([rnd.uniform(-drift, drift) for _ in range(3)]); o.keyframe_insert("location", frame=sc.frame_end)

def comp_glow(sc, glare=.6, size=.6, vignette=.45, dispersion=.008):
    """Blender 5 合成器：Fog Glow 泛光 + 椭圆暗角 + 轻微色散（与 Fusion 片头的 SoftGlow / 暗角风格一致）。"""
    ng = bpy.data.node_groups.new("Comp", "CompositorNodeTree"); sc.compositing_node_group = ng
    N, L = ng.nodes, ng.links
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = N.new("CompositorNodeRLayers"); out = N.new("NodeGroupOutput")
    gl = N.new("CompositorNodeGlare"); gl.inputs["Type"].default_value = "Fog Glow"; gl.inputs["Quality"].default_value = "High"
    gl.inputs["Threshold"].default_value = .55; gl.inputs["Strength"].default_value = glare; gl.inputs["Size"].default_value = size
    L.new(rl.outputs["Image"], gl.inputs["Image"]); last = gl.outputs["Image"]
    if dispersion:
        ld = N.new("CompositorNodeLensdist"); ld.inputs["Dispersion"].default_value = dispersion; L.new(last, ld.inputs["Image"]); last = ld.outputs["Image"]
    if vignette:
        el = N.new("CompositorNodeEllipseMask"); el.inputs["Size"].default_value = (.92, .86)
        bl = N.new("CompositorNodeBlur"); bl.inputs["Size"].default_value = (RW * .22, RH * .22); L.new(el.outputs["Mask"], bl.inputs["Image"])
        mr = N.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 1 - vignette; mr.inputs["To Max"].default_value = 1
        L.new(bl.outputs["Image"], mr.inputs["Value"])
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1
        L.new(last, mx.inputs[6]); L.new(mr.outputs["Result"], mx.inputs[7]); last = mx.outputs[2]
    L.new(last, out.inputs[0])

def show_from(objs, f_on, f_off=None):
    """按帧切换渲染可见性（用于场景段落切换）。"""
    for o in objs:
        o.hide_render = True; o.keyframe_insert("hide_render", frame=1)
        o.hide_render = False; o.keyframe_insert("hide_render", frame=f_on)
        if f_off: o.hide_render = True; o.keyframe_insert("hide_render", frame=f_off)

def render(sc, out_dir, test_frames):
    os.makedirs(out_dir, exist_ok=True)
    if "--fast-shadows" in argv:   # 性能：只保留最强光源投射阴影；粒子等小物体不投影（运动物体会触发所有光源阴影重算）
        ls = sorted([o for o in sc.objects if o.type == "LIGHT"], key=lambda o: -o.data.energy)
        for o in ls[1:]: o.data.use_shadow = False
        for o in sc.objects:
            if o.type == "MESH" and max(o.dimensions) < .25: o.visible_shadow = False
    if "--end" in argv: sc.frame_end = int(opt("--end", "0"))
    if "--samples" in argv: sc.eevee.taa_render_samples = int(opt("--samples", "32"))
    if "--tf" in argv: test_frames = [int(x) for x in opt("--tf", "1").split(",")]
    if TEST:
        for f in test_frames:
            sc.frame_set(f); sc.render.filepath = os.path.join(out_dir, f"test_{f:04d}.png"); bpy.ops.render.render(write_still=True)
    elif "--video" in argv or PREVIEW:   # 直接输出 H.264（CRF 16），不落 PNG 序列（磁盘空间不足时用）
        im = sc.render.image_settings; im.media_type = "VIDEO"; im.file_format = "FFMPEG"
        ff = sc.render.ffmpeg; ff.format = "MPEG4"; ff.codec = "H264"; ff.constant_rate_factor = "CUSTOM"; ff.custom_constant_rate_factor = 16
        ff.ffmpeg_preset = "GOOD"; ff.gopsize = 15; ff.audio_codec = "NONE"
        sc.render.filepath = os.path.join(os.path.dirname(out_dir), "preview_" if PREVIEW else "video_"); bpy.ops.render.render(animation=True)
    else:
        sc.render.filepath = os.path.join(out_dir, "f_"); bpy.ops.render.render(animation=True)
    print("DONE", out_dir)

def text_panel(sc, name, file, height, loc, rot=(90, 0, 0), alpha_keys=((1, 1),), strength=1.6):
    """带透明通道的文字 PNG → 3D 平面（自发光，可淡入淡出），文字在三维空间中有真实透视。"""
    img = bpy.data.images.load(os.path.join(V2, "text", file)); w, h = img.size
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object; o.name = name; o.scale = (height * w / h, height, 1)
    m = bpy.data.materials.new("T_" + name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    out = N.new("ShaderNodeOutputMaterial"); tx = N.new("ShaderNodeTexImage"); tx.image = img
    e = N.new("ShaderNodeEmission"); e.inputs[1].default_value = strength; L.new(tx.outputs["Color"], e.inputs[0])
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); k = keyval(nt, "A", alpha_keys)
    mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L.new(tx.outputs["Alpha"], mu.inputs[0]); L.new(k.outputs[0], mu.inputs[1])
    L.new(mu.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
    m.surface_render_method = "BLENDED"; o.data.materials.append(m); return o

def face_camera(o, cam):
    c = o.constraints.new("TRACK_TO"); c.target = cam; c.track_axis = "TRACK_Z"; c.up_axis = "UP_Y"

def fcurves(idblock):
    """Blender 5 分层动作：取对象/数据块的 F-Curves。"""
    ad = idblock.animation_data
    if not ad or not ad.action: return []
    try:
        from bpy_extras import anim_utils
        cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
        return list(cb.fcurves) if cb else []
    except Exception:
        return list(getattr(ad.action, "fcurves", []))

def hard_cuts(blocks, frames):
    """在给定帧（切点前一帧）把关键帧插值设为 CONSTANT，避免切镜时运动模糊/插值拖影。"""
    for b in blocks:
        for fc in fcurves(b):
            for kp in fc.keyframe_points:
                if int(round(kp.co.x)) in frames: kp.interpolation = "CONSTANT"
