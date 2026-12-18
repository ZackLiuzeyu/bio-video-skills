"""从团队原始柱状图（GraphPad 导出）按像素测量柱高：x 轴基线 + y 轴刻度标定 → 数值（用于 2D 动画重绘，误差约 ±1%）。"""
import sys, json, numpy as np
from PIL import Image
M = (__import__("os").environ.get("PROJECT_ROOT", __import__("os").path.expanduser("~/VideoProject")) + "/02_Research_Assets/ppt_extracted/media/")
STEP = {"image52": 50, "image54": .5, "image56": .5, "image57": .5, "image58": .5, "image59": .5, "image60": .5, "image61": .5, "image62": .5}
out = {}
for name, step in STEP.items():
    g = np.asarray(Image.open(M + name + ".png").convert("L")).astype(int); h, w = g.shape; dk = g < 110
    # y 轴：最长竖直暗线所在列（左半幅）
    col_run = [max((len(s) for s in "".join("1" if v else "0" for v in dk[:, x]).split("0")), default=0) for x in range(w // 2)]
    ax = int(np.argmax(col_run))
    # 基线：y 轴右侧最长水平暗线所在行
    row_run = [max((len(s) for s in "".join("1" if v else "0" for v in dk[y, ax:]).split("0")), default=0) for y in range(h)]
    base = int(np.argmax(row_run))
    # 刻度：y 轴左侧 3–14 px 处的暗短线
    ticks = [y for y in range(h) if dk[y, max(0, ax - 14):ax - 3].sum() >= 6]
    tk = []
    for y in ticks:
        if not tk or y - tk[-1][-1] > 2: tk.append([y])
        else: tk[-1].append(y)
    tk = [sum(t) / len(t) for t in tk]
    sp = np.median(np.diff(tk)); px_per = sp / step
    # 柱：基线上方 6 px 处的非白连续段
    row = g[base - 6, ax + 4:] < 235; segs = []; x = 0
    while x < len(row):
        if row[x]:
            x0 = x
            while x < len(row) and row[x]: x += 1
            if x - x0 > 25: segs.append((ax + 4 + x0, ax + 4 + x))
        else: x += 1
    vals = []
    for a, b in segs:
        inner = g[:, a + 3:b - 3] < 235; top = base
        for y in range(base - 1, 0, -1):
            if inner[y].mean() > .8: top = y
            elif base - y > 4 and inner[y].mean() < .3 and top - y > 6: break
        # 误差线：柱中央上方的竖直暗线
        cx = (a + b) // 2; ey = top
        for y in range(top - 1, 0, -1):
            if dk[y, cx - 2:cx + 3].any(): ey = y
            elif top - y > 3: break
        vals.append([round((base - top) / px_per, 3), round((top - ey) / px_per, 3)])
    out[name] = vals; print(name, "ticks", len(tk), "px/unit", round(px_per, 1), "bars", vals)
json.dump(out, open("bar_values.json", "w"), indent=1)
