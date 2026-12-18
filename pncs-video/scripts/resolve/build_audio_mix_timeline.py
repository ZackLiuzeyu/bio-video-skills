"""【模板，来自示例项目项目】Resolve 混音时间线：MyFilm_1min_mix
V1 = 带字幕画面；A1 = 22 条配音（按 logs/vo_timeline_short_human.json 定位）；A2 = 已闪避的背景音乐床（Mixkit 606）。
Deliver 页输出 09_Final_Export/MyFilm_宣传片_1分钟版_配音配乐.mp4"""
import sys, os, json, time
import os, platform  # 跨平台：macOS / Windows / Linux 的 Resolve 脚本模块路径；可用环境变量 RESOLVE_SCRIPT_API 覆盖
sys.path.append(os.path.join(os.environ.get("RESOLVE_SCRIPT_API") or {"Windows": os.path.expandvars(r"%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"),
    "Linux": "/opt/resolve/Developer/Scripting"}.get(platform.system(), "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting"), "Modules"))
import DaVinciResolveScript as dvr
ROOT = (__import__("os").environ.get("PROJECT_ROOT", __import__("os").path.expanduser("~/VideoProject")) + ""); V2 = ROOT + "/05_Generated_Assets/v2"
VID = ROOT + "/09_Final_Export/MyFilm_宣传片_1分钟版_调色字幕.mp4"; BED = ROOT + "/07_Audio/mix/short_music_raw_trim.wav"
VO = json.load(open(V2 + "/logs/vo_timeline_short_human.json")); FPS = 30
r = None
for _ in range(60):
    r = dvr.scriptapp("Resolve")
    if r and r.GetProjectManager(): break
    time.sleep(3)
pm = r.GetProjectManager(); NAME = "MyFilm_1min_mix"
p = pm.LoadProject(NAME) or pm.CreateProject(NAME); print("project", p.GetName())
for k, v in {"timelineResolutionWidth": "1920", "timelineResolutionHeight": "1080", "timelineFrameRate": "30", "timelinePlaybackFrameRate": "30"}.items(): p.SetSetting(k, v)
mp = p.GetMediaPool(); root = mp.GetRootFolder(); mp.SetCurrentFolder(root)
for i in range(p.GetTimelineCount(), 0, -1):
    t = p.GetTimelineByIndex(i)
    if t and t.GetName() == "1分钟版_真人混音": mp.DeleteTimelines([t])
have = {c.GetClipProperty("File Path"): c for c in root.GetClipList()}
need = [VID, BED] + [v["file"] for v in VO]
new = [f for f in need if f not in have]
if new:
    for c in mp.ImportMedia(new) or []: have[c.GetClipProperty("File Path")] = c
print("media", sum(f in have for f in need), "/", len(need))
r.OpenPage("edit")
tl = mp.CreateEmptyTimeline("1分钟版_真人混音"); p.SetCurrentTimeline(tl)
tl.AddTrack("audio", "stereo")
start = tl.GetStartFrame()
vclip = have[VID]; n = int(vclip.GetClipProperty("Frames"))
ok = mp.AppendToTimeline([{"mediaPoolItem": vclip, "startFrame": 0, "endFrame": n - 1, "mediaType": 1, "trackIndex": 1, "recordFrame": start}])
print("video", bool(ok), n)
placed = 0
for v in VO:
    c = have[v["file"]]; fr = int(round(float(c.GetClipProperty("Frames") or 0))) or int(v["d"] * FPS)
    res = mp.AppendToTimeline([{"mediaPoolItem": c, "startFrame": 0, "endFrame": fr - 1, "mediaType": 2, "trackIndex": 1, "recordFrame": start + int(round(v["t"] * FPS))}])
    placed += bool(res)
print("vo placed", placed, "/", len(VO))
b = have[BED]; bf = int(round(float(b.GetClipProperty("Frames") or 0))) or n
print("bed", bool(mp.AppendToTimeline([{"mediaPoolItem": b, "startFrame": 0, "endFrame": min(bf, n) - 1, "mediaType": 2, "trackIndex": 2, "recordFrame": start}])))
print("tracks a1", len(tl.GetItemListInTrack("audio", 1)), "a2", len(tl.GetItemListInTrack("audio", 2)), "v1", len(tl.GetItemListInTrack("video", 1)))
for it in tl.GetItemListInTrack("audio", 1)[:3]: print("  a1 item", it.GetStart() - start, it.GetDuration())
pm.SaveProject()
if "--render" in sys.argv:
    r.OpenPage("deliver"); p.DeleteAllRenderJobs()
    p.SetRenderSettings({"SelectAllFrames": True, "TargetDir": ROOT + "/09_Final_Export", "CustomName": "MyFilm_宣传片_1分钟版_配音配乐",
                         "FormatWidth": 1920, "FormatHeight": 1080, "FrameRate": 30, "ExportVideo": True, "ExportAudio": True})
    print("format", p.SetCurrentRenderFormatAndCodec("mp4", "H264"))
    p.SetRenderSettings({"VideoQuality": 40000, "AudioCodec": "aac", "AudioBitDepth": 16, "AudioSampleRate": 48000})
    jid = p.AddRenderJob(); print("job", jid); p.StartRendering(jid); t0 = time.time()
    while p.IsRenderingInProgress(): time.sleep(2)
    print("render status", p.GetRenderJobStatus(jid), round(time.time() - t0), "s"); pm.SaveProject()
