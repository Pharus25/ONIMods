"""手绘风画笔：粗细不匀的黑描边 + 平涂 + 硬边阴影 + 零散划痕。单位与 kanim 相同（200 单位一格），y 向下，地面在 y=0。"""
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

K = 4  # 先放大 4 倍画，再缩小
INK = (22, 18, 24)


def curve(pts, closed=True, step=1.):
    """平滑曲线穿过各点；三元组 (x, y, 'c') 表示尖角。"""
    P = np.array([p[:2] for p in pts], float); C = [len(p) > 2 for p in pts]; n = len(P); out = []
    for i in range(n if closed else n - 1):
        j = (i + 1) % n; a, b = P[i], P[j]; d = np.linalg.norm(b - a) or 1

        def tan(k, prev, nxt):
            if C[k] or (not closed and k in (0, n - 1)): return b - a
            u, v = P[k] - P[prev], P[nxt] - P[k]; lu, lv = np.linalg.norm(u) or 1, np.linalg.norm(v) or 1
            t = u / lu * lv + v / lv * lu; return t / (np.linalg.norm(t) or 1) * d
        t0, t1 = tan(i, i - 1, j), tan(j, i, (j + 1) % n); s = np.linspace(0, 1, max(3, int(d / step)), endpoint=False)[:, None]
        out.append((2 * s**3 - 3 * s**2 + 1) * a + (s**3 - 2 * s**2 + s) * t0 + (3 * s**2 - 2 * s**3) * b + (s**3 - s**2) * t1)
    if not closed: out.append(P[-1:])
    return np.vstack(out)


def ell(x, y, rx, ry=None, a0=0, a1=360):
    t = np.radians(np.linspace(a0, a1, 73)); return np.c_[x + rx * np.cos(t), y + (ry or rx) * np.sin(t)]


def box(x0, y0, x1, y1, r=5):
    """圆角矩形。"""
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    return np.vstack([ell(x, y, r, r, a, a + 90)[::6] for x, y, a in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270))])


def tube(center, w):
    """沿中线的管子，返回 (轮廓, 中线, 法线)。"""
    c = curve(center, False); t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; n = np.c_[-t[:, 1], t[:, 0]]
    return np.vstack([c + n * w / 2, (c - n * w / 2)[::-1]]), c, n


class Pen:
    """一张画布。blueprint=True 时只画白线，用来生成放置建筑时的线稿。"""
    def __init__(s, x0, y0, x1, y1, seed=1, blueprint=False):
        s.o = np.array([x0, y0], float); s.size = (int((x1 - x0) * K), int((y1 - y0) * K)); s.im = Image.new('RGBA', s.size); s.rng = np.random.default_rng(seed); s.bp = blueprint; s.last = None

    def px(s, p): return [tuple(q) for q in (np.asarray(p, float) - s.o) * K]
    def blank(s): return Image.new('L', s.size)
    def mask(s, pts): m = s.blank(); ImageDraw.Draw(m).polygon(s.px(pts), fill=255); return m

    def paint(s, m, color, alpha=1.):
        if alpha < 1: m = m.point(lambda v: int(v * alpha))
        top = Image.new('RGBA', s.size, (*color, 0)); top.putalpha(m); s.im.alpha_composite(top)

    def erase(s, pts): s.im.putalpha(ImageChops.subtract(s.im.getchannel('A'), s.mask(pts)))

    def stroke(s, c, w, taper=False, closed=False):
        """粗细和走向都有一点抖的线。"""
        c = np.asarray(c, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        if closed: c = np.vstack([c, c[:1]]); d = np.r_[d, d[-1] + np.linalg.norm(c[-1] - c[-2])]
        n = max(4, int(d[-1] * 1.6)); q = np.linspace(0, d[-1], n); c = np.c_[np.interp(q, d, c[:, 0]), np.interp(q, d, c[:, 1])]; k = max(4, int(d[-1] / 16))

        def noise():
            z = s.rng.normal(0, 1, k).clip(-1.6, 1.6)
            if closed: z[-1] = z[0]
            return np.interp(np.linspace(0, k - 1, n), np.arange(k), z)
        r = w / 2 * (1 + .16 * noise()); c = c + np.c_[noise(), noise()] * min(.45, w * .1)
        if taper: r = r * np.clip(np.sin(np.linspace(.1, np.pi - .1, n)) * 1.6, .2, 1)
        m = s.blank(); g = ImageDraw.Draw(m)
        for (x, y), z in zip(s.px(c), r * K): g.ellipse((x - z, y - z, x + z, y + z), fill=255)
        return m

    def line(s, pts, w=3, color=INK, clip=None, taper=True, closed=False, alpha=1., detail=False):
        """detail=True 的线太碎，线稿里不画。"""
        if s.bp and detail: return
        m = s.stroke(pts, w, taper, closed)
        if clip is not None: m = ImageChops.multiply(m, clip)
        s.paint(m, (255, 255, 255) if s.bp else color, alpha)

    def shape(s, pts, color, w=6, dark=None, light=None, right=0, left=0, bottom=0, top=0, scratch=0, hatch=0, curved=True):
        """一块平涂加描边。right/bottom 是暗面宽度，left/top 是亮面宽度，scratch 是划痕条数，hatch 是暗面上排线的条数。"""
        pts = np.asarray(pts, float); m = s.mask(pts); s.last = m
        if s.bp: s.im.putalpha(ImageChops.subtract(s.im.getchannel('A'), m))
        else:
            dark = dark or tuple(int(v * .68) for v in color); light = light or tuple(int(v + (255 - v) * .38) for v in color); s.paint(m, color)
            cut = lambda dx, dy: ImageChops.subtract(m, ImageChops.offset(m, int(dx * K), int(dy * K)))
            if left: s.paint(cut(left, 0), light)
            if top: s.paint(cut(0, top), light)
            if right: s.paint(cut(-right, 0), dark)
            if bottom: s.paint(cut(0, -bottom), dark)
            lo, hi = pts.min(0), pts.max(0)
            for _ in range(scratch):
                p = s.rng.uniform(lo, hi); a = s.rng.choice([-1.1, -.9, .5, 1.2]) + s.rng.normal(0, .2); d = np.array([np.cos(a), np.sin(a)]) * s.rng.uniform(4, 9); s.line([p, p + d], 1.6, dark if s.rng.random() < .5 else INK, m, alpha=.85)
            if hatch:
                for y in s.rng.uniform(lo[1] + 8, hi[1] - 12, max(1, hatch // 4)):  # 三五成群，长短不一
                    for i in range(s.rng.integers(3, 6)): L = s.rng.uniform(.45, 1.25) * (right or 12); s.line([(hi[0], y + i * 3.6 + s.rng.normal(0, .5)), (hi[0] - L, y + i * 3.6 + s.rng.uniform(1, 3))], 1.3, INK, m, alpha=.8)
        if w: s.line(pts, w, taper=False, closed=True)

    def blob(s, pts, color, alpha=1.):
        if not s.bp: s.paint(s.mask(pts), color, alpha)

    def soft(s, pts, color, blur, alpha=1.):
        s.paint(s.mask(pts).filter(ImageFilter.GaussianBlur(blur * K)), color, alpha)

    def done(s, scale=1.):
        """缩到成品大小并裁掉空白，返回 (图, 中心x, 中心y, 宽, 高)，单位是 kanim 单位。"""
        w, h = round(s.size[0] / K * scale), round(s.size[1] / K * scale); im = s.im.convert('RGBa').resize((w, h), Image.LANCZOS).convert('RGBA'); b = im.getchannel('A').point(lambda v: 255 if v > 3 else 0).getbbox()
        b = (max(0, b[0] - 1), max(0, b[1] - 1), min(w, b[2] + 1), min(h, b[3] + 1)); im = im.crop(b)
        return im, s.o[0] + (b[0] + b[2]) / 2 / scale, s.o[1] + (b[1] + b[3]) / 2 / scale, im.width / scale, im.height / scale
