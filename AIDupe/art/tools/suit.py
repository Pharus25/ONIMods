"""她的太空服：把身上的部件整套换成太空服的样子，形状和原来的部件对齐，所以全部动作都能直接用。

python suit.py 输出.png    画设计图（氧气服、喷气服、铅服、氧气面罩）"""
import functools, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
import design as art
from design import HEAD, BODY, compose, cut, one, outline, sprite, view
from ink import Part, curve, tube

# 每种衣服的颜色：布料、布料暗面、镶边、镶边暗面、靴子、靴子亮面、金属、针脚
KINDS = dict(
    atmo=dict(cloth=(246, 248, 253), dark=(200, 212, 234), trim=(112, 178, 236), deep=(66, 122, 196), boot=(52, 54, 98), shine=(96, 104, 164), metal=(236, 180, 84), rust=(190, 126, 48), glass=(196, 226, 250)),
    jet=dict(cloth=(92, 98, 124), dark=(66, 70, 96), trim=(240, 158, 66), deep=(198, 108, 36), boot=(46, 46, 66), shine=(92, 96, 124), metal=(226, 232, 242), rust=(150, 160, 182), glass=(255, 226, 184)),
    lead=dict(cloth=(170, 178, 178), dark=(130, 138, 144), trim=(236, 206, 92), deep=(188, 152, 48), boot=(70, 74, 88), shine=(116, 122, 138), metal=(214, 220, 228), rust=(140, 148, 162), glass=(214, 234, 214)))
WHITE, NAVY, HAIR = (255, 255, 255), (52, 54, 98), (74, 128, 214)
c = lambda *q: [(*x, 'c') for x in q]
ring = lambda x, y, rx, ry, n=16: [(x + rx * np.cos(t), y + ry * np.sin(t)) for t in np.linspace(0, 2 * np.pi, n, endpoint=False)]
done = lambda p, w=3.: outline(compose([(p.done(), 0, 0, 0)]), w=w, inner=.5)
INK = (22, 18, 30)
thin = (62, 64, 104)  # 衣服里面的线，比黑边浅


def whale(p, x, y, s, blue=(58, 116, 206)):
    """围裙上的小鲸鱼徽章，和女仆装上的是同一只。"""
    q = lambda pts: [(x + a * s, y + b * s, *r) for a, b, *r in pts]
    p.shape(q([(-15, 1), (-11, -8), (0, -10), (9, -4), (14, -5), (15, -12, 'c'), (20, -8), (25, -13, 'c'), (24, -4), (18, 0), (13, 8), (1, 12), (-10, 9)]), blue, 0, zones=[(q([(-14, 5), (-4, 8), (8, 5), (12, 12), (0, 16), (-14, 12)]), (188, 220, 250))])
    p.dot(x - 8 * s, y - 1 * s, 1.7 * s, 2 * s, WHITE)
    for a in (-1, 1): p.line(q([(-3, -13), (-3 + 2 * a, -17), (-3 + 6 * a, -17)]), 2.6 * s, blue)


def stitch(p, pts, col, n):
    """沿线的小十字针脚。"""
    k = curve(pts)
    for i in np.linspace(0, len(k) - 1, n).astype(int): x, y = k[i]; p.line([(x - 2.2, y), (x + 2.2, y)], 1.5, col, taper=False); p.line([(x, y - 2.2), (x, y + 2.2)], 1.5, col, taper=False)


def torso(K, back):
    p = Part(-50, -120, 50, -10, 3); body = [(-29, -95), (-14, -101), (14, -101), (28, -95), (32, -80), (27, -62), (28, -36, 'c'), (-28, -36, 'c'), (-28, -62), (-34, -80)]
    p.shape(body, K['cloth'], 0, zones=[([(-36, -100), (-21, -98), (-18, -70), (-19, -34), (-36, -34)], K['dark'])])
    if back:
        p.shape(ring(0, -72, 21, 25), K['trim'], 2.6, zones=[([(-24, -100), (-10, -98), (-10, -44), (-24, -44)], K['deep'])], color=thin); p.line([(-9, -82), (9, -82)], 3, WHITE); p.line([(-9, -74), (9, -74)], 3, WHITE)
    else:
        p.shape([(-36, -106, 'c'), (34, -106, 'c'), (33, -84), (20, -79), (0, -76), (-20, -79), (-36, -84)], K['trim'], 2.2, zones=[([(-38, -106), (-20, -106), (-18, -78), (-38, -80)], K['deep'])], color=thin)
        p.line([(0, -76), (0, -48)], 2.2, thin, taper=False)
        p.shape(c((8, -71), (23, -71), (22, -56), (8, -56)), K['deep'], 2, color=thin); p.dot(12.5, -66.5, 2.2, 2.2, (250, 110, 110)); p.dot(18.5, -66.5, 2.2, 2.2, (150, 236, 150)); p.line([(11, -60.5), (20, -60.5)], 2, WHITE)
        p.line([(-22, -66), (-9, -66)], 2.6, K['trim']); p.line([(-22, -60), (-9, -60)], 2.6, K['trim'])
    p.shape(c((-32, -50), (32, -50), (32, -35), (-32, -35)), K['metal'], 2.4, zones=[(c((-34, -50), (-16, -50), (-16, -35), (-34, -35)), K['rust'])], color=thin)
    if not back: p.dot(0, -42.5, 9, 7.6, thin); p.dot(0, -42.5, 7, 5.8, K['metal']); p.dot(0, -42.5, 3.4, 3, K['rust'])
    return done(p)


def skirt(K, back, sx=1, sy=1):
    """鼓起来的加厚短裙，下摆收在一圈软管里，围裙和小鲸鱼还在。"""
    p = Part(-110, -70, 110, 60, 4); q = lambda pts: [(x * sx, -48 + (y + 48) * sy, *r) for x, y, *r in pts]
    p.shape(q([(-27, -47, 'c'), (27, -47, 'c'), (46, -32), (66, -8), (75, 14), (62, 25), (30, 31), (0, 33), (-30, 31), (-62, 25), (-75, 14), (-66, -8), (-46, -32)]), K['cloth'], 0,
            zones=[(q([(-30, -50), (-24, -44), (-42, -10), (-46, 34), (-84, 30), (-80, -6)]), K['dark'])], lines=[(q([(a * .42, -44), (a * .8, -12), (a, 26)]), 2.4, K['dark'] if a > -50 else thin) for a in (-58, 58)] + [(q([(-74, 1), (-40, 12), (0, 15), (40, 12), (74, 1)]), 2.2, K['dark'])])
    if not back:
        p.shape(q([(-24, -46, 'c'), (24, -46, 'c'), (36, -24), (38, -4), (24, 13), (0, 18), (-24, 13), (-38, -4), (-36, -24)]), WHITE if K is KINDS['atmo'] else (232, 236, 244), 2.8, color=K['trim']); whale(p, -2, -9, .92)
    else:
        for s in (-1, 1): p.shape(q([(0, -44, 'c'), (s * 14, -56), (s * 31, -50), (s * 28, -34), (s * 12, -36)]), WHITE, 2.4); p.shape(q([(0, -42, 'c'), (s * 10, -36), (s * 17, -6, 'c'), (s * 5, -10, 'c')]), WHITE, 2.4)
        p.dot(0, -44 , 6, 6, K['metal'])
    hem = [(-76, 12), (-62, 23), (-30, 30), (0, 32), (30, 30), (62, 23), (76, 12)]
    p.shape(q(tube(hem, [10, 13, 14, 14, 14, 13, 10])), K['trim'], 2.2, zones=[(q(tube([(x, y + 4) for x, y in hem], [5, 6, 7, 7, 7, 6, 5])), K['deep'])], color=thin); stitch(p, q([(x * .88, y - 1) for x, y in hem]), WHITE, 11)
    return done(p, 3.3)


def sleeve(K, f):
    """0 是上臂，1 是整条直着的手臂，2 是手肘到袖口的一截。"""
    p = Part(-50, -40, 50, 130, 5)
    if f == 2: pts, w = [(0, -4), (0, 14), (0, 30)], [27, 30, 26]
    elif f == 1: pts, w = [(-1, -4), (3, 24), (3, 60), (-7, 100)], [28, 34, 34, 28]
    else: pts, w = [(0, -2), (1, 18), (0, 38), (-1, 52)], [27, 36, 36, 28]
    k = curve(pts); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(k, axis=0), axis=1))]; at = lambda d: k[min(len(k) - 1, np.searchsorted(L, d))]
    p.shape(tube(pts, w), K['cloth'], 0, zones=[(tube([(x - 11, y) for x, y in pts], [15] * len(pts)), K['dark'])])
    m = p.mask(tube(pts, w))
    for d, h, col in ((L[-1] * .5, 8, K['trim']),) if f != 1 else ((L[-1] * .3, 8, K['trim']), (L[-1] * .68, 8, K['trim'])):
        x, y = at(d); p.line([(x - 26, y - 1), (x, y + 3), (x + 26, y - 1)], h + 3, thin, clip=m, taper=False); p.line([(x - 26, y - 1), (x, y + 3), (x + 26, y - 1)], h, col, clip=m, taper=False)
    return done(p)


def cuff(K):
    """手套和袖子接口的锁环。"""
    p = Part(-40, -30, 40, 40, 6); p.shape([(-13, -6), (0, -8), (13, -6), (15, 2), (14, 11), (0, 14), (-14, 11), (-15, 2)], K['trim'], 0, zones=[([(-17, -9), (-6, -9), (-6, 16), (-17, 14)], K['deep'])]); p.line([(-15, 1), (0, 4), (15, 1)], 3.2, WHITE, taper=False); return done(p, 2.8)


def hand(K, kind):
    """手形不变，换成手套的颜色。"""
    old = art.SKIN, art.SKIN_D, art.SKIN_L
    try: art.SKIN, art.SKIN_D, art.SKIN_L = K['trim'], K['deep'], tuple(int(v * .72) for v in K['deep']); return art.hand(kind)
    finally: art.SKIN, art.SKIN_D, art.SKIN_L = old


def leg(K, f):
    pts = art.drawn.LEG[f]; k = curve(pts); n = len(k); p = Part(-50, -40, 60, 90, 3); w = [22, 23, 22, 21, 20]
    p.shape(tube(pts, w), K['cloth'], 0, zones=[(tube([(x - 8, y) for x, y in pts], [10] * 5), K['dark'])]); m = p.mask(tube(pts, w)); x, y = k[int(n * .52)]
    for h, col in ((9, thin), (6.4, K['trim'])): p.line([(x - 18, y - 1), (x, y + 2), (x + 18, y - 1)], h, col, clip=m, taper=False)
    b = Part(-40, -40, 40, 30, 5)  # 圆头大靴子，脚踝在原点
    b.shape([(-13, -14), (0, -16), (13, -14), (14, -3), (23, 1), (27, 9), (24, 14, 'c'), (-14, 14, 'c'), (-15, 2)], K['boot'], 0, zones=[([(12, 1), (20, 2), (22, 7), (13, 6)], K['shine'])])
    b.shape([(-16, 9, 'c'), (26, 9, 'c'), (27, 15), (22, 17), (-13, 17), (-17, 15)], K['trim'], 2, color=thin); b.shape([(-15, -17), (0, -19), (15, -17), (16, -9), (0, -7), (-16, -9)], K['cloth'], 2, color=thin)
    for s in (-1, 1): b.shape([(3, -2, 'c'), (3 + s * 7, -7), (3 + s * 8, 2)], K['metal'], 1.8, color=thin)
    e = k[-1]; d = e - k[int(n * .8)]; d /= np.linalg.norm(d); return outline(compose([(p.done(), 0, 0, 0), (b.done(), np.degrees(np.arctan2(-d[0], d[1])) * .6, *(e - (0, 2)))]), w=3, inner=.5)


def ear(K, left):
    """耳朵套：鳍的形状不变，外面是衣服布料，从头盔两侧的接口伸出来。"""
    p = Part(-90, -40, 90, 60, 7); s = 1 if left else -1; q = lambda pts: [(x * s, y, *r) for x, y, *r in pts]; k = 1. if left else 1.18  # 远的一侧画小一点，和原来一样
    p.shape(q([(8, -14), (28, -9), (46 * k, 4), (66 * k, 14, 'c'), (62 * k, 21), (50 * k, 26), (36, 29), (20, 23), (14, 6)]), K['trim'], 0,
            zones=[(q([(12, 14), (30, 14), (48 * k, 15), (70 * k, 13), (64 * k, 30), (30, 36), (12, 30)]), K['cloth']), (q([(12, -14), (24, -14), (24, 34), (12, 32)]), K['deep'])], lines=[(q([(38, 17), (40, 28)]), 2, K['dark']), (q([(50 * k, 16), (52 * k, 25)]), 2, K['dark']), (q([(32, 14), (48 * k, 15), (64 * k, 14)]), 2, thin)])
    return done(p)


def tail(K, flat):
    """尾巴套：一节一节的软管布料，尾鳍是镶边的颜色。"""
    a = art.tail_src(); l = a[..., :3] @ [.3, .59, .11]; under = np.clip((l - 118) / 24, 0, 1)[..., None]; line = np.clip((l - 34) / 16, 0, 1)[..., None]; yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]
    fin = np.clip(((452 - yy) + (xx - 372) * .12) / 3, 0, 1)[..., None]; col = np.array(K['cloth']) * (1 - under) + np.array(K['dark']) * under; col = col * (1 - fin) + np.array(K['trim'], float) * fin
    for (x0, y0), (x1, y1) in (((252, 455), (236, 535)), ((292, 478), (284, 565)), ((334, 488), (340, 562)), ((372, 478), (400, 530)), ((386, 452), (424, 470))):  # 一圈圈的箍
        d = np.abs((x1 - x0) * (y0 - yy) - (x0 - xx) * (y1 - y0)) / np.hypot(x1 - x0, y1 - y0); col = np.where((d < 7.5)[..., None], np.array(thin), col); col = np.where((d < 5)[..., None], np.array(K['trim']), col)
    o = a.copy(); o[..., :3] = art.INK * (1 - line) + col * line; return outline(compose([(sprite(o, (222, 446), BODY, sx=.92, sy=.92, flat=.03), 14 if flat else 0, 0, -14 if flat else -4)]))


def head(K, kind):
    """头盔里的头：两边的长发收短，不穿过玻璃；背面原来画在头上的耳朵换成耳朵套。"""
    if kind != 'back': return art.head({'front': 'lie'}.get(kind, kind))
    p = [(210, 8), (318, 8), (318, 60), (360, 110), (384, 176), (390, 208), (372, 226), (356, 262), (330, 275), (222, 290), (115, 275), (90, 262), (74, 226), (56, 208), (62, 176), (75, 140), (110, 90), (165, 55), (210, 45)]
    h = one(sprite(cut(view('back'), p), (222, 306), HEAD, 0, 8, flat=.06)); return compose_done([(ear(K, True), 0, 92, -58), (ear(K, False), 0, -98, -58), (h, 0, 0, 0)])


def compose_done(items):
    im, R, box = compose(items); return im, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, box[2] - box[0], box[3] - box[1]


DOME = [(-3, -190), (50, -182), (91, -153), (113, -108), (115, -62), (99, -18), (66, 9), (30, 18), (-3, 20), (-36, 18), (-72, 9), (-105, -18), (-121, -62), (-119, -108), (-97, -153), (-56, -182)]


def port(p, K, x, y, rx=8, ry=17):
    """头盔上耳朵伸出来的接口。"""
    p.dot(x, y, rx + 2.6, ry + 2.6, INK); p.dot(x, y, rx, ry, K['metal']); p.dot(x + 1.5, y + 2, rx - 3.2, ry - 4.4, K['rust'])


def helm(K, side):
    """圆玻璃头盔：中间几乎透明，边上带一点颜色和高光，底下是锁环。坐标跟着头。side 是 front、side、back。"""
    p = Part(-150, -215, 150, 60, 8); m = np.asarray(p.mask(DOME)) / 255.; d = ndi.distance_transform_edt(m > .5) / 4; g = np.array(K['glass'], float); H, W = m.shape
    a = np.zeros((H, W, 4)); edge = np.clip(1 - d / 26, 0, 1) ** 2; a[..., :3] = g; a[..., 3] = m * (18 + 105 * edge); p.im = Image.fromarray(a.astype(np.uint8)); q = Part(-150, -215, 150, 60, 8)
    for pts, w in (([(-104, -112), (-94, -140), (-74, -161)], 9), ([(-107, -92), (-107, -99)], 8), ([(98, -32), (86, -15), (70, -4)], 6)): q.line(pts, w, WHITE)
    e = np.asarray(q.im).copy(); e[..., 3] = (e[..., 3] * .82).astype(np.uint8); p.im.alpha_composite(Image.fromarray(e))
    k = curve(DOME, True); k = np.vstack([k, k[:1]]); p.paint(p.stroke_mask(k, 7.5), thin); p.paint(p.stroke_mask(k, 3.4), tuple(int(v) for v in g * .5 + 127))
    if side != 'side': port(p, K, -119, -54); port(p, K, 113, -54)
    p.shape([(-50, 8), (-26, 14), (-2, 16), (24, 14), (46, 8), (50, 18), (26, 27), (-2, 29), (-30, 27), (-54, 18)], K['trim'], 4, zones=[([(-60, 4), (-30, 6), (-32, 34), (-60, 30)], K['deep'])], color=INK); p.line([(-48, 13), (-26, 20), (-2, 22), (24, 20), (45, 13)], 2.6, WHITE, taper=False)
    if side == 'back': p.shape(c((-12, 13), (8, 13), (8, 30), (-12, 30)), K['metal'], 3.4, zones=[(c((-14, 23), (10, 23), (10, 32), (-14, 32)), K['rust'])], color=INK); return p.done()
    x = 24 if side == 'side' else -2; y = 13 if side == 'side' else 18  # 领口的蝴蝶结和蓝宝石
    for t in (-1, 1): p.shape([(x, y, 'c'), (x + t * 9, y - 8), (x + t * 19, y - 9), (x + t * 18, y + 11), (x + t * 9, y + 10)], NAVY, 3.4, zones=[([(x + t * 6, y + 3), (x + t * 22, y + 3), (x + t * 22, y + 15), (x + t * 6, y + 15)], (38, 40, 76))], color=INK)
    p.dot(x, y, 7.2, 7.8, INK); p.dot(x, y, 5.6, 6.2, K['metal']); p.dot(x, y, 4, 4.6, (46, 150, 226)); p.dot(x - 1.3, y - 1.6, 1.3, 1.5, WHITE)
    if side != 'side': return p.done()
    q = Part(-150, -215, 150, 60, 8); port(q, K, -32, -50, 13, 17); return compose_done([(p.done(), 0, 0, 0), (ear(K, False), -4, -26, -54), (q.done(), 0, 0, 0)])  # 侧面：耳朵朝着镜头


def mask(side=False):
    """氧气面罩：只罩住嘴，衣服不变。坐标跟着头。"""
    if side:
        p = Part(-150, -120, 150, 60, 8); t = (112, 178, 236); p.line([(50, -8), (10, -18), (-24, -32)], 8, INK, taper=False); p.line([(50, -8), (10, -18), (-24, -32)], 4.4, t, taper=False)
        p.shape([(46, -17), (62, -20), (73, -11), (75, 0), (66, 10), (49, 11), (42, -2)], WHITE, 4.4, zones=[([(40, 2), (60, 6), (80, 1), (70, 18), (44, 18)], (206, 222, 242))], color=INK); p.shape([(48, 1), (55, -2), (62, 1), (62, 16), (55, 19), (48, 16)], t, 3.6, zones=[(c((46, 6), (64, 6), (64, 11), (46, 11)), WHITE)], color=INK); return p.done()
    p = Part(-150, -120, 150, 60, 8); t = (112, 178, 236); d = (66, 122, 196)
    for pts in ([(-16, -8), (-50, -16), (-80, -34)], [(26, -8), (56, -14), (78, -28)]): p.line(pts, 8, INK, taper=False); p.line(pts, 4.4, t, taper=False)
    p.shape([(-17, -13), (2, -18), (23, -13), (28, -1), (18, 11), (3, 14), (-13, 11), (-22, -1)], WHITE, 4.4, zones=[([(-24, 2), (3, 6), (30, 2), (26, 18), (-20, 18)], (206, 222, 242))], color=INK)
    p.dot(3, -1, 8.6, 8.2, INK); p.dot(3, -1, 6.6, 6.2, t); p.line([(-1, -3.4), (7, -3.4)], 1.8, d); p.line([(-1, .8), (7, .8)], 1.8, d)
    for s in (-1, 1): x = 3 + s * 24; p.shape([(x - 7, 0), (x, -3), (x + 7, 0), (x + 7, 15), (x, 18), (x - 7, 15)], t, 3.6, zones=[(c((x - 9, 5), (x + 9, 5), (x + 9, 10), (x - 9, 10)), WHITE)], color=INK)
    return p.done()


def pack(K, kind):
    """背上的气罐；喷气服是两个鲸鱼尾巴形状的喷口。坐标跟着身体。"""
    p = Part(-120, -130, 120, 20, 9)
    for s in (-1, 1):
        if kind == 'jet':
            p.shape([(s * 14, -92), (s * 60, -92), (s * 60, -76), (s * 14, -76)], K['cloth'], 2.6, color=thin)
            p.shape([(s * 62, -108, 'c'), (s * 78, -112), (s * 92, -100), (s * 95, -72), (s * 90, -52, 'c'), (s * 62, -52, 'c'), (s * 58, -78)], K['trim'], 0, zones=[(c((s * 50, -84), (s * 100, -84), (s * 100, -72), (s * 50, -72)), K['cloth']), (c((s * 86, -115), (s * 100, -115), (s * 100, -50), (s * 86, -50)), K['deep'])])
            p.shape(c((s * 66, -53), (s * 87, -53), (s * 94, -34), (s * 59, -34)), K['metal'], 2.6, zones=[(c((s * 50, -41), (s * 100, -41), (s * 100, -30), (s * 50, -30)), K['rust'])], color=thin)
        else: p.shape([(s * 14, -96), (s * 32, -108), (s * 47, -100), (s * 49, -70), (s * 46, -48), (s * 14, -48)], K['trim'], 0, zones=[([(s * 10, -76), (s * 60, -76), (s * 60, -66), (s * 10, -66)], WHITE)])
    return done(p)


def parts(kind):
    """{(部件, 帧): 画法}，没列出来的部件（眼睛、嘴、呆毛等）照旧。"""
    if kind == 'mask': return {('helm', 0): mask, ('helm', 1): functools.partial(mask, True)}  # 背面看不到面罩
    K = KINDS[kind]; P = functools.partial; o = {('torso', i): P(torso, K, bool(i)) for i in (0, 1)}
    o.update({('skirt', 0): P(skirt, K, False), ('skirt', 1): P(skirt, K, False, 1, .7), ('skirt', 2): P(skirt, K, True), ('skirt', 3): P(skirt, K, False, .66), ('cuff', 0): P(cuff, K), ('pack', 0): P(pack, K, kind)})
    o.update({('sleeve', i): P(sleeve, K, i) for i in range(3)}); o.update({('leg', i): P(leg, K, i) for i in range(4)}); o.update({('hand', i): P(hand, K, h) for i, h in enumerate(('fist', 'relax', 'open', 'flat', 'side', 'point', 'thumb', 'back', 'fistback'))})
    o.update({('ear', i): P(ear, K, bool(i)) for i in (0, 1)}); o.update({('tail', i): P(tail, K, bool(i)) for i in (0, 1)}); o.update({('helm', i): P(helm, K, k) for i, k in enumerate(('front', 'side', 'back'))}); o['head', 0] = P(head, K, 'front'); o['head', 2] = P(head, K, 'back'); return o


class Suited:
    """画图时的部件来源：有太空服版本的用太空服的，其余用原来的。"""
    def __init__(s, kind='atmo'): import dupe; s.p = parts(kind); s.d = dupe.HandDupe(); s.c = {}
    def get(s, sym, f):
        k = sym[7:], f
        if k not in s.p or not sym.startswith('aidupe'): return s.d.get(sym, f)
        if k not in s.c: s.c[k] = s.p[k]()
        return s.c[k]


def symbols(kind):
    """{部件名: [每一帧怎么画]}，打包用。换掉的部件每一帧都要有，没改的帧用原来的。"""
    import dupe
    p = parts(kind); o = {}
    for s, _ in p: o.setdefault('aidupe_' + s, [p.get((s, i), functools.partial(dupe.part, 'aidupe_' + s, i)) for i in range(len(dupe.PARTS['aidupe_' + s]))])
    return o


SHOW = [('走路', 'anim_loco_walk', 'floor_floor_1_0_loop', 8), ('跑步', 'anim_loco_new', 'floor_floor_1_0_loop', 4), ('挖掘', 'anim_construction_default', 'dig_fwd_loop', 6), ('往上爬', 'anim_loco_new', 'ladder_ladder_0_1_loop', 4), ('往下爬', 'anim_loco_new', 'ladder_ladder_0_-1_loop', 4),
        ('往上跳', 'anim_loco_new', 'floor_floor_2_1', 14), ('掉落', 'anim_loco_new', 'fall_loop', 5), ('滑杆', 'anim_loco_firepole', 'pole_pole_0_-1_loop', 4), ('发电轮', 'anim_interacts_generatormanual', 'working_loop', 10), ('在地上睡', 'anim_sleep_floor', 'working_loop', 3)]


TOP = [('平时', None), ('氧气服', 'atmo'), ('喷气服', 'jet'), ('铅服', 'lead'), ('氧气面罩', 'mask')]


def cell(a):
    """设计图里的一格。"""
    import dupe
    from render import draw
    from PIL import ImageFont
    e, kind, w, h, k, foot, name = a; src = Suited(kind) if kind else dupe.HandDupe(); mt, mh = (next(z['m'] for z in e if z['sym'] == s) for s in ('aidupe_torso', 'aidupe_head')); lie = abs(mh[4] - mt[4]) > 60
    x, y = ((mt[4] + mh[4]) / 2 + 40, -17) if lie else (mt[4] * .4 + mh[4] * .6, mt[5]); s = Image.new('RGBA', (w, h), (225, 228, 232, 255))
    s.alpha_composite(draw([z for z in dupe.fit(e) if z['sym'].startswith('aidupe')], src, size=(w, h), origin=(w / 2 - x * k, foot - (y + 62) * k), scale=k)); ImageDraw.Draw(s).text((w // 2, h - 22), name, fill=(60, 62, 90), font=ImageFont.truetype('msyhbd.ttc', 26), anchor='mm'); return s.convert('RGB')


def sheet(out):
    """设计图：上面是平时和四种装备，下面是氧气服做各种动作。"""
    from concurrent.futures import ProcessPoolExecutor
    import designed
    A = designed.clips(); W, H, h = 460, 560, 430; m0 = A['anim_idles_default', 'idle_default'][0]; s = Image.new('RGB', (5 * W, H + 2 * h))
    J = [(m0, k, W, H, 1.32, 500, n) for n, k in TOP] + [(A[f, a][k], 'atmo', W, h, 1.02, 375, n) for n, f, a, k in SHOW]
    with ProcessPoolExecutor(6) as ex:
        for i, g in enumerate(ex.map(cell, J)): s.paste(g, (i % 5 * W, 0 if i < 5 else H + (i // 5 - 1) * h))
    s.save(out)


if __name__ == '__main__': sheet(sys.argv[1])
