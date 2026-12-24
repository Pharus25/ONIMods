"""手绘风画笔：粗细不匀的黑描边 + 平涂 + 一层阴影。单位与 kanim 相同，y 向下。"""
import numpy as np
from PIL import Image, ImageDraw

K = 4            # 绘制倍率
OUT = 2          # 输出倍率（每单位像素）
INK = (40, 30, 58)
THIN = .84       # 描边整体粗细


def curve(pts, closed=False, step=.6):
    """平滑曲线穿过各点；三元组 (x, y, 'c') 表示尖角。"""
    P = np.array([p[:2] for p in pts], float); C = [len(p) > 2 for p in pts]; n = len(P); out = []
    for i in range(n if closed else n - 1):
        j = (i + 1) % n; a, b = P[i], P[j]
        d = np.linalg.norm(b - a) or 1
        def tan(k, prev, nxt):
            if C[k] or (not closed and k in (0, n - 1)): return (b - a) * .9
            u, v = P[k] - P[prev], P[nxt] - P[k]; lu, lv = np.linalg.norm(u) or 1, np.linalg.norm(v) or 1
            t = u / lu * lv + v / lv * lu; return t / (np.linalg.norm(t) or 1) * d
        t0, t1 = tan(i, i - 1, j), tan(j, i, (j + 1) % n)
        s = np.linspace(0, 1, max(3, int(d / step)), endpoint=False)[:, None]
        out.append((2 * s**3 - 3 * s**2 + 1) * a + (s**3 - 2 * s**2 + s) * t0 + (3 * s**2 - 2 * s**3) * b + (s**3 - s**2) * t1)
    if not closed: out.append(P[-1:])
    return np.vstack(out)


def tube(center, widths):
    """沿中线画一根粗细可变的管子，返回闭合轮廓点。"""
    c = curve(center); n = len(c); w = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(widths)), widths) / 2
    t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; nrm = np.c_[-t[:, 1], t[:, 0]]
    L, R = c + nrm * w[:, None], c - nrm * w[:, None]; k = max(2, n // 9)
    return [tuple(p) for p in L[::k]] + [tuple(L[-1])] + [tuple(c[-1] + t[-1] * w[-1] * .7)] + [tuple(R[-1])] + [tuple(p) for p in R[::-1][k // 2::k]] + [tuple(c[0] - t[0] * w[0] * .7)]


class Part:
    def __init__(self, x0, y0, x1, y1, seed=1):
        self.o = np.array([x0, y0], float); self.size = (int((x1 - x0) * K), int((y1 - y0) * K))
        self.im = Image.new('RGBA', self.size); self.rng = np.random.default_rng(seed)

    def px(self, p): return [tuple(q) for q in ((np.asarray(p) - self.o) * K)]

    def mask(self, pts, closed_curve=True):
        m = Image.new('L', self.size); ImageDraw.Draw(m).polygon(self.px(curve(pts, True) if closed_curve else pts), fill=255); return m

    def paint(self, m, color): self.im.paste(Image.new('RGBA', self.size, (*color, 255)), (0, 0), m)

    def stroke_mask(self, c, w, taper=False):
        n = len(c); m = Image.new('L', self.size); d = ImageDraw.Draw(m)
        k = max(4, n // 45); nz = np.interp(np.linspace(0, k - 1, n), np.arange(k), self.rng.normal(0, 1, k))
        r = w * THIN / 2 * (1 + .13 * nz.clip(-1.6, 1.6))
        if taper: r *= np.clip(np.sin(np.linspace(.12, np.pi - .12, n)) * 1.7, .25, 1)
        for (x, y), q in zip(self.px(c), r * K): d.ellipse((x - q, y - q, x + q, y + q), fill=255)
        return m

    def line(self, pts, w=2.6, color=INK, clip=None, taper=True):
        m = self.stroke_mask(curve(pts), w, taper)
        if clip is not None: m = Image.composite(m, Image.new('L', self.size), clip)
        self.paint(m, color)

    def shape(self, pts, fill, w=5, zones=(), lines=(), color=INK):
        """zones: [(点, 颜色)] 裁在形状内的色块；lines: [(点, 粗细)] 裁在形状内的线。"""
        m = self.mask(pts); self.paint(m, fill); no = Image.new('L', self.size)
        for z, c in zones: self.paint(Image.composite(self.mask(z), no, m), c)
        for l in lines: self.line(l[0], l[1] if len(l) > 1 else 2.6, l[2] if len(l) > 2 else INK, clip=m)
        if w: c = curve(pts, True); self.paint(self.stroke_mask(np.vstack([c, c[:1]]), w), color)
        return m

    def dot(self, x, y, rx, ry, color): 
        m = Image.new('L', self.size); (a, b), (c, d) = self.px([(x - rx, y - ry), (x + rx, y + ry)]); ImageDraw.Draw(m).ellipse((a, b, c, d), fill=255); self.paint(m, color); return m

    def ruffle(self, base, depth, n, w=4, fill=(242, 240, 246), shade=(196, 194, 216)):
        """沿 base 曲线向左侧（行进方向的左手边）翻出一圈荷叶边。"""
        c = curve(base); q = np.linspace(0, len(c) - 1, 2 * n + 1).astype(int); t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        nr = np.c_[t[:, 1], -t[:, 0]]; outer = []
        for i, k in enumerate(q[:-1:2]):
            e = q[2 * i + 2]; outer.append((*(c[k] + nr[k] * depth * .55), 'c'))
            for u, h in ((.14, .98), (.5, 1.16), (.86, .98)): v = int(k + (e - k) * u); outer.append(tuple(c[v] + nr[v] * depth * h))
        outer.append((*(c[q[-1]] + nr[q[-1]] * depth * .55), 'c'))
        m = c[::max(1, len(c) // 14)]; inner = [(*c[-1], 'c')] + [tuple(p) for p in m[::-1][1:-1]] + [(*c[0], 'c')]
        band = [(*(c[k] + nr[k] * depth * .32),) for k in q]
        self.shape(outer + inner, fill, w, zones=[(band + inner, shade)], lines=[([tuple(c[k] + nr[k] * depth * .1), tuple(c[k] + nr[k] * depth * .62)], 2.2) for k in q[2:-1:2]])

    def done(self):
        """返回 (图, 中心x, 中心y, 宽, 高)。"""
        im = self.im.convert('RGBa').resize((self.size[0] * OUT // K, self.size[1] * OUT // K), Image.BOX).convert('RGBA')
        b = im.getchannel('A').getbbox(); im = im.crop(b); w, h = im.width / OUT, im.height / OUT
        return im, self.o[0] + b[0] / OUT + w / 2, self.o[1] + b[1] / OUT + h / 2, w, h
