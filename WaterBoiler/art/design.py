"""沸水器的部件。改样子改这里，动作在 motion.py。"""
import numpy as np
from ink import INK, K, Pen, box, curve, ell, tube

COPPER, BRASS, SLATE, IRON, STEEL, RED, CREAM = (190, 104, 66), (206, 164, 62), (66, 88, 106), (50, 53, 64), (146, 154, 166), (168, 58, 50), (236, 226, 196)
CX = -14                      # 铜罐的中线，右边留给蒸汽管
GLASS = (CX - 29, -404, CX + 29, -218)  # 水位窗
DIAL = (CX, -474)             # 压力表
FIRE = (-64, -138, 26, -58)   # 炉膛窗
LAMP, KNOB = (56, -122), (57, -78)
SPOUT = (82, -302)            # 蒸汽出口，在第 2 格，和代码里出蒸汽的那一格一致
LID = (CX, -536)              # 安全阀落座的位置
LEVELS = 24
AREA = (-116, -600, 124, 8)


def rivets(p, xs, y):
    for x in xs: p.shape(ell(x, y, 4.2), BRASS, 2.6, bottom=2)


def coil(p, color, w):
    """炉膛里的电热丝。"""
    x0, y0, x1, y1 = FIRE; n = 7; xs = np.linspace(x0 + 9, x1 - 9, n * 2); pts = [(x, y0 + 19 if i % 2 else y1 - 17) for i, x in enumerate(xs)]
    p.line(curve([(x0 - 6, y1 - 22, 'c')] + pts + [(x1 + 6, y1 - 22, 'c')], False), w, color, p.mask(box(*FIRE, 14)), taper=False)


def body(p):
    # 蒸汽管在最后面
    o, c, n = tube([(20, -470), (36, -506), (60, -520), (79, -500), (82, -462), (82, -400), (82, -338)], 25)
    p.shape(o, STEEL, 6)
    if not p.bp: k = p.last; p.line(c + n * 7.5, 6, (102, 108, 124), k, False); p.line(c - n * 6, 4, (206, 212, 220), k, False)
    for y in (-452, -384): p.shape(box(64, y - 9, 100, y + 9, 4), BRASS, 4.5, bottom=5, left=5)
    p.shape(curve([(68, -350, 'c'), (96, -350, 'c'), (98, -326), (108, -302, 'c'), (56, -302, 'c'), (66, -326)]), BRASS, 5.5, right=10, left=5, scratch=2)
    p.shape(ell(82, -302, 25, 6), (58, 40, 34), 4)
    # 进水管：从底座绕进铜罐
    o, c, n = tube([(40, -232), (60, -232), (72, -220), (72, -186)], 19); p.shape(o, STEEL, 5.5)
    if not p.bp: p.line(c + n * 5, 4, (102, 108, 124), p.last, False)
    p.shape(box(58, -204, 87, -188, 4), IRON, 4.5, left=4)
    # 炉膛和底座
    for x in (-82, 46): p.shape(box(x, -20, x + 36, 0, 4), IRON, 5.5, right=8)
    p.shape(curve([(-86, -26, 'c'), (-92, -96), (-87, -170, 'c'), (87, -170, 'c'), (92, -96), (86, -26, 'c')]), SLATE, 7, right=17, left=7, bottom=9, scratch=12, hatch=13)
    p.shape(box(-95, -36, 95, -17, 5), IRON, 6, right=20, top=4, scratch=3)
    x0, y0, x1, y1 = FIRE; p.shape(box(x0 - 10, y0 - 10, x1 + 10, y1 + 10, 20), BRASS, 5.5, right=6, bottom=5, left=4)
    p.shape(box(*FIRE, 14), (44, 30, 36), 5)
    if p.bp: coil(p, INK, 2.4)
    else: coil(p, INK, 9.5); coil(p, (116, 72, 62), 5)
    p.shape(ell(*LAMP, 13), IRON, 4.5); p.shape(ell(*LAMP, 8), (96, 40, 38), 3)
    p.shape(ell(*KNOB, 15), IRON, 4.5, bottom=5)
    for a in np.radians(np.arange(150, 391, 40)): q = np.array(KNOB); d = np.array([np.cos(a), np.sin(a)]); p.line([q + d * 9.5, q + d * 12.5], 1.6, CREAM, detail=True)
    p.line([KNOB, (KNOB[0] + 5, KNOB[1] - 8)], 3.4, CREAM)
    # 铜罐
    p.shape(curve([(-82, -178, 'c'), (-86, -250), (-86, -360), (-82, -440, 'c'), (54, -440, 'c'), (58, -360), (58, -250), (54, -178, 'c')]), COPPER, 7, dark=(136, 66, 48), light=(232, 156, 106), right=19, left=8, scratch=20, hatch=20)
    p.blob(box(-73, -412, -67, -336, 3), (250, 212, 170)); p.blob(box(-73, -326, -67, -312, 3), (250, 212, 170))
    # 水位窗：先画框，再把中间挖空，水从后面透出来
    x0, y0, x1, y1 = GLASS; p.shape(box(x0 - 11, y0 - 11, x1 + 11, y1 + 11, 40), BRASS, 5.5, right=6, bottom=6, left=4)
    p.erase(box(*GLASS, 29)); p.line(box(*GLASS, 29), 5, taper=False, closed=True)
    # 圆顶、管箍、压力表
    p.shape(curve([(-80, -444, 'c'), (-72, -484), (-46, -510), (CX, -518), (18, -510), (44, -484), (52, -444, 'c')]), COPPER, 6.5, dark=(136, 66, 48), light=(232, 156, 106), right=16, top=6, scratch=6, hatch=6)
    p.shape(box(-94, -450, 66, -428, 5), BRASS, 6, right=14, top=5, scratch=4); rivets(p, (-80, -47, CX, 19, 52), -438)
    p.shape(box(-96, -192, 68, -166, 5), BRASS, 6, right=14, top=5, scratch=4); rivets(p, (-81, -48, CX, 20, 53), -178)
    p.shape(box(CX - 17, -534, CX + 17, -511, 4), BRASS, 5, right=8, left=4)
    p.shape(ell(*DIAL, 27), BRASS, 5, right=6); p.shape(ell(*DIAL, 19.5), CREAM, 3.5)
    if not p.bp: p.line(ell(*DIAL, 14.5, None, -35, 35), 4, (206, 62, 48), taper=False)
    for a in np.radians(np.arange(150, 391, 30)): d = np.array([np.cos(a), np.sin(a)]); p.line([DIAL + d * 12.5, DIAL + d * 16.5], 1.5, detail=True)


def needle(p):
    """画在原点，朝上。"""
    p.line([(0, 4), (0, -14)], 3.2, (60, 30, 34)); p.shape(ell(0, 0, 3.4), IRON, 1.5)


def lid(p):
    """安全阀的盖子，原点在落座的位置。"""
    p.shape(curve([(-25, 0, 'c'), (-23, -13), (-9, -23), (9, -23), (23, -13), (25, 0, 'c')]), RED, 5.5, right=9, top=4, scratch=3)
    p.shape(box(-28, -5, 28, 4, 4), IRON, 4.5, top=2); p.shape(ell(0, -28, 7), BRASS, 4.5, bottom=4)


def hot(p):
    """烧红的电热丝，盖在冷的上面。"""
    m = p.mask(box(*FIRE, 14)); p.paint(m, (190, 62, 26), .75); coil(p, (110, 26, 20), 10); coil(p, (255, 128, 40), 6.2); coil(p, (255, 226, 140), 2.6)


def glow(p):
    x0, y0, x1, y1 = FIRE; p.soft(box(x0 - 8, y0 - 8, x1 + 8, y1 + 8, 24), (255, 132, 44), 15, .5)


def lamp(p):
    p.blob(ell(*LAMP, 7.5), (120, 226, 96)); p.blob(ell(LAMP[0] - 2.5, LAMP[1] - 2.5, 2.4), (232, 255, 214))


def lamp_glow(p): p.soft(ell(*LAMP, 11), (120, 236, 100), 6, .6)


def glass(p):
    """玻璃的反光和刻度，盖在水前面。"""
    x0, y0, x1, y1 = GLASS; m = p.mask(box(*GLASS, 29)); w = (255, 255, 255)
    p.paint(m, (190, 225, 240), .07); p.blob(box(x0 + 8, y0 + 26, x0 + 15, y1 - 58, 3.5), w, .62); p.blob(box(x0 + 8, y1 - 50, x0 + 15, y1 - 36, 3.5), w, .62)
    for i, y in enumerate(np.linspace(y1 - 28, y0 + 28, 9)): p.line([(x1 - 2, y), (x1 - (15 if i % 4 == 0 else 9), y)], 2.6, (30, 28, 36), taper=False, detail=True, alpha=.8)


def pane(p):
    """水位窗里空着的底色。"""
    m = p.mask(box(*GLASS, 31)); p.paint(m, (52, 58, 74)); x0, y0, x1, y1 = GLASS; p.blob(box(x1 - 13, y0 + 4, x1 + 2, y1 - 4, 8), (38, 42, 56), .8)


def water(p, k):
    """第 k 档水位（1 到 LEVELS）。只用灰白色，颜色由游戏按液体种类染。"""
    x0, y0, x1, y1 = GLASS; y = y1 - 6 - (y1 - y0 - 26) * k / LEVELS; r = p.mask(box(x0 - 1, y0 - 1, x1 + 1, y1 + 1, 30)); xs = np.linspace(x0 - 3, x1 + 3, 30); wave = y + 1.8 * np.sin((xs - x0) / 58 * 2 * np.pi + k * .9)
    from PIL import ImageChops
    cut = lambda a: ImageChops.multiply(r, p.mask(a)); low = [(x1 + 3, y1 + 4), (x0 - 3, y1 + 4)]
    p.paint(cut(np.vstack([np.c_[xs, wave], low])), (226, 226, 226)); p.paint(cut([(x1 - 16, y + 3), (x1 + 3, y + 3), (x1 + 3, y1 + 4), (x1 - 16, y1 + 4)]), (186, 186, 186))
    p.paint(ImageChops.multiply(r, p.stroke(np.c_[xs, wave], 4.5)), (255, 255, 255))


def bubble(p): p.blob(ell(0, 0, 5.5), (226, 246, 255), .55); p.line(ell(0, 0, 5), 1.5, (246, 253, 255), closed=True, taper=False); p.blob(ell(-1.6, -1.8, 1.7), (255, 255, 255))


def puff(p, k):
    """一团蒸汽，三种形状。"""
    r = np.random.default_rng(40 + k); b = [(0, 0, 21)] + [(np.cos(a) * 17, np.sin(a) * 13, r.uniform(10, 15)) for a in np.linspace(0, 2 * np.pi, 7)[:-1] + r.uniform(0, 1)]
    from PIL import ImageChops
    m = p.blank()
    for x, y, q in b: m = ImageChops.lighter(m, p.mask(ell(x, y, q)))
    p.paint(m, (244, 248, 252)); d = ImageChops.subtract(m, ImageChops.offset(m, -4 * K, -7 * K)); p.paint(d, (204, 214, 226)); p.line(ell(-3, -2, 11, 9, 170 + 40 * k, 330 + 40 * k), 2.6, (204, 214, 226))


def mist(p): p.soft(ell(0, 0, 15, 20), (240, 247, 252), 5, .55)


SMALL = (-50, -50, 50, 50)
