"""V2 二维动画引擎：与片头同一色板（#071A33 / #0B2B50 / #36B9D6 / #A8E8F5 / #D8A63A），PIL 逐帧绘制 → ffmpeg H.264（1080p30, CRF 16）。
照片入场方式：iris 圆形展开 / wipe 斜向擦除 / slide 侧滑 / flip 翻转 / blinds 百叶 / zoom 缩放淡入 / tiles 拼块 / drop 落下；全部带缓推（Ken Burns）。
"""
import os, math, random, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageEnhance

W, H, FPS = 1920, 1080, 30
NAVY, NAVY2, CYAN, ICE, GOLD, WHITE, RED = (7, 26, 51), (11, 43, 80), (54, 185, 214), (168, 232, 245), (216, 166, 58), (240, 248, 252), (226, 92, 80)
_FONT_CANDIDATES = [os.environ.get("FONT_PATH", ""), "~/Library/Fonts/SourceHanSans-VF.otf.ttc", "/Library/Fonts/SourceHanSans-VF.otf.ttc",   # macOS
    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Fonts\SourceHanSans-VF.otf.ttc"), r"C:\Windows\Fonts\SourceHanSans-VF.otf.ttc",   # Windows
    "~/.local/share/fonts/SourceHanSans-VF.otf.ttc", "/usr/share/fonts/opentype/source-han-sans/SourceHanSans-VF.otf.ttc"]   # Linux
FONT = next((os.path.expanduser(p) for p in _FONT_CANDIDATES if p and os.path.exists(os.path.expanduser(p))), os.path.expanduser(_FONT_CANDIDATES[1]))
ROOT = (__import__("os").environ.get("PROJECT_ROOT", __import__("os").path.expanduser("~/VideoProject")) + "")
MEDIA = ROOT + "/02_Research_Assets/ppt_extracted/media/"
PHOTOS = ROOT + "/05_Generated_Assets/v2/photos/"
_fc = {}


def F(size, wt="Medium"):
    k = (size, wt)
    if k not in _fc:
        f = ImageFont.truetype(FONT, size, index=2); f.set_variation_by_name(wt); _fc[k] = f
    return _fc[k]


def clamp(x, a=0., b=1.): return max(a, min(b, x))
def seg(f, a, b): return clamp((f - a) / max(1e-6, b - a))
def eio(t): t = clamp(t); return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2
def eo(t): t = clamp(t); return 1 - (1 - t) ** 3
def eback(t, s=1.4): t = clamp(t) - 1; return 1 + (s + 1) * t ** 3 + s * t ** 2
def lerp(a, b, t): return a + (b - a) * t


# ---------- 背景：深海军蓝径向渐变 + 暗角（与片头一致） ----------
def background(seed=0):
    y, x = np.mgrid[0:H, 0:W]; r = np.sqrt(((x - W * .5) / W) ** 2 + ((y - H * .45) / H) ** 2)
    t = np.clip(r / .75, 0, 1)[..., None]; c0 = np.array(NAVY2) * 1.05; c1 = np.array(NAVY) * .8
    img = c0 * (1 - t) + c1 * t
    rng = np.random.default_rng(seed); img += rng.normal(0, 1.2, img.shape)   # 轻微颗粒，避免色带
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


class Dust:
    """缓慢漂移的冰蓝 / 金色微粒（与三维镜头中的悬浮微尘呼应）"""
    def __init__(self, n=90, seed=1, gold=.25):
        r = random.Random(seed); self.p = [(r.random() * W, r.random() * H, r.uniform(-.25, .25), r.uniform(-.5, -.1), r.uniform(1.2, 3.4),
                                           GOLD if r.random() < gold else ICE, r.uniform(0, 6.28)) for _ in range(n)]
    def draw(self, im, f, alpha=1.):
        ov = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(ov)
        for x, y, vx, vy, s, c, ph in self.p:
            xx = (x + vx * f) % W; yy = (y + vy * f) % H; a = int(alpha * (110 + 90 * math.sin(ph + f * .05)))
            d.ellipse((xx - s, yy - s, xx + s, yy + s), fill=(*c, a))
        ov = ov.filter(ImageFilter.GaussianBlur(.8)); im.alpha_composite(ov)


# ---------- 照片：统一冷调调色 + 铺满裁切 ----------
def grade(img):
    img = ImageEnhance.Color(img).enhance(.86); img = ImageEnhance.Contrast(img).enhance(1.04)
    a = np.asarray(img).astype(np.float32); lum = a.mean(axis=2, keepdims=True) / 255
    tint = np.array([-6, 2, 14], np.float32) * (1 - lum) + np.array([-2, 0, 4], np.float32) * lum   # 暗部偏海军蓝，亮部微冷
    return Image.fromarray(np.clip(a + tint, 0, 255).astype(np.uint8))


def load(path, w, h, over=1.12, anchor=(.5, .5)):
    """按 w×h 比例铺满裁切，并预留 over 倍余量供缓推"""
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB"); tw, th = int(w * over), int(h * over)
    s = max(tw / im.width, th / im.height); im = im.resize((max(tw, int(im.width * s + .5)), max(th, int(im.height * s + .5))), Image.LANCZOS)
    x0 = int((im.width - tw) * anchor[0]); y0 = int((im.height - th) * anchor[1])
    return grade(im.crop((x0, y0, x0 + tw, y0 + th)))


def kb(big, w, h, t, z0=1.0, z1=1.08, pan=(0, 0)):
    """Ken Burns：t∈[0,1] 时从 z0 缓推到 z1，并平移 pan（像素，相对余量）"""
    z = lerp(z0, z1, t); cw = big.width / z; ch = big.height / z
    cx = big.width / 2 + pan[0] * t; cy = big.height / 2 + pan[1] * t
    cx = clamp(cx, cw / 2, big.width - cw / 2); cy = clamp(cy, ch / 2, big.height - ch / 2)
    return big.crop((int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))).resize((w, h), Image.BILINEAR)


def rounded_mask(w, h, r):
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255); return m


def card(img, r=14, border=ICE, bw=2, shadow=True):
    """圆角相框 + 细冰蓝描边 + 柔和外发光阴影，返回 RGBA（含 pad 边距）"""
    w, h = img.size; pad = 40; out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
    if shadow:
        sh = Image.new("RGBA", out.size); ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 10, pad + w, pad + h + 10), r, fill=(0, 6, 18, 170))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    ph = img.convert("RGBA"); ph.putalpha(rounded_mask(w, h, r)); out.alpha_composite(ph, (pad, pad))
    if bw: ImageDraw.Draw(out).rounded_rectangle((pad, pad, pad + w - 1, pad + h - 1), r, outline=(*border, 200), width=bw)
    return out


def with_alpha(im, a):
    if a >= .999: return im
    im = im.copy(); al = im.getchannel("A").point(lambda v: int(v * a)); im.putalpha(al); return im


def put(frame, rgba, cx, cy, a=1., scale=1.):
    if a <= .003: return
    if abs(scale - 1) > .002: rgba = rgba.resize((max(1, int(rgba.width * scale)), max(1, int(rgba.height * scale))), Image.BILINEAR)
    frame.alpha_composite(with_alpha(rgba, a), (int(cx - rgba.width / 2), int(cy - rgba.height / 2)))


def reveal(rgba, mode, p, seed=0):
    """入场遮罩：返回在进度 p 下的 RGBA 图层"""
    p = clamp(p)
    if p >= .999: return rgba
    w, h = rgba.size; m = Image.new("L", (w, h), 0); d = ImageDraw.Draw(m)
    if mode == "iris":
        rr = eo(p) * math.hypot(w, h) / 2; d.ellipse((w / 2 - rr, h / 2 - rr, w / 2 + rr, h / 2 + rr), fill=255); m = m.filter(ImageFilter.GaussianBlur(6))
    elif mode == "wipe":
        x = lerp(-60, w + h * .45 + 60, eio(p))
        d.polygon([(-10, -10), (x, -10), (x - h * .45, h + 10), (-10, h + 10)], fill=255); m = m.filter(ImageFilter.GaussianBlur(14))
    elif mode == "blinds":
        n = 8; sw = w / n
        for i in range(n):
            q = eo(seg(p, i * .06, i * .06 + .52)); d.rectangle((i * sw, 0, i * sw + sw * q + 1, h), fill=255)
    elif mode == "tiles":
        nx, ny = 6, 4; rnd = random.Random(seed); order = list(range(nx * ny)); rnd.shuffle(order)
        for k, i in enumerate(order):
            q = eo(seg(p, k / (nx * ny) * .6, k / (nx * ny) * .6 + .4))
            if q > 0:
                x0, y0 = (i % nx) * w / nx, (i // nx) * h / ny; s = (1 - q) * .5
                d.rectangle((x0 + w / nx * s, y0 + h / ny * s, x0 + w / nx * (1 - s) + 1, y0 + h / ny * (1 - s) + 1), fill=int(255 * q))
    else:
        return with_alpha(rgba, eo(p))
    al = Image.fromarray((np.asarray(rgba.getchannel("A")).astype(np.uint16) * np.asarray(m) // 255).astype(np.uint8))
    out = rgba.copy(); out.putalpha(al); return out


def light_sweep(frame, f, f0, f1, box, col=ICE, width=160, strength=90):
    """冰蓝光带扫过（与三维镜头里的扫描光呼应）"""
    t = seg(f, f0, f1)
    if t <= 0 or t >= 1: return
    x0, y0, x1, y1 = box; ov = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(ov); x = lerp(x0 - width, x1 + width, eio(t))
    d.polygon([(x - width / 2, y0), (x + width / 2, y0), (x + width / 2 - (y1 - y0) * .3, y1), (x - width / 2 - (y1 - y0) * .3, y1)], fill=(*col, strength))
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rectangle(box, fill=255)
    ov = ov.filter(ImageFilter.GaussianBlur(30)); ov.putalpha(Image.fromarray((np.asarray(ov.getchannel("A")).astype(np.uint16) * np.asarray(m) // 255).astype(np.uint8)))
    frame.alpha_composite(ov)


# ---------- 文字 ----------
def text_img(s, size, col=WHITE, wt="Medium", glow=None, spacing=0):
    f = F(size, wt); bb = f.getbbox(s); tw = sum(f.getlength(c) for c in s) + spacing * (len(s) - 1) if spacing else bb[2] - bb[0]
    pad = 30; im = Image.new("RGBA", (int(tw + 2 * pad), int(size * 1.5 + 2 * pad))); d = ImageDraw.Draw(im)
    if spacing:
        x = pad
        for c in s: d.text((x, pad), c, font=f, fill=(*col, 255)); x += f.getlength(c) + spacing
    else: d.text((pad - bb[0], pad), s, font=f, fill=(*col, 255))
    if glow:
        g = im.copy().filter(ImageFilter.GaussianBlur(10)); g2 = Image.new("RGBA", im.size, (*glow, 0)); g2.putalpha(g.getchannel("A").point(lambda v: int(v * .8)))
        out = Image.new("RGBA", im.size); out.alpha_composite(g2); out.alpha_composite(im); im = out
    return im


def type_on(frame, s, size, x, y, f, f0, col=WHITE, wt="Medium", cps=1.2, a=1., anchor="l"):
    """逐字出现（每帧 cps 字），出现字带上浮"""
    n = clamp((f - f0) * cps, 0, len(s))
    if n <= 0: return
    ft = F(size, wt); xx = x - (ft.getlength(s) if anchor == "r" else ft.getlength(s) / 2 if anchor == "c" else 0)
    ov = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(ov); sh = Image.new("RGBA", (W, H)); ds = ImageDraw.Draw(sh)
    for i, c in enumerate(s):
        q = clamp(n - i)
        if q > 0:
            d.text((xx, y + (1 - eo(q)) * 14), c, font=ft, fill=(*col, int(255 * eo(q) * a)))
            ds.text((xx + 2, y + 3 + (1 - eo(q)) * 14), c, font=ft, fill=(0, 8, 22, int(230 * eo(q) * a)), stroke_width=max(2, size // 12), stroke_fill=(0, 8, 22, int(200 * eo(q) * a)))
        xx += ft.getlength(c)
    frame.alpha_composite(sh.filter(ImageFilter.GaussianBlur(max(3, size // 9)))); frame.alpha_composite(ov)


def tag(frame, s="数据来源：团队实验", a=1., x=96, y=1040):
    d = ImageDraw.Draw(frame); d.text((x, y), s, font=F(22, "Regular"), fill=(*ICE, int(170 * a)))


# ---------- 柱状图（真实数据重绘） ----------
def bar_chart(frame, f, f0, spec, box, a=1.):
    """spec: title, unit_max, step, bars[(label, value, err, col)], sig[(i, j, text, level)]；box=(x,y,w,h)"""
    x, y, w, h = box; d = ImageDraw.Draw(frame); t = f - f0
    if t < 0: return
    al = lambda q: int(255 * clamp(q) * a)
    ft, fl, fs = F(34, "Medium"), F(26, "Regular"), F(24, "Medium")
    # 标题
    d.text((x, y - 70), spec["title"], font=ft, fill=(*WHITE, al(t / 12)))
    # 坐标轴
    q = eo(t / 14); ax_x, ax_y = x + 70, y + h
    d.line((ax_x, ax_y, ax_x, ax_y - h * q), fill=(*ICE, al(1) * 3 // 4), width=2)
    d.line((ax_x, ax_y, ax_x + (w - 70) * q, ax_y), fill=(*ICE, al(1) * 3 // 4), width=2)
    vmax, step = spec["ymax"], spec["step"]; sy = h / vmax
    v = 0.
    while v <= vmax + 1e-6:
        yy = ax_y - v * sy; d.line((ax_x - 8, yy, ax_x, yy), fill=(*ICE, al(t / 14) * 3 // 4), width=2)
        lab = f"{v:g}"; d.text((ax_x - 14 - fl.getlength(lab), yy - 16), lab, font=fl, fill=(*ICE, al(t / 14) * 3 // 4)); v += step
    n = len(spec["bars"]); slot = (w - 70) / n; bw = slot * .48
    tops = []
    for i, (lab, val, err, col) in enumerate(spec["bars"]):
        g = eo(seg(t, 10 + i * 6, 34 + i * 6)); cx = ax_x + slot * (i + .5); top = ax_y - val * sy * g; tops.append((cx, ax_y - (val + err) * sy))
        if g > 0:
            d.rectangle((cx - bw / 2, top, cx + bw / 2, ax_y - 1), fill=(*col, al(1)))
            d.rectangle((cx - bw / 2, top, cx + bw / 2, top + 3), fill=(*[min(255, c + 60) for c in col], al(1)))
            num = f"{val * g:.2f}" if vmax < 10 else f"{val * g:.0f}"
            d.text((cx - fs.getlength(num) / 2, top - 36 - (err * sy if g > .99 else 0)), num, font=fs, fill=(*WHITE, al(g)))
        ge = seg(t, 34 + i * 6, 42 + i * 6)
        if ge > 0 and err > 0:
            e0, e1 = ax_y - val * sy, ax_y - (val + err) * sy; d.line((cx, e0, cx, lerp(e0, e1, ge)), fill=(*WHITE, al(ge)), width=3)
            if ge >= 1: d.line((cx - bw * .18, e1, cx + bw * .18, e1), fill=(*WHITE, al(1)), width=3)
        lw = fl.getlength(lab); d.text((cx - lw / 2, ax_y + 12), lab, font=fl, fill=(*WHITE, al(t / 14)))
    # 显著性括线：逐条从左向右画出，再浮现 p 值
    top_all = min(tp[1] for tp in tops)
    for k, (i, j, txt, lev) in enumerate(spec.get("sig", [])):
        gs = eio(seg(t, 52 + k * 8, 64 + k * 8))
        if gs <= 0: continue
        yy = top_all - 40 - lev * 52; x0, x1 = tops[i][0], tops[j][0]
        d.line((x0, yy, lerp(x0, x1, gs), yy), fill=(*GOLD, al(1)), width=3)
        d.line((x0, yy, x0, yy + 12), fill=(*GOLD, al(1)), width=3)
        if gs >= 1: d.line((x1, yy, x1, yy + 12), fill=(*GOLD, al(1)), width=3)
        gt = seg(t, 60 + k * 8, 70 + k * 8)
        if gt > 0: tw = fs.getlength(txt); d.text(((x0 + x1) / 2 - tw / 2, yy - 34), txt, font=fs, fill=(*GOLD, al(gt)))


# ---------- 输出 ----------
class Writer:
    def __init__(self, path, crf=16):
        self.path = path; os.makedirs(os.path.dirname(path), exist_ok=True)
        self.p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                   "-c:v", "libx264", "-crf", str(crf), "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path], stdin=subprocess.PIPE)
    def write(self, im): self.p.stdin.write(im.convert("RGB").tobytes())
    def close(self): self.p.stdin.close(); self.p.wait(); print("wrote", self.path)


def run(path, n, draw, preview=None):
    """preview：只渲染这些帧到 PNG（抽查用）"""
    if preview:
        for f in preview: draw(f).convert("RGB").save(path.replace(".mp4", f"_f{f:03d}.jpg"), quality=88)
        return
    wr = Writer(path)
    for f in range(n): wr.write(draw(f))
    wr.close()


_grad = {}
def side_scrim(frame, a=1., width=1300, side="l", strength=240):
    """侧向 / 顶部渐变压暗（标题衬底，海军蓝）"""
    k = (width, side, strength)
    if k not in _grad:
        g = np.zeros((H, W), np.float32)
        if side == "l": g[:] = np.clip(1 - np.arange(W) / width, 0, 1)[None, :] ** 1.4
        elif side == "t": g[:] = (np.clip(1 - np.arange(H) / width, 0, 1) ** 1.4)[:, None]
        else: g[:] = (np.clip((np.arange(H) - (H - width)) / width, 0, 1) ** 1.4)[:, None]
        ov = Image.new("RGBA", (W, H), (*NAVY, 0)); ov.putalpha(Image.fromarray((g * strength).astype(np.uint8))); _grad[k] = ov
    frame.alpha_composite(with_alpha(_grad[k], a))
