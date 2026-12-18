"""全片 V2 装配：片头 40 s（S01–S04）+ 片中 14 段 → 多样转场（xfade）→ 无字幕版；再叠加定稿字幕 → 带字幕版 + SRT。
用法：python3 build_final_v2.py [--check]   （--check 只打印时间线，不编码）
"""
import os, sys, subprocess, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, (__import__("os").environ.get("PROJECT_ROOT", __import__("os").path.expanduser("~/VideoProject")) + "/05_Generated_Assets"))
from build_rough_cut_lines import LINES

ROOT = (__import__("os").environ.get("PROJECT_ROOT", __import__("os").path.expanduser("~/VideoProject")) + ""); V2 = ROOT + "/05_Generated_Assets/v2"; R = V2 + "/render"; SR = ROOT + "/06_Shot_Renders"
EXP = ROOT + "/09_Final_Export"; TMP = V2 + "/render/final_tmp"; os.makedirs(TMP, exist_ok=True)
W, H = 1920, 1080
# (镜头, 文件, 入点 s, 时长 s, 进入本段的转场, 转场时长, 字幕行)
O_ = R + "/Opening_V2_r2.mp4"; FR = 0.2   # 同源重叠 0.2 s：两侧是同一时刻的帧，交叉淡化看不出
SEG = [   # 叙事：机制动画 → 检测动画 →【临床验证】→ 成果 → 治疗探索 →【成果转化】→ 产品 → 产业合作 → 商业模式 → 团队 → 品牌
    ("O_S01", O_, 0, 8, None, 0, [1]),                        # 片头拆成四段（同一源文件首尾相接，1 帧衔接 = 无缝），便于去掉病理切片、按镜头放字幕
    ("O_S02", O_, 8 - FR, 8, "fade", FR, [2]),
    ("O_S03", O_, 16 - FR, 11.6 + FR, "fade", FR, [3]),        # 光爆转场 → 肾小球 → 损伤（27.6 s 处切，不放病理切片）
    ("O_S04", O_, 31.0, 10.33, "fade", .6, [4]),               # 机制动画完整
    ("S05", R + "/2d/S05_shift_2d.mp4", 0, None, "dissolve", .8, [5]),
    ("S06", SR + "/S06_key_question_v01.mp4", 0.5, 7.5, "fade", .6, [6]),
    ("S07", R + "/S07_V2_final.mp4", 0, None, "zoomin", .6, [7]),
    ("S08", R + "/2d/S08_GeneX_2d.mp4", 0, None, "smoothleft", .6, [8]),
    ("S09", R + "/S09_V2_final.mp4", 0, None, "radial", .7, [9]),
    ("S09R", R + "/2d/S09R_results_2d.mp4", 0, None, "fade", .7, [19]),
    ("S10", R + "/2d/S10_detect_2d.mp4", 0, None, "wipeleft", .6, [10]),
    ("S11", R + "/S11_V2_final.mp4", 0, None, "fade", .6, [11]),
    ("B2", R + "/2d/B2_chapter_2d.mp4", 0, None, "fade", .6, []),
    ("S12", SR + "/S12_clinical_validation_v01.mp4", 0, None, "circleopen", .7, [12]),
    ("S15", R + "/S15_V2_final.mp4", 0, None, "fadeblack", .8, [15]),
    ("B3", R + "/2d/B3_chapter_2d.mp4", 0, None, "fade", .6, []),
    ("S13", SR + "/S13_product_v01.mp4", 0, 9, "circleopen", .7, [13]),
    ("S14i", SR + "/S14_industry_v01.mp4", 5.0, 6.8, "slideleft", .6, [18]),     # 学术交流 → 生产线 → 渠道洽谈（各 ≥2 s）
    ("S14", R + "/2d/S14_business_2d.mp4", 0, None, "smoothleft", .6, [14]),
    ("S16", R + "/2d/S16_team_2d.mp4", 0, None, "slideleft", .6, [16]),          # 13 s，横移照片带完整
    ("S17a", SR + "/S17_brand_ending_v01.mp4", 2.4, 2.4, "fade", .6, []),      # 粒子汇聚 → logo 成形
    ("S17", R + "/2d/S17_endcard_short.mp4", 0, 2.6, "fade", .4, [17]),         # logo + 标题停留（不放长标语）
]
OPEN_SUBS = [(0, 8, [1]), (8, 16, [2]), (16, 29.33, [3]), (29.33, 41.33, [4])]   # 片头内部各镜头时间
SHORT = "--short" in sys.argv   # 约 1 分钟备份版：同一素材取各镜头最精华段，配精简文案
if SHORT:
    O = R + "/Opening_V2_r2.mp4"
    LINES = {1: ["当免疫系统失去平衡，"],
             2: ["原发病便会悄然侵袭肾脏，", "沿着血流深入肾小球，"],
             3: ["引发目标疾病。"],
             4: ["免疫紊乱与铁代谢异常相互交织，", "持续加重肾脏损伤，", "而临床仍缺少早期、无创的监测手段。"],
             5: ["为此，团队从外泌体中锁定关键分子GeneX，"],
             6: ["揭示其与炎症、铁代谢的关联。"],
             7: ["据此构建无创检测方案，"],
             16: ["通过qPCR精准定量GeneX。"],
             8: ["在500例临床样本中，区分LN与健康对照的AUC达0.9x。"],
             9: ["同时，外泌体靶向干预已在动物实验中开展。"],
             10: ["并打造外泌体GeneX检测试剂盒，"],
             11: ["联合企业委托生产、拓展渠道合作，"],
             12: ["以试剂耗材模式服务医院与检验机构，"],
             13: ["预计商业化第5年营收突破X万元。"],
             14: ["团队深入临床一线，扎根真实需求。"],
             15: ["口号四字，精准守护。"]}
    SEG = [("O1", O, 1.5, 4.5, None, 0, [1]),                       # 人体 → 肾动静脉显色
           ("O2a", O, 13.5, 5.7, "fade", .4, [2]),                  # 冲入肾脏（光爆转场）→ 肾小球群，连续不切
           ("O2b", O, 24.6, 3.0, "fade", .5, [3]),                  # 直接接肾小球损伤（不放病理切片）
           ("O3", O, 31, 10.33, "fade", .4, [4]),                   # 机制动画完整播放
           ("S08", R + "/2d/S08_GeneX_2d.mp4", 1.8, 6.0, "smoothleft", .4, [5]),   # 流程图 → GeneX + 散点图全部展开
           ("S09R", R + "/2d/S09R_results_2d.mp4", 4.3, 4.6, "fade", .4, [6]),
           ("S11a", R + "/S11_V2_final.mp4", 0.1, 3.2, "wipeleft", .4, [7]),        # 离心（3.3 s 处切，避开空画面）
           ("S11b", R + "/S11_V2_final.mp4", 9.0, 3.0, "fade", .4, [16]),           # qPCR 曲线
           ("S12", SR + "/S12_clinical_validation_v01.mp4", 4.4, 7.4, "circleopen", .5, [8]),
           ("S15", R + "/S15_V2_final.mp4", 6.2, 4.8, "fade", .4, [9]),             # siRNA 结合 → 动物实验数据停留 ≥2 s
           ("S13", SR + "/S13_product_v01.mp4", 1, 4, "circleopen", .4, [10]),
           ("S14i", SR + "/S14_industry_v01.mp4", 7.7, 4.2, "slideleft", .4, [11]),  # 生产线 → 渠道洽谈各 ≥2 s
           ("S14a", R + "/2d/S14_business_2d.mp4", 0.8, 3.8, "smoothleft", .4, [12]),
           ("S14c", R + "/2d/S14_business_2d.mp4", 10.0, 4.0, "fade", .4, [13]),
           ("S16", R + "/2d/S16_team_2d.mp4", 7.0, 5.4, "slideleft", .4, [14]),    # 横移照片带
           ("S17", R + "/2d/S17_endcard_short.mp4", 0, 2.6, "fade", .4, [15])]      # 只留 logo + 标题
    OPEN_SUBS = []
else:
    OPEN_SUBS = []
KEY = ["Z万", "N%", "Y万元", "分子开关", "qPCR", "X万元", "早期、无创", "试剂盒", "第5年", "AUC达0.9x", "500例", "关键分子GeneX", "原发病", "目标疾病", "失衡", "铁代谢", "GeneX-siRNA", "GeneX", "500例", "灵敏度", "特异度", "0.9x", "示例项目", "更早识别、持续监测"]
_FONT_CANDIDATES = [os.environ.get("FONT_PATH", ""), "~/Library/Fonts/SourceHanSans-VF.otf.ttc", "/Library/Fonts/SourceHanSans-VF.otf.ttc",   # macOS
    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Fonts\SourceHanSans-VF.otf.ttc"), r"C:\Windows\Fonts\SourceHanSans-VF.otf.ttc",   # Windows
    "~/.local/share/fonts/SourceHanSans-VF.otf.ttc", "/usr/share/fonts/opentype/source-han-sans/SourceHanSans-VF.otf.ttc"]   # Linux
FONT = next((os.path.expanduser(p) for p in _FONT_CANDIDATES if p and os.path.exists(os.path.expanduser(p))), os.path.expanduser(_FONT_CANDIDATES[1]))


def dur(p): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).decode())


def sub_png(path, text):
    WT = "Bold"; size = 54; f = ImageFont.truetype(FONT, size, index=2); f.set_variation_by_name(WT)
    while sum(f.getlength(c) for c in text) > 1700: size -= 2; f = ImageFont.truetype(FONT, size, index=2); f.set_variation_by_name(WT)
    parts = []; i = 0
    while i < len(text):
        for k in KEY:
            if text.startswith(k, i): parts.append((k, (255, 210, 60))); i += len(k); break
        else: parts.append((text[i], (240, 248, 252))); i += 1
    w = sum(f.getlength(c) for c, _ in parts); x0 = (W - w) / 2; y = H - 128
    im = Image.new("RGBA", (W, H)); sh = Image.new("RGBA", (W, H)); d, ds = ImageDraw.Draw(im), ImageDraw.Draw(sh); x = x0
    for c, col in parts:
        sw = 6
        ds.text((x + 2, y + 3), c, font=f, fill=(0, 8, 22, 235), stroke_width=sw, stroke_fill=(0, 8, 22, 200)); d.text((x, y), c, font=f, fill=(*col, 255), stroke_width=2, stroke_fill=(0, 10, 28, 255)); x += f.getlength(c)
    out = Image.new("RGBA", (W, H)); out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5))); out.alpha_composite(im); out.crop((0, H - 200, W, H)).save(path)


# ---------- 时间线 ----------
t = 0.; tl = []
for i, (name, p, a, d, tr, td, subs) in enumerate(SEG):
    if "--draft" in sys.argv and not os.path.exists(p) and os.path.exists(f"{V2}/preview/{name}_preview.mp4"): p = f"{V2}/preview/{name}_preview.mp4"
    EXPECT = {"S01-04": 40, "S05": 8, "S07": 10, "S08": 10, "S09": 13, "S09R": 9, "S10": 9, "S11": 12, "S15": 11, "S14": 14, "S16": 10, "B2": 2.6, "B3": 2.6}
    try: D = d or (dur(p) - a)
    except Exception:
        if "--check" not in sys.argv: print("MISSING", name, p); sys.exit(1)
        D = d or EXPECT.get(name, 10)
    start = t - (td if tl else 0); tl.append(dict(name=name, path=p, a=a, d=D, tr=tr, td=td if tl else 0, start=start, subs=subs)); t = start + D
total = t
for s in tl: print(f"{s['name']:7s} {s['start']:7.2f} → {s['start'] + s['d']:7.2f}  ({s['d']:.1f}s, {s['tr']})")
print("TOTAL", round(total, 2))
# 字幕时间：每段的字幕在该段可见时间内均分（转场重叠部分让开 0.3 s）
cues = []
def add(lines, t0, t1):
    n = len(lines)
    if not n: return
    sp = (t1 - t0) / n
    for k, ln in enumerate(lines): cues.append((t0 + k * sp + .25, t0 + (k + 1) * sp - .15, ln))
for t0, t1, ids in OPEN_SUBS: add([l for i in ids for l in LINES[i]], t0, t1)
for s in tl:
    ls = []
    for x in s["subs"]: ls += [LINES[x[0]][x[1]]] if isinstance(x, tuple) else LINES[x]
    add(ls, s["start"] + s["td"], s["start"] + s["d"])
if "--check" in sys.argv:
    for c in cues: print(f"  {c[0]:6.2f}-{c[1]:6.2f} {c[2]}")
    sys.exit()

# ---------- 1) 无字幕版：统一 1080p30 → xfade 链 ----------
args = ["ffmpeg", "-y", "-v", "error"]; fc = []
for i, s in enumerate(tl):
    args += ["-ss", str(s["a"]), "-t", str(s["d"]), "-i", s["path"]]
    fc.append(f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x071A33,fps=30,format=yuv420p,setsar=1,settb=AVTB,trim=duration={s['d']},setpts=PTS-STARTPTS[v{i}]")
# 片段补丁：S09 开头三维标签随镜头推进移出画面 → 顶部海军蓝渐变遮挡 + 固定位置 2D 标签（1.2–5.8 s）
PATCH = {"S09": (V2 + "/text/S09_label_patch.png", 1.2, 5.8)}
k0 = len(tl)
for i, s_ in enumerate(tl):
    if s_["name"] in PATCH:
        png, a0, a1 = PATCH[s_["name"]]; args += ["-loop", "1", "-framerate", "30", "-t", f"{a1 - a0:.2f}", "-i", png]
        fc.append(f"[{k0}:v]format=rgba,fade=t=in:st=0:d=0.4:alpha=1,fade=t=out:st={a1 - a0 - .4:.2f}:d=0.4:alpha=1,setpts=PTS+{a0:.2f}/TB[p{i}]")
        fc.append(f"[v{i}][p{i}]overlay=0:0:eof_action=pass,format=yuv420p[v{i}p]"); fc[:] = [x.replace(f"[v{i}][x", f"[v{i}p][x") for x in fc]
        s_["vin"] = f"v{i}p"; k0 += 1
last = tl[0].get("vin", "v0"); acc = tl[0]["d"]
for i, s in enumerate(tl[1:], 1):
    off = acc - s["td"]; fc.append(f"[{last}][{s.get('vin', f'v{i}')}]xfade=transition={s['tr']}:duration={s['td']}:offset={off:.3f}[x{i}]"); last = f"x{i}"; acc = off + s["d"]
TAG = "1分钟版" if SHORT else "V2"
CLEAN = EXP + f"/MyFilm_宣传片_{TAG}_无字幕.mp4" if "--draft" not in sys.argv else TMP + "/draft_clean.mp4"
args += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-c:v", "libx264", "-crf", "16" if "--draft" not in sys.argv else "30", "-preset", "medium" if "--draft" not in sys.argv else "ultrafast", "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart", CLEAN]
subprocess.run(args, check=True); print("clean", dur(CLEAN))

# ---------- 2) 字幕版 + SRT ----------
args = ["ffmpeg", "-y", "-v", "error", "-i", CLEAN]; fc = []; last = "0:v"
for k, (a, b, ln) in enumerate(cues):
    pth = f"{TMP}/sub_{k:02d}.png"; sub_png(pth, ln); args += ["-loop", "1", "-framerate", "30", "-t", f"{b - a:.2f}", "-i", pth]
    fc.append(f"[{k + 1}:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={b - a - .25:.2f}:d=0.25:alpha=1,setpts=PTS+{a:.3f}/TB[s{k}]")
    fc.append(f"[{last}][s{k}]overlay=0:{H - 200}:eof_action=pass[o{k}]"); last = f"o{k}"
OUT = EXP + f"/MyFilm_宣传片_{TAG}.mp4" if "--draft" not in sys.argv else TMP + "/draft.mp4"
args += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-c:v", "libx264", "-crf", "17" if "--draft" not in sys.argv else "30", "-preset", "medium" if "--draft" not in sys.argv else "ultrafast", "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart", OUT]
subprocess.run(args, check=True); print("subs", dur(OUT))
def ts(x): h, m, s = int(x // 3600), int(x % 3600 // 60), x % 60; return f"{h:02d}:{m:02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
open((EXP if "--draft" not in sys.argv else TMP) + f"/MyFilm_宣传片_{TAG}.srt", "w").write("".join(f"{k + 1}\n{ts(a)} --> {ts(b)}\n{ln}\n\n" for k, (a, b, ln) in enumerate(cues)))
json.dump(tl, open(V2 + f"/logs/final_timeline{'_short' if SHORT else ''}.json", "w"), ensure_ascii=False, indent=1); print("done")
