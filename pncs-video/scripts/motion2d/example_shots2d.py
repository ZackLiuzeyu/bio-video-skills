"""V2 二维镜头：S08 GeneX 被发现 / S09R 敲低实验结果 / S10 无创检测（照片）/ S16 团队（照片）。
用法：python3 shots2d.py S08 [--check 30,120,250]   输出 v2/render/2d/<shot>.mp4
结果图表：柱高按团队原图像素测量（measure_bars.py → bar_values.json）重绘；p 值、组别照抄原图。原始图表以白底卡片原样展示，不改动内容。
"""
import sys, os, json
from mg import *

OUT = ROOT + "/05_Generated_Assets/v2/render/2d"; os.makedirs(OUT, exist_ok=True)
shot = sys.argv[1]; chk = [int(x) for x in sys.argv[sys.argv.index("--check") + 1].split(",")] if "--check" in sys.argv else None
BG = background().convert("RGBA"); dust = Dust(80)
BV = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bar_values.json")))


def base(f, da=1.):
    im = BG.copy(); dust.draw(im, f, da); return im


def fig(name, maxw, maxh, crop=None, pad=18):
    """团队原始图表：白底纸卡，原样缩放（不改图）"""
    im = ImageOps.exif_transpose(Image.open(MEDIA + name)).convert("RGB")
    if crop: im = im.crop(crop)
    s = min(maxw / im.width, maxh / im.height); im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    paper = Image.new("RGB", (im.width + 2 * pad, im.height + 2 * pad), (255, 255, 255)); paper.paste(im, (pad, pad))
    return card(paper, r=10, border=ICE, bw=2)


# =====================================================================
if shot == "S08":     # 10 s：测序筛选流程逐格揭示 → GeneX 高亮 → 与临床指标相关性（6 个散点图翻入）
    N = 300
    pipe = fig("image49.png", 1640, 520); PW = pipe.width
    PNL = []
    g47 = Image.open(MEDIA + "image47.jpeg"); cw, chh = g47.width // 2, g47.height // 3
    for r in range(3):
        for c in range(2): PNL.append(fig("image47.jpeg", 430, 300, crop=(c * cw, r * chh, (c + 1) * cw, (r + 1) * chh), pad=10))
    T1 = text_img("GeneX", 150, GOLD, "Bold", glow=GOLD)

    def draw(f):
        im = base(f)
        # —— 第一段：四步筛选流程（0–150）
        a1 = 1 - eo(seg(f, 138, 158)); y1 = 470 - 40 * eo(seg(f, 138, 158))
        if a1 > 0:
            type_on(im, "外泌体测序 · 多维筛选", 44, 140, 150, f, 4, WHITE, "Medium", a=a1)
            # 自左至右四格依次揭示，扫描线前导
            p = seg(f, 14, 112); mask_x = int(PW * eio(p))
            lay = pipe.copy(); al = np.asarray(lay.getchannel("A")).copy(); al[:, mask_x:] = 0; lay.putalpha(Image.fromarray(al))
            sc = 1 + .05 * eio(seg(f, 100, 150)); put(im, lay, W / 2, y1, a1, sc)
            if 0 < p < 1:
                x = W / 2 - PW / 2 + mask_x; ov = Image.new("RGBA", (W, H)); ImageDraw.Draw(ov).rectangle((x - 3, y1 - 250, x + 3, y1 + 250), fill=(*ICE, 230))
                im.alpha_composite(ov.filter(ImageFilter.GaussianBlur(4))); im.alpha_composite(ov)
        # —— 第二段：GeneX + 相关性（150–300）
        if f >= 146:
            q = eo(seg(f, 146, 170)); put(im, T1, 360, 330 - 30 * (1 - q), q)
            type_on(im, "疾病组 患者外泌体中表达升高", 40, 140, 450, f, 168, WHITE, "Medium", cps=1.4)
            type_on(im, "与白蛋白、尿素氮、肌酐、补体 C3/C4、IgG", 30, 140, 530, f, 190, ICE, "Regular", cps=1.6)
            type_on(im, "等临床指标显著相关", 30, 140, 578, f, 214, ICE, "Regular", cps=1.6)
            for i, pn in enumerate(PNL):
                c, r = i % 2, i // 2; cx = 1170 + c * 470; cy = 230 + r * 315
                pr = seg(f, 160 + i * 9, 184 + i * 9)
                if pr > 0:
                    sx = max(.02, eo(pr)); lay = pn.resize((max(1, int(pn.width * sx)), pn.height), Image.BILINEAR)   # 卡片翻入
                    put(im, lay, cx, cy, min(1, pr * 2), 1 + .03 * seg(f, 184, 300))
            light_sweep(im, f, 236, 276, (920, 60, 1860, 1020))
            tag(im, "数据来源：团队外泌体测序与临床样本分析", a=seg(f, 170, 190))
        return im
    run(OUT + "/S08_GeneX_2d.mp4", N, draw, chk)

# =====================================================================
elif shot == "S09R":   # 9 s：敲低 GeneX 的细胞实验结果（柱状图重绘 + 原始 WB）
    N = 270; C1, C2 = (92, 170, 205), GOLD
    def bars(name, labs, cols): return [(l, v, e, c) for l, (v, e), c in zip(labs, BV[name], cols)]
    A = [dict(title="GeneX mRNA", ymax=1.5, step=.5, bars=bars("image54", ("Ctrl", "NC", "si-GeneX"), (C1, C1, C2)),
              sig=[(0, 1, "ns", 0), (1, 2, "* p=0.015", 1), (0, 2, "* p=0.0xx", 2)]),
         dict(title="蛋白X 蛋白 / GAPDH", ymax=1.5, step=.5, bars=bars("image56", ("Ctrl", "NC", "si-GeneX"), (C1, C1, C2)),
              sig=[(0, 1, "ns", 0), (1, 2, "** p=0.0xx", 1), (0, 2, "** p=0.002", 2)])]
    B = [dict(title="IL-6", ymax=1.5, step=.5, bars=bars("image57", ("NC", "si-GeneX"), (C1, C2)), sig=[(0, 1, "* p=0.0xx", 0)]),
         dict(title="TNF-α", ymax=1.5, step=.5, bars=bars("image58", ("NC", "si-GeneX"), (C1, C2)), sig=[(0, 1, "* p=0.0xx", 0)]),
         dict(title="Hamp", ymax=2.0, step=.5, bars=bars("image60", ("NC", "si-GeneX"), (C1, C2)), sig=[(0, 1, "** p=0.0xx", 0)]),
         dict(title="Fth1", ymax=2.0, step=.5, bars=bars("image61", ("NC", "si-GeneX"), (C1, C2)), sig=[(0, 1, "** p=0.0xx", 0)]),
         dict(title="SLC40A1", ymax=2.0, step=.5, bars=bars("image62", ("NC", "si-GeneX"), (C1, C2)), sig=[(0, 1, "** p=0.0xx", 0)])]
    WB = fig("image55.png", 520, 300)

    def draw(f):
        im = base(f)
        type_on(im, "敲低 GeneX 后 · 细胞实验", 46, 120, 70, f, 2, WHITE, "Medium")
        # 第一段：敲低效率（0–125）
        if f < 132:
            a = 1 - eo(seg(f, 112, 130)); lay = Image.new("RGBA", (W, H))
            bar_chart(lay, f, 6, A[0], (150, 330, 470, 480)); bar_chart(lay, f, 16, A[1], (760, 330, 470, 480))
            put(lay, reveal(WB, "iris", seg(f, 40, 70)), 1560, 560, 1); ImageDraw.Draw(lay).text((1360, 380), "Western blot", font=F(28), fill=(*ICE, int(255 * seg(f, 60, 75))))
            type_on(lay, "敲低效率验证", 30, 120, 150, f, 10, ICE, "Regular", cps=1.5)
            put(im, lay, W / 2, H / 2 - 40 * (1 - a), a)
        # 第二段：炎症因子 + 铁代谢相关基因（120–270）
        if f >= 118:
            lay = Image.new("RGBA", (W, H)); t0 = 118
            for i, sp in enumerate(B):
                bar_chart(lay, f, t0 + 6 + i * 8, sp, (110 + i * 352, 380, 280, 450))
            d = ImageDraw.Draw(lay); q1, q2 = seg(f, t0, t0 + 14), seg(f, t0 + 18, t0 + 32)
            d.line((140, 230, 140 + 560 * eo(q1), 230), fill=(*CYAN, int(255 * q1)), width=3); d.line((844, 230, 844 + 940 * eo(q2), 230), fill=(*GOLD, int(255 * q2)), width=3)
            type_on(lay, "炎症因子表达下降", 32, 140, 180, f, t0 + 4, CYAN, "Medium", cps=1.4)
            type_on(lay, "铁代谢相关基因表达上调", 32, 844, 180, f, t0 + 20, GOLD, "Medium", cps=1.4)
            im.alpha_composite(lay)
        light_sweep(im, f, 226, 262, (100, 300, 1840, 880), strength=60)
        tag(im, "数据来源：团队细胞实验（qPCR / Western blot），柱高按原图重绘", a=seg(f, 10, 30))
        return im
    run(OUT + "/S09R_results_2d.mp4", N, draw, chk)

# =====================================================================
elif shot == "S10":    # 9 s：竖幅三联屏交错滑入 → 圆形展开全屏 → 斜向擦除 + 样本卡片落下
    N = 270
    tri = [load(PHOTOS + n, 600, 1000, 1.1) for n in ("image72.jpg", "image63.jpg", "image187.jpg")]
    big1 = load(PHOTOS + "image130.jpg", W, H, 1.12); big2 = load(PHOTOS + "image71.jpg", W, H, 1.12)
    tube = card(load(PHOTOS + "image227.jpg", 560, 360, 1.0), r=12)
    def draw(f):
        im = base(f)
        # 三联屏（0–100）
        if f < 104:
            a = 1 - eo(seg(f, 88, 104))
            for i, b in enumerate(tri):
                p = eo(seg(f, i * 8, 30 + i * 8)); dy = (1 - p) * (H if i % 2 == 0 else -H)
                ph = card(kb(b, 600, 1000, f / 104, 1.0, 1.06, (0, -20)), r=10, bw=1, shadow=False)
                put(im, ph, 340 + i * 620, H / 2 + dy, a)
            type_on(im, "从发现走向检测", 54, W / 2, 470, f, 30, WHITE, "Bold", cps=1, a=a, anchor="c") if False else None
        # 圆形展开（92–190）
        if 92 <= f < 196:
            a = 1 - eo(seg(f, 180, 196)); ph = kb(big1, W, H, seg(f, 92, 196), 1.0, 1.08, (60, 0)).convert("RGBA")
            put(im, reveal(ph, "iris", seg(f, 92, 122)), W / 2, H / 2, a)
            side_scrim(im, a * seg(f, 108, 128))
            type_on(im, "从发现走向检测", 64, 140, 380, f, 116, WHITE, "Bold", cps=1, a=a)
            type_on(im, "基于外泌体 GeneX 的无创检测", 44, 140, 480, f, 128, GOLD, "Medium", cps=1.2, a=a)
        # 斜向擦除 + 卡片落下（180–270）
        if f >= 180:
            ph = kb(big2, W, H, seg(f, 180, 270), 1.02, 1.1, (-50, 0)).convert("RGBA"); put(im, reveal(ph, "wipe", seg(f, 180, 212)), W / 2, H / 2)
            side_scrim(im, seg(f, 196, 220))
            p = eback(seg(f, 204, 226)); put(im, tube, 470, 640 - (1 - p) * 500, min(1, seg(f, 204, 212) * 1.5), 1)
            type_on(im, "血浆 / 尿液样本", 40, 140, 230, f, 214, WHITE, "Medium", cps=1.2)
            type_on(im, "→ 外泌体富集 → GeneX 检测", 34, 140, 300, f, 226, GOLD, "Medium", cps=1.4)
        return im
    run(OUT + "/S10_detect_2d.mp4", N, draw, chk)

# =====================================================================
elif shot == "S16":    # 13 s：照片拼块墙逐格翻入 → 推进到合影全屏 → 胶片带横移（医院走访、比赛、会议；1 分钟版要求横移段停留更久）
    N = 390
    names = ["image195.jpg", "image187.jpg", "image148.jpg", "image17.jpg", "image206.jpg", "image196.jpg", "image130.jpg", "image149.jpg",
             "image227.jpg", "image203.jpg", "image71.jpg", "image200.jpg"]
    TW, TH, GX, GY = 420, 260, 452, 292
    tiles = [load(PHOTOS + n, TW, TH, 1.06) for n in names]; HERO = 5
    hero = load(PHOTOS + "image196.jpg", W, H, 1.1)
    strip = [card(load(PHOTOS + n, 520, 340, 1.0), r=10) for n in ("image204.jpg", "image150.jpg", "image151.jpg", "image198.jpg", "image23.jpg", "image265.jpg", "image200.jpg")]
    def draw(f):
        im = base(f)
        if f < 150:      # 拼块墙
            z = 1 + .12 * eio(seg(f, 70, 140)); cxh, cyh = W / 2 + (HERO % 4 - 1.5) * GX, H / 2 + (HERO // 4 - 1) * GY
            zz = 1 + 2.6 * eio(seg(f, 112, 150)); z *= zz
            fx, fy = lerp(W / 2, cxh, eio(seg(f, 100, 150))), lerp(H / 2, cyh, eio(seg(f, 100, 150)))
            lay = Image.new("RGBA", (W, H))
            for i, t in enumerate(tiles):
                c, r = i % 4, i // 4; p = seg(f, 4 + ((c + r * 2) % 7) * 7, 26 + ((c + r * 2) % 7) * 7)
                if p <= 0: continue
                ph = kb(t, TW, TH, f / 150, 1.0, 1.05); sx = max(.02, eo(p))
                cd = card(ph, r=8, bw=1, shadow=False).resize((max(1, int((TW + 80) * sx)), TH + 80), Image.BILINEAR)
                x = W / 2 + (c - 1.5) * GX; y = H / 2 + (r - 1) * GY
                put(lay, cd, W / 2 + (x - fx) * z, H / 2 + (y - fy) * z, min(1, p * 2), z)
            im.alpha_composite(lay)
        if 136 <= f < 226:   # 合影全屏
            a = eo(seg(f, 136, 152)) * (1 - eo(seg(f, 212, 226)))
            put(im, kb(hero, W, H, seg(f, 136, 226), 1.0, 1.07, (0, -30)).convert("RGBA"), W / 2, H / 2, a)
            side_scrim(im, a, 380, "t", 225)
            type_on(im, "扎根真实需求", 72, W / 2, 70, f, 156, WHITE, "Bold", cps=.8, a=a, anchor="c")
        if f >= 212:         # 胶片带
            a = eo(seg(f, 212, 230)); off = (f - 212) * 9.5
            for i, c in enumerate(strip):
                x = 200 + i * 570 - off; y = 470 + (40 if i % 2 else -40)
                put(im, c, x, y, a)
            type_on(im, "扎根真实需求", 60, W / 2, 110, f, 222, WHITE, "Bold", cps=1, anchor="c")
            type_on(im, "临床调研 · 样本积累 · 科研协作 · 成果转化", 30, W / 2, 200, f, 230, GOLD, "Regular", cps=1.6, anchor="c")
        return im
    run(OUT + "/S16_team_2d.mp4", N, draw, chk)

# =====================================================================
elif shot == "S05":    # 8 s：分屏 —— 左“传统免疫指标”（冷蓝）照片组，金色分界线自左向右推移，右侧“铁代谢调控”（暖金）照片组逐张推出
    N = 240
    L = [load(PHOTOS + n, 620, 420, 1.08) for n in ("image71.jpg", "image227.jpg", "image187.jpg")]
    R = [load(PHOTOS + n, 620, 420, 1.08) for n in ("image130.jpg", "image63.jpg", "image64.jpg")]
    def tint(im, col, k):
        a = np.asarray(im).astype(np.float32); g = a.mean(axis=2, keepdims=True)
        return Image.fromarray(np.clip(a * (1 - k) + g * k * np.array(col, np.float32) / 160, 0, 255).astype(np.uint8))
    LB = [card(tint(x, CYAN, .45), r=10) for x in L]; RB = [card(tint(x, GOLD, .40), r=10) for x in R]
    def draw(f):
        im = base(f)
        dv = lerp(W * .9, W * .5, eio(seg(f, 80, 130)))   # 分界线位置
        # 左组：自左依次滑入，阶梯排布
        for i, c in enumerate(LB):
            p = eo(seg(f, 6 + i * 10, 34 + i * 10)); x = lerp(-400, (330, 600, 450)[i], p); y = (400, 560, 730)[i]
            put(im, c, x, y, p, .74)
        # 右组：分界线越过后自右推出（缩放弹入）
        for i, c in enumerate(RB):
            p = eback(seg(f, 112 + i * 12, 136 + i * 12)); put(im, c, (1320, 1590, 1440)[i] + (1 - p) * 120, (400, 560, 730)[i], min(1, seg(f, 112 + i * 12, 122 + i * 12) * 1.5), .74 * max(.3, p))
        # 分界光线
        ov = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(ov); a = int(255 * seg(f, 20, 40))
        d.rectangle((dv - 2, 0, dv + 2, H), fill=(*GOLD, a)); g = ov.filter(ImageFilter.GaussianBlur(14)); im.alpha_composite(g); im.alpha_composite(g); im.alpha_composite(ov)
        type_on(im, "传统免疫指标", 50, 110, 90, f, 14, ICE, "Bold", cps=.9)
        type_on(im, "Immune indicators", 26, 112, 160, f, 22, CYAN, "Regular", cps=1.6, a=1 - seg(f, 150, 170) * .5)
        type_on(im, "铁代谢调控", 54, 1810, 90, f, 120, GOLD, "Bold", cps=.9, anchor="r")
        type_on(im, "Iron metabolism", 26, 1810, 164, f, 128, GOLD, "Regular", cps=1.6, anchor="r")
        q = seg(f, 150, 180)
        if q > 0:   # 箭头：研究视角延伸
            d = ImageDraw.Draw(im); y = 128; x0, x1 = 470, 470 + 1010 * eio(q)
            d.line((x0, y, x1, y), fill=(*GOLD, 230), width=5)
            if q >= 1: d.polygon([(x1 + 4, y), (x1 - 22, y - 14), (x1 - 22, y + 14)], fill=(*GOLD, 230))
        return im
    run(OUT + "/S05_shift_2d.mp4", N, draw, chk)

# =====================================================================
elif shot in ("B2", "B3"):   # 2.5 s 章节过渡卡：金线自中心展开 → 章节号 + 标题逐字出现 → 光带扫过，衔接动画 → 成果 / 成果 → 商业
    N = 78
    num, title, sub = {"B2": ("01", "临床验证", "Clinical validation"), "B3": ("02", "成果转化", "From lab to application")}[shot]
    def draw(f):
        im = base(f, 1.4); d = ImageDraw.Draw(im); q = eio(seg(f, 0, 22)); cx, y = W / 2, 560
        d.line((cx - 520 * q, y, cx + 520 * q, y), fill=(*GOLD, int(230 * q)), width=3)
        for k in range(14):   # 线两端的金色微粒
            t = seg(f, 6 + k, 40 + k); x = cx + (1 if k % 2 else -1) * (520 * q + 30 * t * (k % 5 + 1))
            if 0 < t < 1: r = 3 * (1 - t) + 1; d.ellipse((x - r, y - r + 8 * math.sin(k + f * .2), x + r, y + r + 8 * math.sin(k + f * .2)), fill=(*GOLD, int(220 * (1 - t))))
        type_on(im, num, 34, cx, 400, f, 10, GOLD, "Medium", cps=.5, anchor="c")
        type_on(im, title, 84, cx, 440, f, 14, WHITE, "Bold", cps=.35, anchor="c")
        type_on(im, sub, 30, cx, 590, f, 26, ICE, "Regular", cps=1.5, anchor="c")
        light_sweep(im, f, 46, 76, (0, 380, W, 660), GOLD, 200, 70)
        return im
    run(OUT + f"/{shot}_chapter_2d.mp4", N, draw, chk)

# =====================================================================
elif shot == "S14":   # 14 s 商业模式（据《修改建议》《商业测算底稿》）：B2B2C 交易闭环 → 自下而上市场测算 → 商业化五年路径
    N = 420; C1 = (92, 170, 205)
    def node(d, x, y, w, h, t1, t2, a, col=ICE):
        d.rounded_rectangle((x - w / 2, y - h / 2, x + w / 2, y + h / 2), radius=18, fill=(10, 34, 66, int(225 * a)), outline=(*col, int(230 * a)), width=2)
        f1, f2 = F(34, "Bold"), F(22, "Regular")
        d.text((x - f1.getlength(t1) / 2, y - 36), t1, font=f1, fill=(*WHITE, int(255 * a))); d.text((x - f2.getlength(t2) / 2, y + 12), t2, font=f2, fill=(*col, int(230 * a)))
    def flow(d, p0, p1, f, f0, col, dots=True):
        q = eio(seg(f, f0, f0 + 16))
        if q <= 0: return
        x0, y0 = p0; x1, y1 = p1; xe, ye = lerp(x0, x1, q), lerp(y0, y1, q)
        d.line((x0, y0, xe, ye), fill=(*col, 200), width=3)
        if q >= 1:
            ang = math.atan2(y1 - y0, x1 - x0); d.polygon([(x1, y1), (x1 - 16 * math.cos(ang - .45), y1 - 16 * math.sin(ang - .45)), (x1 - 16 * math.cos(ang + .45), y1 - 16 * math.sin(ang + .45))], fill=(*col, 230))
            if dots:
                for k in range(3):
                    t = ((f - f0) / 40 + k / 3) % 1; px, py = lerp(x0, x1, t), lerp(y0, y1, t); d.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(*col, 255))
    REV = [18.4, 110.6, 331.8, 835.6, 1536.0]; HOS = [10, 30, 60, 100, 150]
    def draw(f):
        im = base(f)
        # ---- A：B2B2C 交易闭环（0–150）
        if f < 156:
            a = 1 - eo(seg(f, 138, 154)); lay = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(lay)
            P = [(330, 470), (960, 470), (1590, 470), (1590, 790), (960, 790), (330, 790)]
            T = [("项目公司", "核心技术 · 临床验证 · 学术推广", GOLD), ("委托生产", "成熟 IVD 企业标准化生产", ICE), ("医疗机构采购", "三甲 / 专科中心 / 第三方检验(ICL)", ICE),
                 ("专科医生开单", "风湿免疫科 · 肾内科", C1), ("检验科检测", "现有荧光定量 PCR 仪", C1), ("患者院内检测", "早期识别 · 定期随访", C1)]
            for i, ((x, y), (t1, t2, c)) in enumerate(zip(P, T)):
                p = eback(seg(f, 8 + i * 12, 26 + i * 12))
                if p > 0: node(d, x, y + (1 - p) * 30, 470, 130, t1, t2, clamp(p), c)
            for i in range(5):
                (x0, y0), (x1, y1) = P[i], P[i + 1]
                if y0 == y1: s = 1 if x1 > x0 else -1; flow(d, (x0 + s * 245, y0), (x1 - s * 245, y1), f, 22 + i * 12, GOLD if i < 2 else C1)
                else: flow(d, (x0, y0 + 70), (x1, y1 - 70), f, 22 + i * 12, C1)
            q = seg(f, 90, 120)   # 复购回路
            if q > 0:
                d.arc((90, 520, 330, 740), 90, 90 + 180 * eio(q), fill=(*GOLD, 230), width=4)
                type_on(lay, "持续复购", 30, 40, 610, f, 104, GOLD, "Bold", cps=.6)
            type_on(lay, "B2B2C 试剂耗材模式", 56, 120, 96, f, 2, WHITE, "Bold", cps=.8)
            type_on(lay, "医疗机构持续采购 · 患者院内复诊检测 · 与常规检测并行互补", 28, 120, 182, f, 14, GOLD, "Regular", cps=1.6)
            put(im, lay, W / 2, H / 2 - 30 * (1 - a), a)
        # ---- B：自下而上市场测算（140–290）
        if 140 <= f < 296:
            t0 = 140; a = eo(seg(f, t0, t0 + 16)) * (1 - eo(seg(f, 278, 294))); lay = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(lay)
            type_on(lay, "自下而上测算市场空间", 52, 120, 96, f, t0 + 4, WHITE, "Bold", cps=.8)
            type_on(lay, "患者数 × 年检测频次 × 单次价格", 28, 120, 176, f, t0 + 14, GOLD, "Regular", cps=1.6)
            R = [("全球理论市场", "17.10 亿元/年", 330, C1), ("国内理论市场", "4.26 亿元/年", 245, ICE), ("国内可服务市场", "1.60 亿元/年", 165, CYAN), ("国内同类品类市场", "4,420 万元/年", 92, GOLD)]
            cx, cy = 600, 640
            for i, (t1, t2, r, c) in enumerate(R):
                p = eback(seg(f, t0 + 12 + i * 14, t0 + 32 + i * 14))
                if p <= 0: continue
                rr = r * p; d.ellipse((cx - rr, cy + r - 2 * rr, cx + rr, cy + r), fill=(*[int(v * .35) for v in c], int(150 * clamp(p))), outline=(*c, int(230 * clamp(p))), width=3)
                ly = cy + r - 2 * r + 14 if i < 3 else cy + r - 92 - 26
                lx = 990; yy = 330 + i * 112; g = seg(f, t0 + 24 + i * 14, t0 + 36 + i * 14)
                if g > 0:
                    d.line((cx + (r * .7 if i < 3 else 40), cy + r - 2 * r + 30 if i < 3 else cy + r - 92, lx - 16, yy + 30), fill=(*c, int(160 * g)), width=2)
                    d.text((lx, yy), t1, font=F(28, "Regular"), fill=(*c, int(255 * g))); d.text((lx + 300, yy - 8), t2, font=F(44, "Bold"), fill=(*WHITE, int(255 * g)))
            g = seg(f, t0 + 86, t0 + 104)
            if g > 0:   # 动态监测占比
                x, y, w = 990, 800, 780; d.text((x, y - 50), "国内理论价值构成", font=F(26, "Regular"), fill=(*ICE, int(230 * g)))
                d.rounded_rectangle((x, y, x + w, y + 46), radius=10, fill=(20, 50, 90, int(220 * g)))
                d.rounded_rectangle((x, y, x + w * .234 * eio(g), y + 46), radius=10, fill=(*C1, int(240 * g)))
                d.rounded_rectangle((x + w * .234, y, x + w * .234 + w * .766 * eio(seg(f, t0 + 96, t0 + 116)), y + 46), radius=10, fill=(*GOLD, int(240 * g)))
                d.text((x + 10, y + 56), "早期识别 23.4%", font=F(24), fill=(*C1, int(255 * g)))
                g2 = seg(f, t0 + 108, t0 + 120); d.text((x + w * .234 + 10, y + 56), "动态监测 76.6% · 高频复购是收入核心", font=F(24), fill=(*GOLD, int(255 * g2)))
            put(im, lay, W / 2, H / 2, a)
        # ---- C：商业化五年路径（280–420）
        if f >= 280:
            t0 = 280; a = eo(seg(f, t0, t0 + 16)); lay = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(lay)
            type_on(lay, "从标杆医院到全国专科网络", 52, 120, 96, f, t0 + 4, WHITE, "Bold", cps=.8)
            steps = ["多中心临床证据", "专家学术推广", "标杆医院准入", "分层渠道复制"]
            x = 120
            for i, s in enumerate(steps):
                g = seg(f, t0 + 10 + i * 8, t0 + 22 + i * 8); ft = F(26, "Medium"); w = ft.getlength(s) + 48
                if g > 0:
                    d.rounded_rectangle((x, 190, x + w, 240), radius=25, fill=(10, 34, 66, int(230 * g)), outline=(*GOLD, int(220 * g)), width=2); d.text((x + 24, 196), s, font=ft, fill=(*WHITE, int(255 * g)))
                    if i < 3: d.text((x + w + 10, 194), "→", font=ft, fill=(*GOLD, int(255 * g)))
                x += w + 52
            bx, by, bw_, bh = 260, 330, 1400, 460; ax_y = by + bh; slot = bw_ / 5
            d.line((bx, ax_y, bx + bw_ * eo(seg(f, t0 + 8, t0 + 24)), ax_y), fill=(*ICE, 200), width=2)
            pts = []
            for i, (v, hn) in enumerate(zip(REV, HOS)):
                g = eo(seg(f, t0 + 24 + i * 9, t0 + 48 + i * 9)); cx = bx + slot * (i + .5); h = bh * .86 * v / 1536 * g
                d.text((cx - 50, ax_y + 14), f"第 {i + 1} 年", font=F(26), fill=(*WHITE, int(255 * seg(f, t0 + 16, t0 + 30))))
                if g > 0:
                    d.rectangle((cx - 70, ax_y - max(h, 1), cx + 70, ax_y), fill=(*GOLD, 235)); s = f"{v * g:,.1f}"
                    d.text((cx - F(30, "Bold").getlength(s) / 2, ax_y - h - 44), s, font=F(30, "Bold"), fill=(*WHITE, int(255 * g)))
                pts.append((cx, ax_y - bh * .86 * hn / 150, seg(f, t0 + 60 + i * 8, t0 + 70 + i * 8), hn))
            for i, (x1, y1, g, hn) in enumerate(pts):
                if g <= 0: continue
                t = f"年末 {hn} 家医院"; ft = F(24, "Medium"); w = ft.getlength(t) + 28
                d.rounded_rectangle((x1 - w / 2, ax_y + 58, x1 + w / 2, ax_y + 96), radius=19, fill=(8, 40, 70, int(230 * g)), outline=(*CYAN, int(230 * g)), width=2)
                d.text((x1 - w / 2 + 14, ax_y + 62), t, font=ft, fill=(*CYAN, int(255 * g)))
            g = seg(f, t0 + 30, t0 + 44)
            d.text((bx, by - 50), "年度试剂销售收入（万元）", font=F(26), fill=(*GOLD, int(255 * g)))
            put(im, lay, W / 2, H / 2, a)
        tag(im, "商业模型测算：按单价 P 元/盒、以获批具备院内采购条件为商业化第 1 年；患者规模参考公开流行病学研究，渗透率与频次为模型假设", a=min(1, f / 20))
        return im
    run(OUT + "/S14_business_2d.mp4", N, draw, chk)
