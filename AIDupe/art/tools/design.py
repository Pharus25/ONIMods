"""以设定图原画为素材的部件：取出干净的部件，压平颜色、加粗线条，再统一描粗黑边。朝右，单位与 kanim 相同。"""
import functools, os
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from skimage import measure
from skimage.restoration import denoise_tv_chambolle
import parts as drawn
from ink import Part, tube, curve

ART = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIEWS = dict(front=(0, 0, 548, 626), side=(548, 0, 962, 626), back=(962, 0, 1448, 626))
HOLES = dict(front=[(220, 40), (80, 330), (33, 403), (435, 320), (480, 395), (435, 490), (250, 575), (133, 537), (95, 523), (28, 420), (478, 400)],
             side=[(13, 225), (320, 285), (328, 330), (365, 360), (310, 480), (355, 415), (62, 60)],
             back=[(260, 45), (65, 325), (388, 330), (18, 400), (420, 395), (225, 570), (20, 455), (350, 485)])
HEAD, BODY, ARM = .62, .53, .66
INK = np.array([22, 18, 30.])
UP = 2  # 部件放大倍数


# ---------- 取图 ----------
@functools.lru_cache(None)
def view(name):
    im = np.asarray(Image.open(os.path.join(ART, 'design.png')).convert('RGB')).astype(float); x0, y0, x1, y1 = VIEWS[name]; a = im[y0:y1, x0:x1]
    mx, mn = a.max(2), a.min(2); lab = measure.label(mn > 243, connectivity=1); edge = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
    bg = np.isin(lab, list(edge)) | ((np.arange(a.shape[0])[:, None] > 590) & (mn > 190) & (mx - mn < 32))
    lab = measure.label(mn > 247, connectivity=1)
    for x, y in HOLES[name]:
        w = lab[max(0, y - 3):y + 4, max(0, x - 3):x + 4]; w = w[w > 0]
        if len(w):
            m = lab == np.bincount(w).argmax()
            if m.sum() < 9000: bg |= ndi.binary_dilation(m)
    return np.dstack([a, np.clip(ndi.gaussian_filter((~bg).astype(float), .7) * 1.6 - .5, 0, 1) * 255])


def poly(shape, pts, soft=.5):
    im = Image.new('L', (shape[1] * 4, shape[0] * 4)); ImageDraw.Draw(im).polygon([(x * 4, y * 4) for x, y in pts], fill=255)
    m = np.asarray(im.resize((shape[1], shape[0]), Image.BOX)) / 255.; return ndi.gaussian_filter(m, soft) if soft else m


def cut(a, pts):
    o = a.copy(); o[..., 3] = o[..., 3] * poly(a.shape[:2], pts); return o


def fill(rgb, known, region):
    out = rgb.copy(); todo = region & ~known; done = known.copy()
    for s in (2, 4, 8, 16, 32, 64, 128):
        w = ndi.gaussian_filter(known.astype(float), s); ok = todo & ~done & (w > .02)
        if ok.any():
            for c in range(3): out[..., c][ok] = ndi.gaussian_filter(rgb[..., c] * known, s)[ok] / w[ok]
            done |= ok
    sm = np.dstack([ndi.gaussian_filter(out[..., c], 3) for c in range(3)]); out[todo] = sm[todo]; return out


def biggest(m):
    lab = measure.label(m); return lab == np.bincount(lab[lab > 0]).argmax()


def drop(a, pts, foreign, root=None):
    """在宽松的多边形里，去掉从边界连进来的邻近颜色，只留到描边为止。"""
    m = poly(a.shape[:2], pts, 0) > .5; edge = m & ~ndi.binary_erosion(m, iterations=2)
    if root is not None: edge &= ~root
    lab = measure.label(m & foreign, connectivity=1); ids = np.unique(lab[edge & (lab > 0)])
    ok = biggest(ndi.binary_opening(m & ~ndi.binary_dilation(np.isin(lab, ids) & (lab > 0)) & (a[..., 3] > 100)))
    o = a.copy(); o[..., 3] = ndi.binary_fill_holes(ok) * 255.; return o


# ---------- 缺氧化 ----------
def toon(a, flat=.085, bold=.8, smooth=1.1):
    """压平渐变、加粗内部线条、磨平边缘；返回放大后的 RGBA 浮点图。"""
    vis = a[..., 3] > 128; ys, xs = np.where(vis); x0, x1, y0, y1 = max(0, xs.min() - 8), xs.max() + 9, max(0, ys.min() - 8), ys.max() + 9; a = a[y0:y1, x0:x1]; vis = vis[y0:y1, x0:x1]
    rgb = fill(a[..., :3], ndi.binary_erosion(vis) if vis.sum() > 400 else vis, ndi.binary_dilation(vis, iterations=6)) / 255
    rgb = denoise_tv_chambolle(rgb, weight=flat, channel_axis=2) * .8 + rgb * .2
    h, w = vis.shape; big = lambda c, m: np.asarray(Image.fromarray(c.astype(np.float32)).resize((w * UP, h * UP), m))
    rgb = np.dstack([big(rgb[..., c], Image.BICUBIC) for c in range(3)]).clip(0, 1); al = big(vis.astype(float), Image.BICUBIC)
    low = np.dstack([ndi.minimum_filter(rgb[..., c], 3) for c in range(3)]); rgb = rgb * (1 - bold) + low * bold
    lum = rgb @ [.3, .59, .11]; q = np.round(lum * 9) / 9; rgb = rgb * (1 + (.12 * (q - lum) / np.maximum(lum, .08)))[..., None]   # 极轻的色阶，接近平涂
    lum = rgb @ [.3, .59, .11]; nv = np.clip((.36 - lum) / .08, 0, 1) * np.clip((lum - .12) / .05, 0, 1) * np.clip((rgb[..., 2] - rgb[..., 0] - .05) / .05, 0, 1) * np.clip((.25 - rgb[..., 2] + rgb[..., 0]) / .05, 0, 1)
    rgb = rgb * (1 + .42 * nv[..., None])                                                                                                  # 深蓝衣料提亮，和黑边分开
    lum = rgb @ [.3, .59, .11]; k = np.clip((.15 - lum) / .05, 0, 1)[..., None]; rgb = rgb * (1 - k) + INK / 255 * k                      # 暗线压成黑色
    g = rgb @ [.3, .59, .11]; rgb = (g[..., None] + (rgb - g[..., None]) * 1.08).clip(0, 1)
    al = (ndi.gaussian_filter(al, smooth * UP) > .5).astype(float); return np.dstack([rgb * 255, al * 255]), (x0, y0)


def sprite(a, pivot, scale, dx=0, dy=0, sx=1, sy=1, mirror=True, **kw):
    """部件 -> (图, 中心x, 中心y, 宽, 高)"""
    t, (x0, y0) = toon(a, **kw); im = Image.fromarray(t.clip(0, 255).astype(np.uint8)); w, h = im.width / UP, im.height / UP; cx = x0 + w / 2 - pivot[0]
    if mirror: im = im.transpose(Image.FLIP_LEFT_RIGHT); cx = -cx
    return im, cx * scale * sx + dx, (y0 + h / 2 - pivot[1]) * scale * sy + dy, w * scale * sx, h * scale * sy


def plain(a, pivot, scale, dx=0, dy=0):
    """眼睛和嘴：保留原画细节和柔边，只放大。"""
    ys, xs = np.where(a[..., 3] > 2); x0, x1, y0, y1 = xs.min() - 2, xs.max() + 3, ys.min() - 2, ys.max() + 3
    im = Image.fromarray(a[y0:y1, x0:x1].clip(0, 255).astype(np.uint8)).convert('RGBa').resize(((x1 - x0) * 3, (y1 - y0) * 3), Image.BICUBIC).convert('RGBA').transpose(Image.FLIP_LEFT_RIGHT)
    return im, -((x0 + x1) / 2 - pivot[0]) * scale + dx, ((y0 + y1) / 2 - pivot[1]) * scale + dy, (x1 - x0) * scale, (y1 - y0) * scale


def compose(items, R=3):
    """把几张图按 (图, cx, cy, w, h, 角度, 锚点x, 锚点y) 合成一张，每单位 R 像素。"""
    e = []
    for (im, cx, cy, w, h), deg, ax, ay in items:
        t = np.deg2rad(deg); q = np.array([(cx + a * w / 2, cy + b * h / 2) for a in (-1, 1) for b in (-1, 1)]); e.append(np.c_[q[:, 0] * np.cos(t) - q[:, 1] * np.sin(t) + ax, q[:, 0] * np.sin(t) + q[:, 1] * np.cos(t) + ay])
    e = np.vstack(e); box = (*np.floor(e.min(0) - 9), *np.ceil(e.max(0) + 9))
    out = Image.new('RGBA', (int((box[2] - box[0]) * R), int((box[3] - box[1]) * R)))
    for (im, cx, cy, w, h), deg, ax, ay in items:
        t = np.deg2rad(deg); A = np.array([[np.cos(t), -np.sin(t), ax], [np.sin(t), np.cos(t), ay], [0, 0, 1]]) @ np.array([[w / im.width, 0, cx - w / 2], [0, h / im.height, cy - h / 2], [0, 0, 1]])
        A = np.array([[R, 0, -box[0] * R], [0, R, -box[1] * R], [0, 0, 1]]) @ A; I = np.linalg.inv(A)
        out.alpha_composite(im.convert('RGBa').transform(out.size, Image.AFFINE, tuple(I[:2].ravel()), Image.BICUBIC).convert('RGBA'))
    return out, R, box


def outline(c, w=3.3, inner=1.15):
    """统一的粗黑边：主要往外描，粗细略有起伏。"""
    im, R, box = c; a = np.asarray(im).astype(float); m = ndi.gaussian_filter(a[..., 3] / 255, 1.8) > .5
    h, wd = m.shape; rng = np.random.default_rng(int(m.sum())); n = ndi.zoom(rng.normal(0, 1, (h // 60 + 2, wd // 60 + 2)), 60, order=3)[:h, :wd]
    ww = w * R * (1 + .16 * n.clip(-1.5, 1.5)); do = ndi.distance_transform_edt(~m); di = ndi.distance_transform_edt(m)
    rgb = a[..., :3]; k = np.clip(np.where(m, inner * R - di + .5, 1), 0, 1)[..., None]; rgb = rgb * (1 - k) + INK * k
    al = ndi.gaussian_filter(np.where(m, 1, np.clip(ww - do + .5, 0, 1)), .8); rgb = np.where(al[..., None] > 0, rgb, INK); o = Image.fromarray(np.dstack([rgb, al * 255]).clip(0, 255).astype(np.uint8)); b = o.getchannel('A').getbbox(); o = o.crop(b)
    return o, box[0] + (b[0] + o.width / 2) / R, box[1] + (b[1] + o.height / 2) / R, o.width / R, o.height / R


def one(sp, **kw): return outline(compose([(sp, 0, 0, 0)]), **kw)


# ---------- 头 ----------
LOCK_R = [(376, 263), (370, 281), (363, 289), (358, 300), (350, 314), (337, 325), (331, 333), (334, 345), (343, 352), (345, 362), (339, 372), (328, 377), (316, 376), (312, 371), (324, 372), (327, 366), (324, 360), (314, 352),
          (308, 346), (306, 335), (310, 320), (318, 308), (321, 297)]
LOCK_L = [(182, 302), (181, 306), (185, 316), (191, 330), (190, 342), (183, 350), (174, 354), (172, 362), (176, 369), (184, 371), (175, 375), (163, 374), (157, 371), (153, 362), (160, 351), (168, 344), (169, 332), (163, 322), (152, 312), (147, 298), (139, 288)]
CHIN = [(306, 304), (285, 313), (252, 317), (210, 315), (190, 309)]
TOP = [(165, 0), (278, 0), (300, 40), (420, 90), (480, 235), (474, 250), (455, 257), (440, 263), (425, 268), (410, 267), (395, 264), (384, 257), (375, 251)]
EYES = [[(163, 261), (170, 256), (175, 247), (181, 238), (184, 232), (196, 233), (208, 236), (218, 246), (221, 258), (220, 272), (213, 278), (203, 281), (196, 278), (187, 273), (178, 271), (172, 265)],
        [(267, 244), (272, 235), (280, 228), (292, 223), (304, 222), (307, 225), (314, 230), (324, 240), (333, 245), (325, 249), (323, 259), (319, 267), (308, 270), (296, 272), (286, 271), (278, 265), (274, 254), (273, 245)]]
WIDE = [[(159, 262), (168, 253), (172, 243), (179, 235), (182, 229), (198, 231), (213, 235), (222, 246), (223, 272), (214, 280), (203, 284), (190, 277), (176, 273), (168, 266)],
        [(265, 244), (270, 234), (280, 226), (292, 221), (305, 219), (309, 224), (317, 229), (326, 239), (336, 245), (327, 251), (325, 261), (320, 270), (296, 275), (283, 273), (272, 258)]]
MOUTH = [(233, 286), (238, 281), (258, 279), (266, 283), (269, 292), (262, 302), (250, 305), (240, 302), (234, 294)]


@functools.lru_cache(None)
def face_base():
    """去掉眼睛和嘴的头部底图。"""
    F = view('front'); sh = F.shape[:2]; rgb = F[..., :3]; r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]; yy, xx = np.mgrid[:sh[0], :sh[1]]
    eL, eR = (poly(sh, p, .8) for p in WIDE); mo = poly(sh, [(230, 277), (268, 275), (272, 292), (263, 307), (243, 307), (231, 296)], .8)
    face = poly(sh, [(176, 285), (184, 302), (215, 313), (252, 314), (285, 311), (308, 298), (322, 282), (322, 190), (170, 190)], 0) > .5
    known = (r > 225) & (r - b > 8) & (g > 175) & face & (eL < .02) & (eR < .02) & (mo < .02); clean = fill(rgb, ndi.binary_erosion(known), face)
    hair = fill(rgb, (b > r + 25) & (b > 100) & (eL < .02) & (eR < .02) & (yy < 300), (eL > .01) | (eR > .01))
    out = (np.clip((170 + (yy - 232) * .22 - xx) / 4 + .5, 0, 1) + np.clip((xx - (323 - (yy - 222) * .16)) / 4 + .5, 0, 1)).clip(0, 1)[..., None]
    base = clean * (1 - out) + hair * out
    m = np.maximum(ndi.gaussian_filter(ndi.binary_dilation(np.maximum(*(poly(sh, p, 0) for p in EYES)) > .3, iterations=2).astype(float), .6), mo)
    m = np.maximum(m, np.maximum(eL, eR) * np.clip((xx - 184) / 4, 0, 1) * np.clip((316 - xx) / 4, 0, 1))[..., None]
    o = F.copy(); o[..., :3] = rgb * (1 - m) + base * m; return o


# 头拆成四块，呆毛和鳍耳可以单独摆动。根部位置是设定图坐标。
AHOGE, EAR_R, EAR_L = (258, 70), (384, 214), (110, 216)
CORE = [(103, 178), (110, 178), (112, 158), (115, 134), (127, 132), (124, 112), (142, 97), (148, 96), (156, 76), (176, 70), (179, 61), (198, 58), (204, 50), (218, 46), (241, 46), (244, 49), (262, 48), (278, 50), (280, 46), (300, 46), (321, 57), (322, 66),
        (340, 67), (362, 88), (385, 110), (400, 135), (411, 164), (419, 172), (419, 205), (400, 205), (388, 204), (380, 220), (372, 214), (372, 240), (374, 262)]


def local(p):
    """设定图坐标 -> 头部坐标（朝右）。"""
    return -(p[0] - 252) * HEAD, (p[1] - 312) * HEAD + 8


def ahoge():
    F = view('front'); m = (poly(F.shape[:2], [(172, 6), (274, 6), (274, 50), (264, 72), (252, 72), (254, 50), (250, 50), (236, 34), (200, 38), (190, 66), (174, 66)], 0) > .5) & (F[..., 2] - F[..., 0] > 22) & (F[..., 0] < 150)
    m = biggest(ndi.binary_dilation(ndi.binary_closing(m, iterations=2)) & (F[..., 3] > 60)); a = F.copy(); a[..., 3] = m * 255.; return one(sprite(a, AHOGE, HEAD, flat=.05))


def ear(left):
    p = [(108, 198), (40, 230), (40, 252), (60, 262), (92, 267), (113, 264), (106, 250), (104, 235), (108, 214)] if left else [(384, 204), (400, 203), (414, 205), (474, 235), (474, 248), (455, 257), (425, 268), (400, 266), (378, 258), (372, 240), (372, 214)]
    return one(sprite(cut(view('front'), p), EAR_L if left else EAR_R, HEAD, flat=.06))


def core(right=LOCK_R, left=LOCK_L):
    """不带呆毛和鳍耳的头：呆毛盖住的那块花边补成白色。"""
    F = face_base().copy(); sh = F.shape[:2]; r, b = F[..., 0], F[..., 2]
    band = poly(sh, [(170, 40), (290, 40), (290, 58), (274, 73), (240, 73), (196, 78), (170, 78)], 0) > .5; hid = band & ndi.binary_dilation((b - r > 22) & (r < 150) & band, iterations=2)
    F[..., :3] = np.where(hid[..., None], fill(F[..., :3], band & ~hid & (F[..., :3].min(2) > 200), hid), F[..., :3]); F[..., 3] = np.maximum(F[..., 3], hid * 255.)
    return one(sprite(cut(F, CORE + right + CHIN + left + [(118, 282), (92, 277), (92, 266), (108, 263), (105, 250), (102, 235), (105, 215), (109, 205), (104, 196)]), (252, 312), HEAD, 0, 8, flat=.06))


def head(kind):
    if kind == 'front': return core()
    if kind == 'lie':  # 躺着用：两边的长发不垂在脸旁，呆毛和鳍耳另外画
        return core([(376, 263), (370, 281), (355, 290), (330, 297), (318, 296)], [(182, 300), (160, 296), (140, 286), (122, 268)])
    if kind in ('front', 'sleep'):
        left = [(118, 282), (92, 277), (92, 266), (108, 266), (40, 252), (40, 230), (108, 170), (120, 120), (170, 60)]
        if kind == 'front': p = TOP + LOCK_R + CHIN + LOCK_L + left
        else: p = TOP + [(376, 263), (370, 281), (355, 290), (330, 297), (318, 296)] + CHIN + [(182, 300), (160, 296), (140, 286), (122, 268), (113, 240), (112, 200), (112, 170), (120, 120), (170, 60)]
        return one(sprite(cut(face_base(), p), (252, 312), HEAD, 0, 8, flat=.06))
    if kind == 'side':
        p = [(40, 8), (152, 8), (152, 46), (178, 56), (225, 63), (265, 88), (296, 133), (312, 185), (312, 240), (302, 268), (270, 276), (225, 272), (180, 262), (176, 292), (160, 306), (134, 326), (122, 350), (120, 364), (100, 371), (92, 366), (103, 345), (103, 324),
             (112, 311), (98, 313), (70, 306), (50, 292), (41, 272), (46, 254), (26, 250), (3, 236), (3, 195), (18, 140), (50, 102), (42, 80)]
        return one(sprite(cut(view('side'), p), (150, 312), HEAD, 0, 8, flat=.06))
    p = [(210, 8), (318, 8), (318, 60), (360, 110), (385, 180), (440, 235), (438, 250), (400, 270), (352, 262), (330, 275), (222, 290), (115, 275), (100, 262), (50, 270), (10, 252), (10, 236), (60, 195), (75, 140), (110, 90), (165, 55), (210, 45)]
    return one(sprite(cut(view('back'), p), (222, 306), HEAD, 0, 8, flat=.06))


def eyes(kind, side=False):
    if side: return None   # 侧脸自带眼睛
    if kind in ('open', 'sad', 'angry', 'shock', 'half'):
        F = view('front'); a = F.copy(); a[..., 3] *= np.maximum(*(poly(F.shape[:2], p, .6) for p in EYES))
        return plain(a, (252, 312), HEAD, 0, 8)
    if kind == 'drowsy':  # 眼皮耷拉下来，只露出下半边眼睛
        im, cx, cy, w, h = eyes('open'); a = np.asarray(im).copy(); H, W = a.shape[:2]; q = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(q); half = np.arange(W) < W / 2
        for side in (half, ~half):
            ys, xs = np.where((a[..., 3] > 40) & side); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max(); y = y0 + (y1 - y0) * .5; a[:int(y), side, 3] = 0; t = np.linspace(0, 1, 40)
            for u in t: X = x0 + 3 + (x1 - x0 - 6) * u; Y = y - 9 * np.sin(np.pi * u) + 9 * ((1 - u if side is half else u) - .4); R = 4.6 + 1.6 * np.sin(np.pi * u); d.ellipse((X - R, Y - R, X + R, Y + R), fill=(52, 28, 38, 255))
        o = Image.fromarray(a); o.alpha_composite(q); return o, cx, cy, w, h
    if kind in ('fierce', 'teary', 'star'):  # 在睁开的眼睛上改：皱眉压低上眼皮；八字眉、眼角含泪；眼睛里亮晶晶
        im, cx, cy, w, h = eyes('open'); W, H = im.size; P = 24; o = Image.new('RGBA', (W + 2 * P, H + 2 * P)); o.paste(im, (P, P)); d = ImageDraw.Draw(o); half = np.arange(o.width) < o.width / 2; ink = (52, 28, 38, 255); A = np.asarray(o)[..., 3] > 40
        def stroke(pts, r):
            c = curve(pts, step=.8); n = len(c)
            for i, (X, Y) in enumerate(c): R = r * (.55 + .45 * np.sin(np.pi * min(1, i / n + .12))); d.ellipse((X - R, Y - R, X + R, Y + R), fill=ink)
        for near in (True, False):
            ys, xs = np.where(A & (half if near else ~half)); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max(); X = lambda u: (x0 + (x1 - x0) * u) if near else (x1 - (x1 - x0) * u); Y = lambda v: y0 + (y1 - y0) * v  # u 从外眼角 0 到内眼角 1
            if kind == 'fierce':
                cutoff = [(X(-.3), Y(-.4)), (X(1.3), Y(-.4)), (X(1.3), Y(.42)), (X(-.3), Y(.04))]; m = Image.new('L', o.size); ImageDraw.Draw(m).polygon(cutoff, fill=255); b = np.asarray(o).copy(); b[np.asarray(m) > 0, 3] = 0; o = Image.fromarray(b); d = ImageDraw.Draw(o)
                stroke([(X(-.1), Y(.04)), (X(.5), Y(.14)), (X(1.12), Y(.42))], 6.5); stroke([(X(.12), Y(-.26)), (X(1.14), Y(.1))], 5.6)
            elif kind == 'teary':
                stroke([(X(.1), Y(-.12)), (X(.55), Y(-.26)), (X(1.), Y(-.36))], 5.4)
                q = [(X(u), Y(v)) for u, v in ((.02, .74), (.25, .72), (.5, .82), (.75, .72), (.98, .74), (.88, .98), (.5, 1.06), (.12, .98))]; e = Image.new('RGBA', o.size); ImageDraw.Draw(e).polygon([tuple(z) for z in curve(q, True)], fill=(186, 226, 252, 235), outline=(86, 140, 200, 255)); o.alpha_composite(e); d = ImageDraw.Draw(o); d.ellipse((X(.3) - 4, Y(.88) - 4, X(.3) + 4, Y(.88) + 4), fill=(255, 255, 255, 255))
            else:
                for u, v, r in ((.44, .42, 25), (.76, .82, 12)):
                    d.polygon([(X(u) + np.cos(k * np.pi / 4) * r * (1 if k % 2 == 0 else .36), Y(v) + np.sin(k * np.pi / 4) * r * 1.2 * (1 if k % 2 == 0 else .36)) for k in range(8)], fill=(255, 255, 255, 255))
        return o, cx, cy, w * o.width / W, h * o.height / H
    p = Part(-90, -110, 110, 20, 8)
    for x, y, s in ((-28, -29, -1), (35, -24, 1)):
        L = lambda pts, w=5: p.line([(x + a * s, y + b) for a, b in pts], w, (52, 28, 38))
        if kind == 'dizzy':  # 转圈眼
            t = np.linspace(0, 1, 26); p.dot(x, y - 2, 16, 18, (255, 255, 255)); L([(1.5 + 13 * q * np.cos(q * 4.4 * np.pi), -2 + 14 * q * np.sin(q * 4.4 * np.pi)) for q in t], 3.6); L([(15.5 * np.cos(q * 2 * np.pi), -2 + 17.5 * np.sin(q * 2 * np.pi)) for q in t], 3.6); continue
        if kind == 'x': L([(-10, -9), (10, 9)]); L([(10, -9), (-10, 9)]); continue
        if kind == 'squeeze': L([(12, -9), (-8, 0)]); L([(-8, 0), (12, 8)]); continue
        if kind == 'glad': L([(-15, 6), (-8, -5), (0, -8), (9, -4), (16, 6)], 5.6); continue
        L([(-14, -1), (-6, 6), (6, 6), (17, -4)], 5.4); L([(12, 1), (21, 3)], 3.4); L([(7, 6), (13, 10)], 3)
    return p.done()


def mouth(kind, side=False):
    if side: return None
    if kind in ('happy', 'smile', 'grin', 'open'): return plain(cut(view('front'), MOUTH), (252, 312), HEAD, 0, 8)
    p = Part(-60, -50, 100, 40, 9); L = lambda pts, w=3.6: p.line([(1 + a, -5 + b) for a, b in pts], w, (96, 34, 44))
    if kind == 'chew': L([(-6, 1), (-2, -2), (2, 2), (6, -1)]); L([(12, -4), (14, 0), (12, 4)], 2.6)
    elif kind == 'sleep': p.shape([(-3, -8), (4, -8), (6, -3), (1, 0), (-4, -3)], (178, 70, 82), 2.8, color=(96, 34, 44))
    elif kind == 'ah': p.shape([(-7, -9), (0, -12), (9, -10), (13, -2), (9, 8), (1, 11), (-7, 7), (-10, -1)], (150, 52, 66), 3, zones=[([(-8, 5), (0, 1), (9, 4), (12, 14, 'c'), (-10, 14, 'c')], (246, 132, 140))], color=(96, 34, 44))
    elif kind == 'full':  # 腮帮子塞得鼓鼓的
        L([(-5, 1), (0, -2), (4, 1), (9, -2)]); L([(-19, -6), (-23, 1), (-19, 7)], 2.6); L([(24, -9), (28, -2), (24, 5)], 2.6)
    elif kind == 'scream':  # 放声大喊
        p.shape([(-12, -13), (0, -17), (14, -14), (18, -3), (13, 8), (1, 12), (-11, 8), (-16, -3)], (150, 52, 66), 3.2, zones=[([(-16, 6), (0, -1), (16, 5), (20, 20, 'c'), (-20, 20, 'c')], (246, 132, 140)), ([(-14, -20, 'c'), (16, -20, 'c'), (13, -11, 'c'), (-11, -10, 'c')], (255, 255, 255))], color=(96, 34, 44))
    elif kind == 'teeth':  # 咬紧牙
        p.shape([(-13, -7), (0, -9), (14, -8), (16, 0), (13, 7), (0, 8), (-12, 7), (-15, 0)], (255, 255, 255), 3, lines=[([(-14, 0), (15, -1)], 2, (96, 34, 44))] + [([(q, -9), (q, 8)], 1.9, (96, 34, 44)) for q in (-7, 0, 7)], color=(96, 34, 44))
    elif kind == 'wavy': L([(-14, 1), (-9, -4), (-4, 2), (1, -4), (6, 2), (11, -4), (15, 1)])
    elif kind == 'yum':  # 舔嘴唇
        L([(-9, -4), (-3, 1), (4, 1), (11, -6)]); p.shape([(1, 1, 'c'), (4, 1), (9, -3, 'c'), (11, 4), (7, 8), (2, 6)], (246, 132, 140), 2.6, color=(96, 34, 44))
    elif kind == 'whistle': p.shape([(-4, -3), (0, -5), (4, -3), (4, 2), (0, 4), (-4, 2)], (150, 52, 66), 3, color=(96, 34, 44)); L([(10, -6), (13, -1), (10, 4)], 2.4)
    elif kind == 'content': L([(-7, -2), (-2, 3), (4, 3), (9, -3)])
    elif kind == 'frown': L([(-8, 4), (0, -2), (8, 4)])
    else: L([(-8, 0), (0, 1), (8, 0)])
    return p.done()


def bubble():
    """睡着时的鼻涕泡，左下角连着鼻子。"""
    p = Part(-20, -60, 60, 20, 5); t = np.linspace(0, 2 * np.pi, 14, endpoint=False); p.shape([(16 + 16 * np.cos(q), -17 + 16 * np.sin(q)) for q in t], (176, 216, 250), 2.8)
    p.line([(7, -20), (10, -27), (17, -29)], 3.6, (255, 255, 255)); im, cx, cy, w, h = p.done(); a = np.asarray(im).copy(); inside = a[..., :3].astype(int).sum(2) > 330
    a[..., 3] = np.where(inside & (a[..., :3].min(2) < 240), a[..., 3] * .72, a[..., 3]).astype(np.uint8); return Image.fromarray(a), cx, cy, w, h


def effect(kind):
    """小特效：汗珠、眼泪、白气、音符、生气的井号、爱心。中心在 (0, 0)。"""
    p = Part(-40, -40, 40, 40, 6); W = (255, 255, 255)
    if kind == 'sweat': p.shape([(0, -13, 'c'), (5, -4), (8, 4), (5, 10), (0, 12), (-5, 10), (-8, 4), (-5, -4)], (150, 208, 250), 3, lines=[([(-3, 2), (-2, 7)], 2.6, W)])
    elif kind == 'tear': p.shape([(0, -9, 'c'), (4, -2), (5, 4), (0, 8), (-5, 4), (-4, -2)], (150, 208, 250), 2.6, lines=[([(-2, 1), (-1, 4)], 2, W)])
    elif kind == 'puff': p.shape([(-15, 5), (-16, -3), (-9, -8), (-3, -13), (6, -11), (13, -7), (17, 1), (12, 8), (3, 9), (-6, 10)], (240, 246, 255), 2.4, lines=[([(-7, 3), (-3, -3), (4, -3)], 2, (190, 204, 226))], color=(120, 134, 168))
    elif kind == 'note': p.line([(4, 9), (5, -13), (13, -7), (13, -1)], 3.8, taper=False); p.dot(-1, 10, 7, 5.4, (22, 18, 30)); p.dot(-1, 10, 4.4, 3, (92, 172, 246))
    elif kind == 'anger':
        for k in range(4): q = lambda x, y: (x * (1, 0, -1, 0)[k] - y * (0, 1, 0, -1)[k], x * (0, 1, 0, -1)[k] + y * (1, 0, -1, 0)[k]); p.line([q(4, 14), q(4.5, 5), q(14, 4)], 5, (226, 66, 76))
    elif kind == 'heart': p.shape([(0, -4, 'c'), (5, -10), (12, -8), (12, 0), (6, 7), (0, 12, 'c'), (-6, 7), (-12, 0), (-12, -8), (-5, -10)], (246, 120, 146), 3, lines=[([(-7, -5), (-8, -1)], 2.8, W)])
    return p.done()


def ice(flash=False):
    """把她冻在里面的冰块：半透明，看得见里面的人。底边在 y=0。flash 是刚冻上时闪的那一下白光。"""
    c = lambda *q: [(*x, 'c') for x in q]; W = (255, 255, 255); edge = c((-96, -262), (-20, -296), (62, -290), (124, -236), (146, -150), (138, -62), (120, 2), (40, 8), (-52, 6), (-116, 2), (-134, -84), (-128, -186)); p = Part(-150, -310, 160, 22, 4)
    if flash: p.shape(edge, (240, 250, 255), 0); im, *r = p.done(); a = np.asarray(im).copy(); return (Image.fromarray(a), *r)
    zones = [(c((-96, -262), (-20, -296), (8, -262), (-74, -226), (-104, -120), (-128, -186)), (206, 238, 255)), (c((62, -290), (124, -236), (146, -150), (118, -150), (96, -222), (44, -258)), (128, 196, 240)), (c((146, -150), (138, -62), (120, 2), (92, -20), (118, -150)), (92, 164, 222)), (c((-116, 2), (-134, -84), (-108, -70), (-84, -22), (92, -20), (120, 2)), (104, 174, 228))]
    p.shape(edge, (164, 218, 250), 5.5, zones=zones, lines=[(c(*q), w, W) for q, w in ((((-92, -196), (-62, -224)), 6.), (((-98, -168), (-90, -180)), 6.), (((98, -58), (112, -96)), 5.), (((-20, -274), (26, -278)), 5.))], color=(26, 62, 122))
    im, *r = p.done(); a = np.asarray(im).astype(float); rgb = a[..., :3]; line = rgb.sum(2) < 330; white = rgb.min(2) > 246; a[..., 3] *= np.where(line, 1., np.where(white, .95, .46)); return (Image.fromarray(a.astype(np.uint8)), *r)


# ---------- 头发和尾巴 ----------
@functools.lru_cache(None)
def hair_src():
    B = view('back'); sh = B.shape[:2]; r, b = B[..., 0], B[..., 2]; xx = np.arange(sh[1])[None, :]
    half = poly(sh, [(223, 84), (150, 96), (106, 150), (104, 262), (98, 272), (84, 280), (60, 306), (20, 332), (-2, 360), (-2, 475), (55, 530), (95, 525), (112, 470), (165, 470), (223, 440)], 0) > .5
    hc = half & (b - r > 45) & (b > 95) & (B[..., 3] > 120)
    keep = biggest(ndi.binary_dilation(ndi.binary_opening(hc), iterations=2) & half & (B[..., 3] > 60))
    pale = ndi.binary_dilation(ndi.binary_opening((B[..., :3].max(2) > 120) & (b - r < 34)), iterations=3) & (xx > 62) | (poly(sh, [(66, 428), (104, 428), (108, 440), (100, 462), (78, 462), (64, 446)], 0) > .5)
    pin = ndi.binary_fill_holes(keep) & ~keep; lab = measure.label(pin); pin &= np.bincount(lab.ravel())[lab] < 90; keep |= pin; pale |= pin
    o = B.copy(); o[..., :3] = np.where((keep & pale)[..., None], fill(B[..., :3], hc & ~pale, keep & pale), B[..., :3]); o[..., 3] = keep * 255.; o[438:, 205:240, 3] = 0
    c = 222; o[:, c:2 * c] = o[:, :c][:, ::-1].copy(); o[:, 2 * c:, 3] = 0; return o


def hair(kind, sy=1.):
    a = hair_src()
    if kind != 'lie': return one(sprite(a, (222, 306), HEAD, 0, 8, sx=.7 if kind == 'back' else .84, sy=sy, flat=.06))
    # 侧躺：长发转过来铺在身后，贴着地面；头顶那段被头挡住，不要
    a = a.copy(); a[:262, :, 3] = 0
    return outline(compose([(sprite(a, (222, 306), HEAD, sx=.42, sy=1.12, flat=.06), 86, 0, -56)]))


@functools.lru_cache(None)
def tail_src():
    B = view('back'); r, g, b = B[..., 0], B[..., 1], B[..., 2]; yy, xx = np.mgrid[:B.shape[0], :B.shape[1]]
    p = [(208, 432), (232, 428), (262, 470), (300, 492), (340, 501), (366, 494), (380, 478), (352, 466), (336, 440), (336, 405), (350, 394), (368, 400), (392, 425), (402, 440), (418, 420), (450, 398), (478, 392), (480, 440), (455, 470), (412, 488), (404, 520), (370, 552), (315, 566), (270, 552), (240, 530), (220, 498)]
    return drop(B, p, (B[..., :3].min(2) > 225) | ((b > 150) & (g > 95) & (yy < 476)), xx < 268)


# ---------- 身体 ----------
def torso(lean, back):
    if back: return drawn.torso(lean, True)
    F = view('front'); sh = F.shape[:2]; r, b = F[..., 0], F[..., 2]; xx = np.arange(sh[1])[None, :]
    t = F.copy(); t[..., 3] *= poly(sh, [(202, 319), (302, 319), (311, 332), (306, 352), (303, 384), (304, 408), (202, 408), (203, 384), (198, 352), (197, 326)])
    lock = (b > r + 45) & (b > 130) & ((xx < 206) | (xx > 300)); t[..., :3] = np.where(ndi.binary_dilation(lock, iterations=2)[..., None], [52, 52, 92.], t[..., :3])
    neck = poly(sh, [(234, 296), (274, 296), (276, 318), (264, 324), (240, 324), (232, 318)]) * (1 - poly(sh, [(200, 314), (238, 314), (252, 320), (268, 314), (304, 314), (304, 408), (200, 408)]))
    t[..., :3] = t[..., :3] * (1 - neck[..., None]) + np.array([240, 176, 166.]) * neck[..., None]; t[..., 3] = np.maximum(t[..., 3], neck * 255)
    im, cx, cy, w, h = one(sprite(t, (252, 480), BODY))
    if lean:  # 跟着骨架前倾
        k = lean / 90 * (h / im.height) / (w / im.width); d = int(abs(lean) * im.width / w * h / 90) + 2; c = Image.new('RGBA', (im.width + 2 * d, im.height)); c.paste(im, (d, 0))
        im2 = c.convert('RGBa').transform(c.size, Image.AFFINE, (1, k, -k * (im.height + (-cy - h / 2) * im.height / h * 1), 0, 1, 0), Image.BICUBIC).convert('RGBA'); return im2, cx, cy, w * c.width / im.width, h
    return im, cx, cy, w, h


@functools.lru_cache(None)
def skirt_src(back):
    if back:
        B = view('back'); sh = B.shape[:2]; b, r = B[..., 2], B[..., 0]; c = 213
        p = [(150, 396), (c, 396), (c, 542), (155, 549), (100, 532), (60, 507), (52, 490), (62, 474), (80, 455), (112, 430)]; o = cut(B, p); m = poly(sh, p, 0) > .5
        blue = (b - r > 42) & (b > 105); o[..., :3] = np.where((blue & m)[..., None], [46, 46, 84.], o[..., :3]); o[..., 3] = np.where(m, 255, 0)
        lo = (np.mgrid[:sh[0], :sh[1]][0] > 470) & (B[..., 3] < 100); o[..., 3][lo | (blue & (np.mgrid[:sh[0], :sh[1]][0] > 500))] = 0
        o[..., 3] = biggest(ndi.binary_opening(o[..., 3] > 0, iterations=2)) * 255.; o[:, c:2 * c] = o[:, :c][:, ::-1].copy(); o[:, 2 * c:, 3] = 0; return o, (c, 480)
    F = view('front'); sh = F.shape[:2]; rgb = F[..., :3]; mx = rgb.max(2); yy, xx = np.mgrid[:sh[0], :sh[1]]
    vis = poly(sh, [(196, 396), (310, 396), (327, 404), (330, 424), (352, 424), (378, 432), (402, 458), (421, 470), (419, 488), (372, 531), (300, 550), (250, 553), (170, 546), (100, 512), (79, 480), (82, 470), (98, 458), (118, 440), (140, 426), (170, 426), (175, 404)])
    whole = poly(sh, [(200, 394), (306, 394), (404, 460), (421, 470), (419, 488), (372, 531), (300, 550), (250, 553), (170, 546), (100, 512), (79, 480), (82, 470), (97, 460)])
    navy = (mx < 105) & (mx > 50) & (vis > .9) & (yy < 470) & ((xx < 158) | (xx > 328)); s = F.copy(); s[..., :3] = fill(rgb, navy, whole > .01) * (1 - vis[..., None]) + rgb * vis[..., None]
    s[..., 3] = np.maximum(F[..., 3] * vis, whole * 255 * (yy < 470)); r, b = s[..., 0], s[..., 2]
    return drop(s, [(197, 393), (309, 393), (410, 455), (424, 470), (421, 492), (374, 535), (300, 556), (250, 557), (170, 550), (100, 516), (76, 482), (78, 468), (94, 458)],
                ((b - r > 42) & (b > 105)) | ((r - b > 12) & (r > 150) & (yy > 520)) | (s[..., 3] < 60)), (252, 480)


def skirt(back, sx=1, sy=1):
    a, pv = skirt_src(back); s = sprite(a, pv, BODY, sx=sx, sy=sy); return one((s[0], s[1], s[2] - (1 - sy) * 24, s[3], s[4]))


# ---------- 四肢 ----------
SLEEVE = [(133, 352), (140, 348), (150, 347), (160, 350), (166, 358), (170, 367), (174, 376), (175, 384), (171, 390), (174, 398), (177, 408), (175, 418), (172, 424), (171, 432), (160, 428), (148, 426), (134, 428), (123, 434), (121, 426), (115, 418), (115, 405), (120, 395), (123, 389), (118, 381), (117, 372), (122, 364), (129, 359)]
CUFF = [(123, 436), (134, 427), (148, 424), (160, 427), (172, 436), (178, 445), (176, 449), (168, 454), (165, 450), (163, 443), (152, 442), (148, 440), (139, 440), (136, 444), (127, 442), (124, 450), (118, 450), (114, 445), (118, 440)]


def sleeve(f):
    a = cut(view('side'), SLEEVE); L = 1 if f < 3 else 1.9; s = sprite(a, (147, 354), ARM, 0, 2, sx=.92, sy=L); return outline(compose([(s, {0: 6, 1: 0, 2: -6}.get(f, 8), 0, 0)]), w=3)


def lower(f): return outline(compose([(sprite(cut(view('side'), CUFF), (147, 428), ARM), 0, 0, 0)]), w=2.8)


SKIN, SKIN_D, SKIN_L = (254, 233, 224), (247, 200, 190), (190, 122, 118)
# 手形：手腕在原点，手指朝下（+y）。每根手指是 (起点, 弯点, 指尖, 粗细)，画在手掌前面还是后面；最后是指缝。
HANDS = dict(
    fist=((0, 8, 11.5, 11), [((-7, 6), (-3, 12), (4, 12), 6.5)], [], [[(-6, 13), (-5, 18)], [(0, 14), (0, 19)], [(5.5, 13), (5, 18)]]),
    relax=((0, 7, 9, 10.5), [((-6, 4), (-10, 10), (-9, 17), 6.5)], [((-4, 10), (-4, 18), (-3, 25), 6.5), ((1, 10), (1.5, 19), (2, 27), 6.5), ((5.5, 9), (6.5, 17), (6, 23), 6)], [[(-1.3, 15), (-.8, 24)], [(4, 15), (4.2, 23)]]),
    open=((0, 8, 10, 10.5), [], [((-6, 5), (-13, 9), (-18, 11), 7), ((-5, 11), (-8, 19), (-10, 26), 7), ((0, 12), (0, 21), (0, 30), 7), ((5, 11), (8, 19), (10, 27), 7), ((7, 8), (13, 14), (17, 20), 6.5)], []),
    flat=((0, 7, 9.5, 10), [], [((-6.5, 9), (-7, 18), (-6, 26), 6.2), ((-2, 10), (-2, 20), (-2, 31), 6.2), ((2.6, 10), (2.8, 20), (2.4, 30), 6.2), ((7, 9), (7.2, 17), (6.4, 25), 5.8)], [[(-4.4, 13), (-4, 25)], [(.3, 13), (.2, 28)], [(4.9, 13), (4.6, 25)]]),
    side=((1, 7, 9.5, 9.5), [], [((0, 9), (0, 16), (2, 22), 6.8), ((5, 10), (11, 16), (14, 23), 6.6), ((7, 8), (15, 12), (22, 17), 6.6), ((7, 4), (16, 5), (24, 8), 6.4)], []),
    point=((0, 8, 10.5, 10), [((-6, 6), (0, 11), (5, 11), 6)], [((-4, 10), (-5, 20), (-5, 32), 7)], [[(1, 14), (1, 18)], [(5.5, 13), (5, 17)]]),
    thumb=((0, 8, 11, 10.5), [((4, 5), (12, 2), (20, 1), 7.5)], [], [[(-6, 13), (-5, 18)], [(-1, 14), (-1, 19)], [(4, 13), (4, 18)]]),
    # 手心朝里、露出手背：拇指在前侧（+x），被手掌挡住一部分
    back=((-.5, 7, 9.2, 10.5), [], [((5, 5), (10.5, 10), (10.5, 17.5), 6.2), ((-5.5, 10), (-6, 17), (-5, 23), 6), ((-2, 10), (-2.2, 19), (-1.2, 26.5), 6.4), ((2.2, 10), (2.4, 19), (2.6, 26), 6.4), ((5, 9), (5.6, 16), (5.6, 22.5), 6)], [[(-3.8, 15), (-3.2, 23)], [(.2, 16), (.7, 25)], [(4, 15.5), (4.3, 23)], [(8, 9.5), (8.4, 14.5)]]),
    fistback=((0, 8, 11.5, 11), [], [((6, 5), (11.5, 9), (11, 14.5), 6)], [[(-5.6, 12), (-5, 18)], [(-.8, 13), (-.6, 19)], [(4, 12.5), (4.2, 18)], [(9, 8.5), (9.2, 12.5)]]))
WRIST = -19  # 手腕往上伸进袖口里，不然袖口和手之间会露出一条缝


def hand(kind):
    """短短圆圆的手：手指和手掌连成一片，只用浅色线分出指缝。"""
    (x, y, rx, ry), over, under, gaps = HANDS[kind]; p = Part(-45, -30, 45, 60, 7); t = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    for a, b, c, w in under: p.shape(tube([a, b, c], [w, w, w * .9]), SKIN, 0)
    p.shape([(x + rx * np.cos(q), y + ry * np.sin(q)) for q in t], SKIN, 0); p.shape([(-6.5, WRIST, 'c'), (6.5, WRIST, 'c'), (7.5, 6, 'c'), (-7.5, 6, 'c')], SKIN, 0)
    p.shape([(-6.5, WRIST, 'c'), (6.5, WRIST, 'c'), (7, 0, 'c'), (0, 1.5), (-7, 0, 'c')], SKIN_D, 0)
    for g in gaps: p.line(g, 1.7, SKIN_L)
    for a, b, c, w in over: p.shape(tube([a, b, c], [w + 1.6, w + 1.6, w + 1.2]), SKIN_L if kind != 'thumb' else SKIN, 0); p.shape(tube([a, b, c], [w, w, w * .92]), SKIN, 0)
    return outline(compose([(p.done(), 0, 0, 0)]), w=2.8, inner=.5)


def forearm():
    """手肘到袖口的一截袖子，从原点往下 30 长。"""
    a = cut(view('side'), [(119, 386), (172, 386), (174, 398), (177, 408), (175, 418), (171, 432), (160, 428), (148, 426), (134, 428), (123, 434), (121, 426), (115, 418), (115, 405), (120, 395)])
    return outline(compose([(sprite(a, (146, 389), ARM, sx=.78), 0, 0, 0)]), w=2.8)


def leg(f):
    """肤色的腿沿骨架弯曲，袜子和鞋取自设定图。"""
    c = curve(drawn.LEG[f]); n = len(c); p = Part(-50, -40, 60, 90, 3); p.shape(tube(drawn.LEG[f], [20, 19, 18, 17, 16]), (250, 226, 214), 0, zones=[(tube([(x - 7, y) for x, y in drawn.LEG[f]], [8] * 5), (232, 178, 166))]); t = p.done()
    a = cut(view('side'), [(128, 551), (150, 549), (174, 551), (178, 553), (175, 562), (171, 568), (175, 572), (177, 588), (174, 600), (173, 611), (98, 611), (97, 590), (110, 580), (119, 570), (123, 566), (123, 560), (118, 552), (122, 549)])
    e = c[-1]; d = e - c[int(n * .8)]; d /= np.linalg.norm(d); return outline(compose([(t, 0, 0, 0), (sprite(a, (149, 592), .5), np.degrees(np.arctan2(-d[0], d[1])) * .6, *e)]), w=3)


def tail(flat=False):
    return outline(compose([(sprite(tail_src(), (222, 446), BODY, sx=.92, sy=.92), 14 if flat else 0, 0, -14 if flat else -4)]))
