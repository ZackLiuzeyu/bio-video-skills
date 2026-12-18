"""Resolve 调色：时间线「1分钟版_调色」= 无字幕母版按镜头切段，按镜头类型套 CDL（Slope/Offset/Power/Saturation）。
3D 机制：加深海军蓝阴影、提对比、高光略暖；2D 数据图：只轻微提对比（不改数据配色）；实拍/照片：自然偏暖、暗部微冷；片尾同 3D。
输出 render/final_tmp/short_graded_clean.mp4（再由 build_final_v2.py --graded 叠字幕）。"""
import sys, os, json, time
import os, platform  # 跨平台：macOS / Windows / Linux 的 Resolve 脚本模块路径；可用环境变量 RESOLVE_SCRIPT_API 覆盖
sys.path.append(os.path.join(os.environ.get("RESOLVE_SCRIPT_API") or {"Windows": os.path.expandvars(r"%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"),
    "Linux": "/opt/resolve/Developer/Scripting"}.get(platform.system(), "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting"), "Modules"))
import DaVinciResolveScript as dvr
ROOT = (__import__("os").environ.get("PROJECT_ROOT", __import__("os").path.expanduser("~/VideoProject")) + ""); V2 = ROOT + "/05_Generated_Assets/v2"
CLEAN = ROOT + "/09_Final_Export/MyFilm_宣传片_1分钟版_无字幕.mp4"; FPS = 30
tl_ = json.load(open(V2 + "/logs/final_timeline_short.json"))
LOOK = {
 "3d":   {"Slope": "1.030 1.015 0.990", "Offset": "-0.008 -0.004 0.004", "Power": "1.080 1.065 1.045", "Saturation": "1.10"},
 "data": {"Slope": "1.010 1.010 1.010", "Offset": "-0.004 -0.003 0.000", "Power": "1.035 1.035 1.030", "Saturation": "1.03"},
 "live": {"Slope": "1.040 1.020 0.985", "Offset": "-0.004 -0.002 0.006", "Power": "1.060 1.055 1.050", "Saturation": "1.06"},
}
KIND = {"O1": "3d", "O2a": "3d", "O2b": "3d", "O3": "3d", "S08": "data", "S09R": "data", "S11a": "3d", "S11b": "data", "S12": "data",
        "S15": "3d", "S13": "live", "S14i": "live", "S14a": "data", "S14c": "data", "S16": "live", "S17": "3d"}
r = dvr.scriptapp("Resolve"); pm = r.GetProjectManager(); p = pm.LoadProject("MyFilm_1min_mix") or pm.GetCurrentProject()
mp = p.GetMediaPool(); root = mp.GetRootFolder(); mp.SetCurrentFolder(root)
for i in range(p.GetTimelineCount(), 0, -1):
    t = p.GetTimelineByIndex(i)
    if t and t.GetName() == "1分钟版_调色": mp.DeleteTimelines([t])
have = {c.GetClipProperty("File Path"): c for c in root.GetClipList()}
if CLEAN in have: mp.DeleteClips([have.pop(CLEAN)])   # 文件已重渲：删旧媒体项再导入，避免沿用旧帧数
c = mp.ImportMedia([CLEAN])[0]; N = int(c.GetClipProperty("Frames"))
r.OpenPage("edit"); tl = mp.CreateEmptyTimeline("1分钟版_调色"); p.SetCurrentTimeline(tl); st = tl.GetStartFrame()
# 切点：相邻镜头转场中点
cuts = [0] + [int(round((s["start"] + s["td"] / 2) * FPS)) for s in tl_[1:]] + [N]
for k, s in enumerate(tl_):
    a, b = cuts[k], cuts[k + 1] - 1
    mp.AppendToTimeline([{"mediaPoolItem": c, "startFrame": a, "endFrame": b, "mediaType": 1, "trackIndex": 1, "recordFrame": st + a}])
items = tl.GetItemListInTrack("video", 1); print("items", len(items), "frames", sum(i.GetDuration() for i in items), "/", N)
r.OpenPage("color"); time.sleep(2)
for it, s in zip(items, tl_):
    cdl = dict(LOOK[KIND[s["name"]]], NodeIndex="1"); print(s["name"], KIND[s["name"]], it.SetCDL(cdl))
pm.SaveProject()
r.OpenPage("deliver"); p.DeleteAllRenderJobs()
p.SetRenderSettings({"SelectAllFrames": True, "TargetDir": V2 + "/render/final_tmp", "CustomName": "short_graded_clean", "ExportVideo": True, "ExportAudio": False, "FormatWidth": 1920, "FormatHeight": 1080, "FrameRate": 30})
p.SetCurrentRenderFormatAndCodec("mov", "ProRes422HQ")
j = p.AddRenderJob(); p.StartRendering(j)
while p.IsRenderingInProgress(): time.sleep(2)
print("render", p.GetRenderJobStatus(j)); pm.SaveProject()
