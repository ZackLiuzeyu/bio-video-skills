"""在 DaVinci Resolve（Fusion）中合成 S02–S04 V2（一个 780 帧合成，一次渲染）。
合成帧号：S02 = 0–239，S03 = 240–599（末帧保持至 639），S04 = 640–999（各图层已用符号链接补齐为 1000 帧序列，见 pad_sequences.py）。
节点分组（工具名前缀）：BASE_FOOTAGE / PARTICLES_BLUE / PARTICLES_GOLD / ORGAN_HIGHLIGHT / DEPTH_AND_BLUR / TRANSITION / TEXT_OVERLAY / FINAL_COLOR
用法：/usr/bin/python3 build_s02_04_fusion.py   （Resolve 需已打开）
"""
from rv import *
import time, sys
RW, RH = 1920, 1080
V2 = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SEQ = os.path.join(V2, "render/opening_seq"); TXT = os.path.join(V2, "text")
LOG = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); LOG.append(s)

NAME = "MyFilm_Opening"
cur = pm.GetCurrentProject()
p = cur if cur and cur.GetName() == NAME else (pm.LoadProject(NAME) or pm.CreateProject(NAME)); log("project", p.GetName())
for k, v in {"timelineResolutionWidth": str(RW), "timelineResolutionHeight": str(RH), "timelineFrameRate": "30"}.items(): log("set", k, p.SetSetting(k, v))
mp = p.GetMediaPool(); root = mp.GetRootFolder(); mp.SetCurrentFolder(root)
TLN = "S02_S04_V2_1920x1080"
for i in range(1, p.GetTimelineCount() + 1):
    t = p.GetTimelineByIndex(i)
    if t and t.GetName() == TLN: mp.DeleteTimelines([t]); break
BASE = os.path.join(SEQ, "base_1000.mov")
clips = [c for c in root.GetClipList() if c.GetClipProperty("File Path") == BASE] or mp.ImportMedia([BASE])
log("base clip", clips and clips[0].GetName(), clips and clips[0].GetClipProperty("Frames"))
resolve.OpenPage("edit")
tl = None
for _ in range(20):   # 渲染提示框刚关闭时 Resolve 可能短暂无响应，重试
    tl = mp.CreateEmptyTimeline(TLN) or mp.CreateEmptyTimeline(TLN + "_" + time.strftime("%H%M%S"))
    if tl: break
    time.sleep(3); resolve.OpenPage("edit")
p.SetCurrentTimeline(tl); log("timeline", tl.GetName())
mp.AppendToTimeline(clips)
item = tl.GetItemListInTrack("video", 1)[0]; log("timeline item frames", item.GetDuration())
comp = item.GetFusionCompByIndex(1) if item.GetFusionCompCount() else item.AddFusionComp()
comp.Lock()

def tool(kind, name, x, y):
    t = comp.AddTool(kind, x, y); t.SetAttrs({"TOOLS_Name": name}); return t
def setv(t, k, v):
    t.SetInput(k, v); got = t.GetInput(k)
    if isinstance(v, (int, float)) and (got is None or abs(float(got) - float(v)) > 1e-3): log("  !! set failed", t.GetAttrs()["TOOLS_Name"], k, v, got)
def anim(t, k, keys):
    t.AddModifier(k, "BezierSpline")
    for f, v in keys: t.SetInput(k, v, f)
def color(t, prefix, hexs, alpha=1.0):
    h = hexs.lstrip("#"); r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    setv(t, prefix + "Red", r); setv(t, prefix + "Green", g); setv(t, prefix + "Blue", b)
    if alpha is not None: setv(t, prefix + "Alpha", alpha)
def loader(name, path, x, y, still=False):
    l = tool("Loader", name, x, y); l.SetInput("Clip", path)
    if still: l.SetInput("HoldLastFrame", 1000)
    a = l.GetAttrs(); log("loader", name, os.path.basename(str(l.GetInput("Clip"))), "len", a.get("TOOLIT_Clip_Length"), "globalout", a.get("TOOLNT_Region_End") or a.get("TOOLIT_Clip_TrimOut"))
    return l
def merge(name, bg, fg, x, y, mode=None, blend=None):
    m = tool("Merge", name, x, y); m.ConnectInput("Background", bg); m.ConnectInput("Foreground", fg)
    if mode: m.SetInput("ApplyMode", mode)
    if blend is not None: setv(m, "Blend", blend)
    return m
def glow(name, src, gain, size, x, y, thr=None):
    g = tool("SoftGlow", name, x, y); g.ConnectInput("Input", src); setv(g, "Gain", gain); setv(g, "XGlowSize", size)
    if thr is not None: setv(g, "Threshold", thr)
    return g
def seq(name): return os.path.join(SEQ, name, "f_0001.png")

def _by(rid):   # 按类型找，不依赖默认节点名；新建 comp 需片刻才生成 MediaIn/MediaOut
    global comp
    for i in range(30):
        hit = [t for t in (comp.GetToolList(False) or {}).values() if t.GetAttrs()["TOOLS_RegID"] == rid]
        if hit: return hit[0]
        if i == 10: resolve.OpenPage("fusion"); comp = resolve.Fusion().GetCurrentComp() or comp; comp.Lock()
        time.sleep(1)
    raise RuntimeError("no " + rid)
mi = _by("MediaIn"); mo = _by("MediaOut"); mi.SetAttrs({"TOOLS_Name": "BASE_FOOTAGE_Timing"})

# ---- 背景（与 S01 一致）----
bg = tool("Background", "BG_Navy", -8, 0); color(bg, "TopLeft", "#071A33")
bg2 = tool("Background", "BG_Center", -8, 1); color(bg2, "TopLeft", "#0B2B50")
el = tool("EllipseMask", "BG_CenterMask", -9, 1); setv(el, "Width", 1.1); setv(el, "Height", 1.1); setv(el, "SoftEdge", .5); bg2.ConnectInput("EffectMask", el)
c = merge("BG_Merge", bg, bg2, -7, 0)

# ---- PARTICLES_BLUE：环境微尘（贯穿）----
dem = tool("pEmitter", "PARTICLES_BLUE_Dust", -10, -2)
for k, v in (("Number", 3), ("Lifespan", 300), ("Velocity", 0), ("ParticleStyle.Size", .12), ("ParticleStyle.SizeVariance", .1)): setv(dem, k, v)
color(dem, "ParticleStyle.", "#A8E8F5", None)
dem.SetInput("Region", "CubeRgn"); setv(dem, "CubeRgn.Width", 2.2); setv(dem, "CubeRgn.Height", 1.4); setv(dem, "CubeRgn.Depth", 1.0)
dtu = tool("pTurbulence", "PARTICLES_BLUE_Turbulence", -9, -2); dtu.ConnectInput("Input", dem)
for k, v in (("XStrength", .002), ("YStrength", .002), ("ZStrength", .001)): setv(dtu, k, v)
drd = tool("pRender", "PARTICLES_BLUE_DustRender", -8, -2); drd.ConnectInput("Input", dtu); setv(drd, "Width", RW); setv(drd, "Height", RH)
ddim = tool("BrightnessContrast", "PARTICLES_BLUE_DustLevel", -7, -2); ddim.ConnectInput("Input", drd); setv(ddim, "Gain", .45)
c = merge("COMP_Dust", c, ddim, -6, 0, "Screen")

# ================= S02 锁定肾脏（0–239）=================
s2 = loader("BASE_FOOTAGE_S02_Body", seq("S02_body"), -6, 3)
s2g = glow("ORGAN_HIGHLIGHT_S02_Inflam", s2, .8, 16, -5, 3, .45)            # 暗红信号的柔和扩散光晕（机制示意）
# 转场 S02→S03（约 7.1–8.5 s）：镜头冲入肾脏（以肾为中心放大 + 径向模糊），S03 皮质视野从肾内由小到大“绽开”，中间冰蓝辉光爆闪衔接
KP = {1: .68, 2: .5}
s2t = tool("Transform", "TRANSITION_S02_Push", -4, 3); s2t.ConnectInput("Input", s2g); s2t.SetInput("Pivot", KP); s2t.SetInput("Center", {1: .5 + .68 - .5 - 0, 2: .5})
s2t.SetInput("Center", {1: .5, 2: .5}); anim(s2t, "Size", [(0, 1), (212, 1), (232, 1.6), (247, 3.2)])
s2b = tool("DirectionalBlur", "TRANSITION_S02_ZoomBlur", -3, 3); s2b.ConnectInput("Input", s2t); s2b.SetInput("Type", 3); s2b.SetInput("Center", KP)
anim(s2b, "Length", [(0, 0), (214, 0), (247, .55)]); log("dirblur type", s2b.GetInput("Type"))
c = merge("COMP_S02", c, s2b, -2, 0); anim(c, "Blend", [(0, 1), (230, 1), (247, 0)])
km = loader("ORGAN_HIGHLIGHT_S02_KidneyMask", seq("S02_mask"), -6, 5)
kc = tool("ColorCorrector", "ORGAN_HIGHLIGHT_S02_Cyan", -5, 5); kc.ConnectInput("Input", km)
for ch, v in (("Red", .21), ("Green", .73), ("Blue", .84)): setv(kc, "Master" + ch + "Gain", v)
kg = glow("ORGAN_HIGHLIGHT_S02_Glow", kc, 1.0, 22, -4, 5, 0)
kt = tool("Transform", "ORGAN_HIGHLIGHT_S02_Push", -3, 5); kt.ConnectInput("Input", kg); kt.SetInput("Pivot", KP); anim(kt, "Size", [(0, 1), (212, 1), (232, 1.6), (247, 3.2)])
c = merge("COMP_S02_Highlight", c, kt, -1, 0, "Screen"); anim(c, "Blend", [(0, .38), (90, .22), (200, .12), (239, 0)])

# ================= S03 由外到内：皮质 → 入球小动脉 → 肾小球 → 损伤（240–599，末帧保持至 639）=================
s3 = loader("BASE_FOOTAGE_S03_Body", seq("S03_body"), -6, 8)
s3d = tool("BrightnessContrast", "TRANSITION_S03_WallDim", -6, 7); s3d.ConnectInput("Input", s3)   # 穿过血管壁时（S03 第 112–135 帧）压低过曝
anim(s3d, "Gain", [(0, 1), (350, 1), (360, .72), (372, .75), (382, 1)])
s3t = tool("Transform", "TRANSITION_S03_Bloom", -5, 7); s3t.ConnectInput("Input", s3d)
anim(s3t, "Size", [(0, .35), (222, .35), (258, 1)]); anim(s3t, "Center", [(0, {1: .68, 2: .5}), (222, {1: .68, 2: .5}), (258, {1: .5, 2: .5})])
s3b = tool("DirectionalBlur", "TRANSITION_S03_ZoomIn", -5, 8); s3b.ConnectInput("Input", s3t); s3b.SetInput("Type", 3)
anim(s3b, "Length", [(0, .45), (226, .45), (262, 0)])
c = merge("COMP_S03", c, s3b, 0, 0); anim(c, "Blend", [(0, 0), (222, 0), (244, 1)])
s3g = loader("PARTICLES_GOLD_S03_Deposits", seq("S03_glow"), -6, 10)
s3gg = glow("PARTICLES_GOLD_S03_DepositGlow", s3g, 2.2, 22, -5, 10, 0)
c = merge("COMP_S03_Deposits", c, s3gg, 1, 0, "Screen")
fl = tool("Background", "TRANSITION_Flash", -2, -4); color(fl, "TopLeft", "#A8E8F5")
flm = tool("EllipseMask", "TRANSITION_FlashMask", -3, -4); flm.SetInput("Center", KP); setv(flm, "Width", .9); setv(flm, "Height", .9); setv(flm, "SoftEdge", .45); fl.ConnectInput("EffectMask", flm)
c = merge("COMP_Flash", c, fl, 2, 0, "Screen"); anim(c, "Blend", [(0, 0), (226, 0), (240, .6), (246, .45), (262, 0)])
gb = glow("TRANSITION_GlowBurst", c, 0, 40, 3, -2, .25); anim(gb, "Gain", [(0, 0), (220, 0), (240, 2.2), (264, 0)]); c = gb
# 三维结尾构图与切片中的肾小球已对位（位置、大小一致）：直接叠化为整幅真实病理切片，切片继续缓慢前推，再柔焦淡出进入 S04
SX, SY = .383, .5
sl = loader("BASE_FOOTAGE_PathologySlide", os.path.join(SEQ, "slide_LN_plate.png"), -6, 13, still=True)
sl2 = tool("Transform", "TRANSITION_SlidePush", -4, 13); sl2.ConnectInput("Input", sl); sl2.SetInput("Pivot", {1: SX, 2: SY})
anim(sl2, "Size", [(0, 1), (588, 1), (690, 1.09)])
sl3 = tool("Blur", "DEPTH_AND_BLUR_SlideFocus", -3, 13); sl3.ConnectInput("Input", sl2); anim(sl3, "XBlurSize", [(0, 0), (650, 0), (684, 8)])
c = merge("COMP_Slide", c, sl3, 4, 0); anim(c, "Blend", [(0, 0), (588, 0), (616, 1), (656, 1), (688, 0)])
gd = loader("TEXT_OVERLAY_RightGradient", os.path.join(TXT, "right_gradient.png"), -6, 14, still=True)
c = merge("COMP_TitleGradient", c, gd, 5, 0); anim(c, "Blend", [(0, 0), (600, 0), (620, 1), (656, 1), (676, 0)])

# ================= S04 免疫失衡 × 铁代谢紊乱（640–999，Blender 成片）=================
s4 = loader("BASE_FOOTAGE_S04_Body", seq("S04_body"), -6, 17)
c = merge("COMP_S04", c, s4, 8, 0); anim(c, "Blend", [(0, 0), (650, 0), (686, 1)])

# ---- DEPTH_AND_BLUR：前景虚焦大颗粒 ----
fem = tool("pEmitter", "DEPTH_AND_BLUR_FgEmitter", -10, -5)
for k, v in (("Number", .25), ("Lifespan", 300), ("Velocity", .002), ("VelocityVariance", .002), ("ParticleStyle.Size", 1.6), ("ParticleStyle.SizeVariance", 1.0)): setv(fem, k, v)
color(fem, "ParticleStyle.", "#A8E8F5", None); fem.SetInput("Region", "CubeRgn"); setv(fem, "CubeRgn.Width", 2.4); setv(fem, "CubeRgn.Height", 1.5)
frd = tool("pRender", "DEPTH_AND_BLUR_FgRender", -9, -5); frd.ConnectInput("Input", fem); setv(frd, "Width", RW); setv(frd, "Height", RH)
fbl = tool("Blur", "DEPTH_AND_BLUR_Defocus", -8, -5); fbl.ConnectInput("Input", frd); setv(fbl, "XBlurSize", 14)
fdim = tool("BrightnessContrast", "DEPTH_AND_BLUR_FgLevel", -7, -5); fdim.ConnectInput("Input", fbl); setv(fdim, "Gain", .35)
c = merge("COMP_Foreground", c, fdim, 10, 0, "Screen")

# ---- TEXT_OVERLAY ----
def text(name, file, keys, x, y, sweep=False):
    global c
    t = loader("TEXT_OVERLAY_" + name, os.path.join(TXT, file), x, y, still=True); src = t
    if sweep: src = glow("TEXT_OVERLAY_" + name + "_Glow", t, .6, 6, x + 1, y)
    c = merge("COMP_TEXT_" + name, c, src, 11 + len([1 for _ in LOG if _.startswith("text")]), 0); anim(c, "Blend", keys); log("text", name)
text("Mechanism", "tag_mechanism.png", [(0, 0), (105, 0), (125, .9), (225, .9), (238, 0), (500, 0), (515, .9), (580, .9), (592, 0), (680, 0), (695, .9), (985, .9), (999, .9)], -6, 26)
text("S03Title", "S03_title.png", [(0, 0), (600, 0), (622, 1), (656, 1), (676, 0)], -6, 27, True)
text("Credit", "credit_patho.png", [(0, 0), (604, 0), (620, .85), (656, .85), (672, 0)], -6, 28)
O4 = 639   # S04 局部帧 → 合成帧
for nm, a_, b_ in (("lbl4_dc", 22, 112), ("lbl4_tb", 60, 145), ("lbl4_ab", 120, 200), ("lbl4_ic", 196, 258), ("lbl4_hep", 226, 290), ("lbl4_ros", 270, 304), ("lbl4_ifn", 302, 345)):
    text(nm, nm + "_ff.png", [(0, 0), (O4 + a_, 0), (O4 + a_ + 10, 1), (O4 + b_, 1), (O4 + b_ + 10, 0)], -6, 31)
text("KwImmune", "S04_kw_immune.png", [(0, 0), (955, 0), (972, 1), (999, 1)], -6, 29, True)
text("KwIron", "S04_kw_iron.png", [(0, 0), (962, 0), (979, 1), (999, 1)], -6, 30, True)

# ---- FINAL_COLOR（与 S01 一致）----
cc = tool("ColorCorrector", "FINAL_COLOR_Grade", 18, 0); cc.ConnectInput("Input", c)
setv(cc, "MasterRGBContrast", 1.08); setv(cc, "MasterRGBGamma", .96)
vg = tool("Background", "FINAL_COLOR_VignetteDark", 18, 2); color(vg, "TopLeft", "#000000", .55)
vm = tool("EllipseMask", "FINAL_COLOR_VignetteMask", 17, 2); setv(vm, "Width", 1.35); setv(vm, "Height", 1.35 * RW / RH * .75); setv(vm, "SoftEdge", .35); vm.SetInput("Invert", 1)
vg.ConnectInput("EffectMask", vm)
fin = merge("FINAL_COLOR_Vignette", cc, vg, 19, 0); mo.ConnectInput("Input", fin)
comp.Unlock()

names = sorted(t.GetAttrs()["TOOLS_Name"] for t in comp.GetToolList(False).values()); log("tools", len(names))
fusion_dir = os.path.join(V2, "fusion"); os.makedirs(fusion_dir, exist_ok=True)
CP = os.path.join(fusion_dir, "S02_S04_V2.comp"); log("export comp", item.ExportFusionComp(CP, 1))
old = item.GetFusionCompNameList(); item.ImportFusionComp(CP)
new = [n for n in item.GetFusionCompNameList() if n not in old] or item.GetFusionCompNameList()[-1:]
log("load", item.LoadFusionCompByName(new[0]) is not None)
for n in old:
    if n != new[0]: item.DeleteFusionCompByName(n)
resolve.OpenPage("fusion"); time.sleep(6); pm.SaveProject()
open(os.path.join(V2, "logs", "build_s02_04_fusion.log"), "w", encoding="utf-8").write("\n".join(LOG))
