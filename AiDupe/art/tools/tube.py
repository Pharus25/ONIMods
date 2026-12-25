"""单独设计的动作：运输管道。

在管子里像坐滑梯：两手贴着裙边，头发和尾巴拖在后面，眯眼笑着往前冲。出来时翻着跟头飞出去，落地蹲稳、晃晃头，或者抓住梯子、滑杆。
身体的路线、什么时候翻跟头都取自原版，管子的宽度也一样，所以尾巴和耳朵要收着，不从管壁里穿出来。"""
import functools
from climb import LADDER, POLE, SOFT, HARD, torso
from operate import trace
from swim import *

F = 'anim_loco_tube'
ROCKET = P(STAND, gnd=0, f1=3, f2=3, nf=3, ff=3, nx=-52., ny=-84., nl=30., nu=50., nb=1., fx=66., fy=-78., fl=30., fu=45.3, fb=-1., hr=-3., er=-30., el=30., ah=-26., skw=-.14, skh=.1, ts=.8, ey=5, mo=1)
WHERE = {'0_1': (-12., 6., 0.), '1_0': (-88., -45., 90.), '0_-1': (10., -178., 180.)}  # 管子里三个方向的位置和朝向


def ride_(way, k, n=20):
    """在管子里飞：身子一颠一颠，尾巴尖甩来甩去，一会儿张嘴欢呼一会儿眯眼笑。"""
    w = TAU * k / n; x, y, r = WHERE[way]; b = S(2 * w); ux, uy = np.sin(np.radians(r)), -np.cos(np.radians(r))
    p = P(ROCKET, x=x + 6 * b * ux, y=y + 6 * b * uy, rot=r, hr=-3. + 2 * S(w), sq=.018 * b, nx=-52. - 3 * S(w), fx=66. + 3 * S(w), a1=5 + 5 * S(w), a2=-5 + 5 * S(w), er=-30 + 5 * S(3 * w), el=30 - 5 * S(3 * w), ah=-26 + 9 * S(3 * w), hl=.98 + .04 * S(2 * w - 1), hs=.05 * S(3 * w), skw=-.14 + .03 * S(3 * w))
    p.update(mo=6 if 5 <= k < 14 else 1); return trail(p, 5 * S(3 * w))


def trail(p, d=0.):
    """头发和尾巴顺着身体拖在后面。"""
    r = p['rot'] + p['lean']; return P(p, ha=r - damp(r), tl=-62. + d)


def ride_down(k): return ride_('0_-1', k)


def stuck(k, n=28):
    """堵在管子里：抱着膝盖缩成一团，鼓着腮帮子左右看。"""
    w = TAU * k / n; look_ = ease(4, 9, k) * (1 - ease(18, 23, k)); p = P(ROCKET, x=-10., y=68., sq=.1, hr=-5. + 11 * look_, hx=-3. + 6 * look_, hy=5. + 1.2 * S(2 * w), a1=-58., a2=-54., f1=3, f2=3, skf=1, skw=-.12, skh=.05, nx=0., ny=-86., nl=36., nu=44., fx=28., fy=-84., fl=36., fu=42., nf=1, ff=1, fup=1, hl=.56, er=-24. + 4 * S(2 * w), el=24. - 4 * S(2 * w), ah=-10 + 5 * S(2 * w), ey=1, mo=7, tm=1, tf=1, tl=-34. + 6 * S(2 * w), tx=-14., ty=6., ts=.7)
    if k in (13, 14, 15): p['ey'] = 2
    return p


TOSS = dict(sq=.05, lean=6., hr=2., hy=2., a1=30., a2=-22., l1=14., l2=10., nx=-90., ny=-176., nl=42., nu=48., nb=-.8, fx=118., fy=-168., fl=42., fu=46., fb=.8, er=20., el=-20., ah=16., skw=.08, skh=-.05, ts=.95)  # 翻跟头时手脚张开


def spin(fs):
    """原版这一段的 (上身位置, 转了多少度)，角度是连续的，可以超过一圈。"""
    r = trace(fs); th = [q['th'] for q in r]; return torso(fs), [t - th[0] for t in th]


def leave_(nm, fs):
    """从管子里飞出来：往上或往前冲出管口，翻一个跟头，落在地上，或者抓住梯子、滑杆。"""
    frm, to, dx, dy = nm.split('_'); d = (200. * int(dx), -200. * int(dy)); n = len(fs); m = n - 1; c, th = spin(fs); way = min(WHERE, key=lambda w: abs(wrap_(WHERE[w][2] - trace(fs[:1])[0]['th'] - 5)))
    a = ride_(way, 0); b = dict(floor=STAND, ladder=LADDER, pole=POLE)[to]; r0 = a['rot']; turns = round((r0 + th[-1]) / 360.) * 360.
    X = [STAND['x'] + q[0] + 3 for q in c]; Y = [STAND['y'] + q[1] + 63 for q in c]; end = (b['x'] + d[0], b['y'] + d[1])
    if to == 'floor': land = next(k for k in range(n) if all(Y[j] > d[1] - 12 for j in range(k, min(n, k + 3))) and abs(X[k] - end[0]) < 45)
    else: land = next(k for k in range(n) if all(abs(X[j] - X[-1]) < 30 and abs(Y[j] - Y[-1]) < 45 for j in range(k, n)))
    land = max(land, 5); out = max(1, round(land * .25)); keys = [(out, {k: v for k, v in SOFT(a).items() if k not in ('rot', 'ha', 'tl')}), (out, dict(mo=6, ey=STAR)), (max(out + 1, round(land * .55)), TOSS), (max(out + 1, round(land * .5)), dict(nf=2, ff=2, f1=2, f2=1, ey=4, mo=6))]
    if to == 'floor':
        keys += [(land, dict(sq=.17, lean=9., hr=7., hy=8., a1=12., a2=-14., l1=0., l2=0., nx=-60., ny=-94., nl=32., nu=50., nb=1., fx=68., fy=-86., fl=32., fu=46., fb=-1., er=-20., el=20., ah=-18., skw=.12, skh=-.07, hs=.05, hl=1.04, ts=1.)), (land, dict(gnd=1, f1=1, f2=1, nf=1, ff=1, ey=4, mo=8, flr=d[1]))]
        t = land + 3; e = m - 1; dizzy = e - t > 9
        if dizzy: keys += [(t, dict(ey=3, mo=6)), (t + 1, dict(sq=.08, lean=4., hr=0., hy=4.)), (e - 6, dict(sq=.06, lean=3., hy=3., nx=-62., ny=-100., fx=68., fy=-90.)), (e - 5, dict(ey=5, mo=1))]
        keys += [((max(t, e - 4)), dict(f1=0, f2=0)), (e - 1, {**{k: v for k, v in SOFT(STAND).items()}, 'sq': -.02, 'er': 6., 'el': -6., 'ah': 8.}), (e, dict(ey=0, mo=0)), (m, SOFT(STAND))]
    else:
        g = land - 1; hard = HARD(b); keys += [(land, {**SOFT(b), 'sq': .09, 'hr': b['hr'] + 6., 'hy': 4., 'ah': -12., 'er': -10., 'el': 10., 'skw': .06}), (g, {**hard, 'ey': 4, 'mo': 8}), (min(m - 1, land + 4), dict(ey=5, mo=1)), (m - 1, dict(ey=0, mo=0)), (m, SOFT(b))]
    q = tracked(n, keys, a); o = []
    for k, p in enumerate(q):
        u = ease(0, land, k); w = ease(max(0, land - 4), land, k); x = X[k] + (a['x'] - X[0]) * (1 - u) + (end[0] - X[-1]) * u; y = Y[k] + (a['y'] - Y[0]) * (1 - u) + (end[1] - Y[-1]) * u
        if to == 'floor' and k >= land: y = end[1] + (6. * pulse(k, land - 4, land + 5)); x = end[0] + (x - end[0]) * (1 - ease(land, m, k))
        r = (r0 + th[k]) * (1 - w) + turns * w; r = r - turns if k >= land else r; p = P(p, x=x, y=y, rot=r + (b['rot'] * w)); air = 1 - w; f = hold(k, out, land)
        if k < land:
            h = trail(p, 14 * S(k * 1.3)); drag = 26 * np.sign(th[-1] or 1) * f; e_ = SOFT(b)
            p = P(p, ha=(h['ha'] - drag) * air + e_['ha'] * w, tl=(h['tl'] - drag) * air + e_['tl'] * w); p = add(p, a1=16 * S(k * 1.7) * f, a2=-16 * S(k * 1.7) * f, er=8 * S(k * 2.1) * f, el=-8 * S(k * 2.1) * f)
        elif to == 'floor' and dizzy: s = hold(k, land + 2, m - 5); p = add(p, hr=8 * S((k - land) * 1.05) * s, ah=10 * S((k - land) * 1.05 - 1) * s, x=2 * S((k - land) * 1.05) * s, tl=6 * S((k - land) * .8) * s)
        o.append(p)
    return o


def hold(k, a, b): return ease(a, a + 3, k) * (1 - ease(b - 3, b, k))
def wrap_(a): return (a + 180) % 360 - 180


def bend(nm, fs):
    """拐弯：顺着弯头转过去，头发和尾巴甩到外侧。"""
    _, _, dx, dy, ax = nm.split("_"); n = len(fs); m = n - 1; c, th = spin(fs); dx, dy = int(dx), int(dy)
    a = ride_('1_0' if ax == 'x' else '0_1' if dy > 0 else '0_-1', 0); b = ride_('1_0' if ax == 'y' else '0_1' if dy > 0 else '0_-1', 0); left = ax == 'y' and dx < 0; r1 = a['rot'] + (-90 if (left and dy > 0) else 90 if (left and dy < 0) else wrap_(b['rot'] - a['rot']))
    if left: b = P(b, x=-b['x'])  # 往左拐：身体朝左躺着
    X, Y = [q[0] - c[0][0] for q in c], [q[1] - c[0][1] for q in c]; end = (b['x'] + 200. * dx, b['y'] - 200. * dy); o = []
    for k in range(n):
        u = ease(0, m, k) * .5 + .5 * k / m; v = (k / m) ** 1.5; g = pulse(k, 0, m); p = P(ROCKET, x=a['x'] + X[k] + (end[0] - a['x'] - X[-1]) * u, y=a['y'] + Y[k] + (end[1] - a['y'] - Y[-1]) * u, rot=a['rot'] + (r1 - a['rot']) * v, mo=6 if 2 <= k < m - 1 else 1, a1=5., a2=-5.)
        s = np.sign(r1 - a['rot']); p = add(p, hr=6 * s * g, sq=.05 * g, a1=-12 * s * g, a2=-12 * s * g, er=-6 * g, el=6 * g, ah=-14 * s * g); p = trail(p, 0.); o.append(add(p, tl=-20 * s * g, ha=-14 * s * g))
    return o


def poses():
    """{(文件, 动作名): [每帧参数]}"""
    o = {}; s = stuck(0); go = ride_('0_1', 0)
    for nm, (_, fs) in kanim.load_anim(F).items():
        n = len(fs); q = nm.split('_')
        if nm == 'tube_idle_loop': r = [stuck(k) for k in range(n)]
        elif nm == 'tube_idle_pre': r = [mixw(go, s, ease(-1, n - 1, k), k < 1) for k in range(n)]
        elif nm == 'tube_idle_pst': r = [mixw(s, go, ease(0, n, k), k < 1) for k in range(n)]
        elif nm.endswith('_loop'): r = [ride_('_'.join(q[2:4]), k, n) for k in range(n)]
        elif q[1] == 'tube' and q[0] == 'tube': r = bend(nm, fs)
        elif q[0] == 'tube': r = leave_(nm, fs)
        else: continue  # floor_tube_0_2 只有一帧，游戏不用
        o[F, nm] = r
    return o


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    return finish(poses())


if __name__ == '__main__':
    preview(poses())
