"""把一条连续的真人配音按停顿切成 N 句，并与字幕文案逐句对齐（无需语音识别）。
用法：python3 split_voice.py 配音.m4a lines.json out_map.json
  lines.json = ["第一句字幕", {"line": "第二句字幕", "say": "读出来的写法"}, ...]（按播出顺序）
  数字 / 英文会按读音估长度（500 → 五百 = 5 字；GeneX → 5 个字母音），复杂读法请给 "say"。
输出 out_map.json = [{"line", "a", "b", "exp"}]：每句在录音里的起止秒数 + 按字数预估的时长。
做法：10 ms 能量包络 → 低于（12% 分位 + 6 dB）且 ≥ 0.10 s 的段为停顿 → 得到若干短语 →
      动态规划把连续短语分组到 N 句，代价 = (实际时长 − 语速×字数)² / 预估时长。
必须人工核对：dur 与 exp 偏差 > 40% 的句子往往是“一口气读完两句”（没有停顿可切）→ 在该段内找能量最低点手动拆，
      且这类句子**不要真的切开音频**（切在连读的字上会重复半个音节 → 咔哒杂音），整段作为一个音频片段放进时间线，只按时间拆字幕。
"""
import sys, json, re, subprocess, numpy as np
src, lines_p, out_p = sys.argv[1:4]
x = np.frombuffer(subprocess.check_output(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-ar", "16000", "-af", "highpass=f=120", "-f", "f32le", "-"]), np.float32)
w = 160; db = 20 * np.log10(np.array([np.sqrt(np.mean(x[i:i + w] ** 2)) for i in range(0, len(x) - w, w)]) + 1e-9)
sm = np.convolve(db, np.ones(3) / 3, "same"); thr = np.percentile(sm, 12) + 6
on = next(i for i in range(len(sm)) if sm[i] > thr) / 100; off = (len(sm) - next(i for i in range(len(sm)) if sm[::-1][i] > thr)) / 100
gaps, i = [], 0
while i < len(sm):
    if sm[i] < thr:
        j = i
        while j < len(sm) and sm[j] < thr: j += 1
        if j - i >= 10 and on < i / 100 and j / 100 < off: gaps.append((i / 100, j / 100))
        i = j
    else: i += 1
b = [on] + [v for g in gaps for v in g] + [off]; phr = [(b[2 * k], b[2 * k + 1]) for k in range(len(b) // 2)]
# 连读（无停顿）的长短语：在能量最低点加“软切点”，供对齐用；软切点处不要真的切音频
sm5 = np.convolve(db, np.ones(5) / 5, "same"); soft = set()
def split_long(a, e):
    if e - a < 3.5: return [(a, e)]
    i0, i1 = int((a + .8) * 100), int((e - .8) * 100); k = i0 + int(np.argmin(sm5[i0:i1])); t = k / 100; soft.add(round(t, 2))
    return split_long(a, t) + split_long(t, e)
phr = [q for a, e in phr for q in split_long(a, e)]
raw = json.load(open(lines_p)); lines = [r["line"] if isinstance(r, dict) else r for r in raw]; n, m = len(lines), len(phr)
def spoken_len(t):
    t = re.sub(r"[，。、：；！？,.\s]", "", t); k = 0.
    for num in re.findall(r"\d+(?:\.\d+)?", t):
        ip, _, fp = num.partition("."); k += min(2 * len(ip) - 1, 9) + (1 + len(fp) if fp else 0)   # 500→5, 1200→~7, 0.85→4
    t = re.sub(r"\d+(?:\.\d+)?", "", t); k += len(re.findall(r"[A-Za-z]", t)) * .9 + len(re.sub(r"[A-Za-z]", "", t))
    return k
c = np.array([len(re.sub(r"[，。、：；！？,.\s]", "", r["say"])) if isinstance(r, dict) and r.get("say") else spoken_len(r if isinstance(r, str) else r["line"]) for r in raw], float)
rate = (off - on - sum(g[1] - g[0] for g in gaps)) / c.sum()
INF = 1e18; P = np.full((n + 1, m + 1), INF); B = np.zeros((n + 1, m + 1), int); P[0, 0] = 0
for i in range(1, n + 1):
    for j in range(i, m + 1):
        for k in range(i - 1, j):
            if P[i - 1, k] < INF:
                d = phr[j - 1][1] - phr[k][0]; cost = P[i - 1, k] + (d - rate * c[i - 1]) ** 2 / (rate * c[i - 1])
                if cost < P[i, j]: P[i, j], B[i, j] = cost, k
j, grp = m, []
for i in range(n, 0, -1): k = B[i, j]; grp.append((k, j)); j = k
out = []
for i, (k, j) in enumerate(grp[::-1]):
    a, e = phr[k][0], phr[j - 1][1]; out.append(dict(line=lines[i], a=round(a, 2), b=round(e, 2), exp=round(rate * c[i], 2)))
    flag = "  ⚠ 核对" if abs((e - a) - rate * c[i]) > .4 * rate * c[i] else ""
    if round(e, 2) in soft: flag += "  ↔ 与下一句连读：音频不要在此切开，整段放一个片段，只拆字幕"; out[-1]["joined_with_next"] = True
    print(f"{i + 1:2d} {a:6.2f}-{e:6.2f} dur {e - a:4.2f} exp {rate * c[i]:4.2f}{flag} | {lines[i]}")
json.dump(out, open(out_p, "w"), ensure_ascii=False, indent=1); print("rate s/char", round(rate, 3), "phrases", m)
