"""单独设计的动作：爬梯子和滑杆，以及跳上、跳下、跨过去的过渡动作。

身体走的路线取自原版（落点、脚步声才对得上），姿势全部重新摆。梯子横档间距约 50，杆子在 x=0。"""
from daily import *

NEW, POLES, IDLE = 'anim_loco_new', 'anim_loco_firepole', 'anim_idles_default'
SLOW = {'anim_loco_wounded': ('ladder_ladder_0_1', 'ladder_ladder_0_-1'), 'anim_climb_slow': ('ladder_climb_up', 'ladder_climb_dn')}
# 停在梯子上：一只手抓着边框，一只脚踩着横档，另一条腿垂着，尾巴从下面勾住
LADDER = P(STAND, x=-8., y=-16., gnd=0, a1=14., a2=-30., f1=1, f2=1, l1=8., tl=-30., nx=-102., ny=-176., nl=40., nu=48., nb=1., nf=0, hr=-3.)
# 停在滑杆上：两手抱着杆，脚夹着，尾巴绕过去
POLE = P(STAND, x=-46., y=-12., gnd=0, f1=1, f2=2, a1=-22., a2=-8., lx=14., l1=6., fx=50., fy=-128., fl=30., fu=30., fb=1., ff=0, fup=1, nx=46., ny=-96., nl=50., nu=50., nf=0, hr=6., tm=1, tl=30., tx=20.)
SLIDE = P(POLE, hl=-.7, ah=-25., er=28., el=-28., tm=0, tl=75., tx=-16., skw=.08, skh=.1, ey=5, mo=1)  # 往下滑：头发、耳朵、裙子、尾巴都往上飘
CLIMB = P(STAND, bk=1, hd=2, gnd=0, tf=1, y=-10., nl=40., nu=48., nb=1., nf=0, fl=40., fu=48., fb=-1., ff=0)
END = dict(floor=STAND, ladder=LADDER, pole=POLE)


def reach(u, top, low):
    """手的一圈：0~0.6 抓着横档（相对身体匀速往下），0.6~1 松开往上够。返回 (高度, 往外张开多少)。"""
    u %= 1.; return (top + (low - top) * u / .6, 0.) if u < .6 else (low + (top - low) * ease(.6, 1., u), S(np.pi * (u - .6) / .4))


def rungs(k, n, down=False, tired=False):
    """爬梯子的循环，左右手脚交替，对侧同步。往上爬背对镜头；往下爬侧过脸来看路。"""
    u = k / n; w = TAU * u; v = -u if down else u; (ny, no), (fy, fo) = reach(v + .1, -214., -152.), reach(v + .6, -210., -150.); s = -1 if down else 1; e = .6 if tired else 1.
    p = P(CLIMB, nx=-114. - 8 * no, ny=ny, fx=120. + 8 * fo, fy=fy, nf=2 if no > .5 else 0, ff=2 if fo > .5 else 0, l1=26. * (.5 + .5 * S(w * s + .6)), l2=26. * (.5 - .5 * S(w * s + .6)), a1=9 + 5 * S(w * s), a2=-9 + 5 * S(w * s),
          lean=3.2 * e * C(w * s), x=3. * C(w * s), y=-10. - 4. * e * abs(S(w)) + 4. * tired, hr=-4.5 * e * C(w * s - .5), tl=16. * e * S(w - .6), sk=3 * S(w - .5), skw=.03 * S(2 * w), ha=3.5 * e * S(w - .9), hs=.03 * S(w - .8))
    if down: p = P(p, hd=1, hr=13. + 2.5 * C(w), tl=p['tl'] - 10)
    if tired: p = P(p, hr=p['hr'] + (4 if down else 7), hy=5.)
    return p


def inch(k, n=32):
    """爬滑杆：一只手一只手往上够，再缩起腿、使劲把自己拉上去。"""
    far, near = pulse(k, 1, 10), pulse(k, 7, 16); up = ease(10, 25, k) - ease(25, 32, k) ; pull = pulse(k, 12, 28); w = TAU * k / n
    a = ease(1, 9, k) - ease(12, 28, k); b = ease(6, 14, k) - ease(14, 30, k)
    p = add(POLE, fy=-19. * a, fx=9. * far, ny=-15. * b, nx=4. * near, y=8. * a - 14. * up, sq=-.045 * a + .05 * pull, l1=20. * pull, l2=20. * pull, a1=-10. * pull, a2=-12. * pull, hr=-4. * a + 3. * pull, hy=3. * pull, er=10. * pull, el=-10. * pull, ah=-10. * pull + 8 * a, tl=14. * S(w - 1), ha=2. * S(w - 1), skw=.04 * pull)
    return P(p, ey=4 if 13 <= k < 27 else 0, mo=4 if 13 <= k < 27 else 0)


def whee(k, n=16):
    """顺着滑杆往下滑。"""
    w = TAU * k / n; return add(SLIDE, x=1.2 * S(3 * w), hl=.07 * S(2 * w), hs=.05 * S(w), ha=3. * S(w), ah=7. * S(3 * w), er=8. * S(2 * w), el=-8. * S(2 * w + 1), tl=9. * S(2 * w), skh=.05 * S(2 * w + 1), skw=.04 * S(3 * w), hr=1.6 * S(w), l1=3. * S(w), l2=-3. * S(w))


def rest_on(k, n, base):
    """停在梯子或滑杆上：呼吸，尾巴慢慢摆，垂着的脚晃一晃。"""
    w = TAU * k / n; p = add(base, sq=.008 * (1 - C(2 * w)), hy=1.2 * S(2 * w - .4), hr=1.6 * S(w), tl=7. * S(w - .6), ah=5. * S(2 * w - .8), er=3. * S(2 * w), el=-3. * S(2 * w), ha=1.2 * S(w - .8))
    return add(p, a2=7. * S(2 * w), fy=1.5 * S(2 * w)) if base is LADDER else add(p, l2=4. * S(w), a2=4. * S(w))


def torso(fs): return [next(e['m'][4:] for e in f if e['sym'] == 'torso') for f in fs]


def ride(ps, van, a, b, d, kx=1.):
    """让身体沿原版的路线走，两头对准自己的姿势。kx 缩小中途的左右偏移。"""
    n = len(ps); c = torso(van); o = []
    for k, p in enumerate(ps):
        u = ease(0, n - 1, k); q = []
        for i, s, e in ((0, a['x'], b['x'] + d[0]), (1, a['y'], b['y'] + d[1])):
            line = s + (e - s) * u; off = c[k][i] - c[0][i] - (c[-1][i] - c[0][i]) * u; q.append(line + off * (kx if i == 0 else 1.))
        o.append(P(p, x=q[0], y=q[1]))
    return o


SOFT = lambda p: {k: v for k, v in p.items() if k not in DISCRETE and k not in 'xy'}
HARD = lambda p: {k: v for k, v in p.items() if k in DISCRETE}
CROUCH = dict(sq=.11, lean=7., hr=5., hy=4., a1=6., a2=-10., er=-10., el=10., ah=-12., skw=.05, nx=-52., ny=-92., fx=58., fy=-86.)
AIR = dict(sq=-.03, lean=3., rot=7., hr=-5., hy=0., a1=34., a2=14., l1=4., l2=0., lx=0., er=12., el=-12., ah=14., tl=26., skw=.06, skh=.04, hs=-.12, hl=.94, nx=8., ny=-100., nl=46., nu=46., nb=.8, fx=116., fy=-168., fl=46., fu=46., fb=-1.)
LAND = dict(sq=.12, lean=4., rot=0., hr=4., hy=5., a1=8., a2=-10., l1=0., l2=0., lx=0., er=-12., el=12., ah=-14., tl=-6., skw=.07, skh=-.04, hs=.05, hl=1., nx=-66., ny=-104., nl=STAND['nl'], nu=50., nb=1., fx=70., fy=-92., fl=STAND['fl'], fu=STAND['fu'], fb=-1.)
OPEN = dict(nf=2, ff=2, fup=0, f1=1, f2=1, gnd=0, ey=0, mo=0, tm=0, tf=0)


def hop(van, frm, to, d):
    """跳过去：蹲下蓄力，伸手扑出去，抓住或落地。"""
    n = len(van); m = n - 1; a, b = END[frm], END[to]; ys = [q[1] for q in torso(van)]; half = max(2, m // 2 - 1); g = max(range(1, half + 1), key=lambda i: ys[i]) if frm == 'floor' else min(3, half); land = m - (5 if to == 'floor' else 4); land = max(land, g + 4)
    up = dict(fy=-200., ny=-112., nx=24.) if d[1] < 0 else {}; keys = [(g, CROUCH if frm == 'floor' else dict(sq=.07, lean=-5., hr=-4., a1=a['a1'] + 8, a2=a['a2'] - 6, ah=-8., er=-8., el=8.))]
    keys += [(max(g + 2, (g + land) // 2), {**AIR, **up})]
    keys += [(land, {**LAND} if to == 'floor' else {**SOFT(b), 'sq': .07, 'hr': b['hr'] + 5, 'ah': -10., 'er': -9., 'el': 9., 'skw': .06}), (m, SOFT(b))]
    q = play(n, keys, a); o = []
    for k, p in enumerate(q):
        h = HARD(a) if k <= g else OPEN if k < land else HARD(b); p = {**p, **h, 'flr': d[1] if k >= land else 0.}
        if to == 'floor' and k < land and k > g: p = P(p, gnd=0)
        o.append(p)
    return ride(o, van, a, b, d)


def haul(van, frm, d):
    """翻上平台：先跳过去抓住边沿，手撑着地爬上来，再站起来拍拍裙子。"""
    n = len(van); m = n - 1; a, b = END[frm], STAND; ys = [q[1] for q in torso(van)]; top = next(k for k in range(n) if ys[k] < ys[-1] + 24) if d[1] < 0 else next(k for k in range(n) if ys[k] > ys[-1] - 26); mid = max(3, top // 2)
    grab = dict(rot=6., lean=4., sq=-.02, hr=-6., nx=10., ny=-106., nl=46., nu=46., nb=.8, fx=106., fy=-186., fl=46., fu=46., fb=-1., a1=16., a2=-6., l1=0., l2=10., lx=0., tl=14., ah=8., er=8., el=-8.)
    down = dict(rot=24., lean=8., sq=.1, hr=-14., hy=2., nx=26., ny=-58., nl=48., nu=48., nb=.6, fx=92., fy=-62., fl=46., fu=46., fb=-.6, a1=-20., a2=-44., l1=0., l2=0., tl=-22., skw=.06, ah=-10., er=-10., el=10.)
    keys = [(2, dict(sq=.06, hr=2.)), (mid, grab), (top, down), (min(m - 4, top + max(3, (m - top) // 2)), dict(rot=12., lean=5., sq=.09, hr=-5., nx=-20., ny=-72., fx=72., fy=-74., a1=4., a2=-22., tl=4.)), (m - 1, dict(sq=-.02, ah=8.)), (m, SOFT(b))]
    q = play(n, keys, a); o = [{**p, **(HARD(a) if k < 2 else {**OPEN, 'gnd': 0} if k < top else {**HARD(b), 'nf': 3 if k < m - 5 else 1, 'ff': 3 if k < m - 5 else 1, 'f1': 1 if k < m - 4 else 0, 'f2': 1 if k < m - 4 else 0, 'flr': d[1]})} for k, p in enumerate(q)]
    return ride(o, van, a, b, d, .45 if d[0] == 0 else .8)


def step(van, frm, to):
    """在同一格里上、下梯子或滑杆：踮一下，手搭上去。"""
    n = len(van); m = n - 1; a, b = END[frm], END[to]; h = m // 2; mix = {k: (a[k] + b[k]) / 2 for k in SOFT(a)}; q = play(n, [(h - 2, dict(sq=.06, hr=4., ah=-8., skw=.04)), (h + 2, {**mix, 'sq': -.03, 'hr': -3., 'ah': 8., 'er': 6., 'el': -6., 'hold': ''}), (m - 1, dict(sq=.03)), (m, SOFT(b))], a)
    return ride([{**p, **HARD(a if k < h else b)} for k, p in enumerate(q)], van, a, b, (0, 0), .5)


def vault(van, frm, to, d):
    """竖着换格：转过身去，手够着上面（或松手往下），再转回来。"""
    n = len(van); m = n - 1; a, b = END[frm], END[to]; ys = [q[1] for q in torso(van)]; up = d[1] < 0; go = [k for k in range(1, n) if abs(ys[k] - ys[k - 1]) > 18]; g, e = go[0], min(go[-1] + 1, m - 2); pole = 'pole' in (frm, to)
    if pole:  # 杆子上不转身，抱着杆蹿上去或滑下去
        fly = dict(SOFT(POLE), fy=-142. if up else -138., ny=-108. if up else -104., sq=-.05, hr=-3. if up else 6., l1=12., l2=12., hl=1. if up else -.4, ah=-14. if up else -22., er=-14. if up else 22., el=14. if up else -22., tl=20. if up else 60.)
        q = play(n, [(max(1, g - 1), dict(sq=.1, hy=4., ah=-8.)), ((g + e) // 2 + 1, fly), (min(e + 1, m - 1), {**SOFT(b), 'sq': .09, 'hy': 4., 'ah': -10., 'skw': .05}), (m, SOFT(b))], a)
        o = [{**p, **(HARD(a) if k < g else {**HARD(POLE), 'f1': 1, 'f2': 1, 'ey': 0 if up else 5, 'mo': 0 if up else 1} if k < e else HARD(b)), 'flr': d[1] if k >= e else 0.} for k, p in enumerate(q)]
        return ride(o, van, a, b, d)
    t0 = max(1, g - 3) if frm == 'floor' else max(1, g - 1); hi = dict(nx=-110., ny=-216., nl=40., nu=48., nb=1., fx=116., fy=-206., fl=40., fu=48., fb=-1., sq=-.05, hr=0., lean=0., rot=0., a1=6., a2=-6., l1=0., l2=4., tl=0., tx=0., ah=10., ha=0.)
    q = play(n, [(max(1, g - 2), dict(sq=.1, hr=5., hy=4., ah=-10., skw=.05)), ((g + e) // 2 + 1, {**hi, **({} if up else dict(ny=-196., fy=-190., hs=.0, skh=.06))}), (min(e + 1, m - 1), {**SOFT(b), 'sq': .1, 'hy': 4., 'ah': -10., 'skw': .05}), (m, SOFT(b))], a); o = []
    for k, p in enumerate(q):
        back = t0 <= k < e; p = {**p, **(HARD(a) if k < t0 else {**HARD(CLIMB), 'f1': 1, 'f2': 1} if back else HARD(b)), 'flr': d[1] if k >= e else 0.}
        o.append(P(p, gnd=1, f1=0, f2=0) if back and k < g and frm == 'floor' else p)
    return ride(o, van, a, b, d)


def cross(name, fs):
    """从名字看出是哪种过渡：起点_终点_横向几格_竖向几格。"""
    frm, to, dx, dy = name.split('_'); d = (200. * int(dx), -200. * int(dy))
    if dx == '0' and dy == '0': return step(fs, frm, to)
    if to == 'floor' and (dy == '1' or name.endswith('floor_2_-1')): return haul(fs, frm, d)
    return vault(fs, frm, to, d) if dx == '0' else hop(fs, frm, to, d)


def chain(n, a, b, t):
    """两个姿势之间过渡，在第 t 帧换成 b 的朝向。"""
    q = play(n, [(max(1, t - 1), dict(sq=a['sq'] + .05, hy=a['hy'] + 2)), (n, SOFT(b))], a); return [{**p, **HARD(a if k < t else b), **({'x': a['x'] + (b['x'] - a['x']) * ease(0, n, k), 'y': a['y'] + (b['y'] - a['y']) * ease(0, n, k)})} for k, p in enumerate(q)]


def settle(n, a, b, t): return chain(n + 1, a, b, t)[1:n] + [b]


def same_as(file, anim):
    """各种心情的走法里，梯子动作和普通的一样，直接用普通的那一份。"""
    return NEW if file.startswith('anim_loco_') and 'ladder' in anim and anim.count('_') >= 3 else None


def clips():
    """{(文件, 动作名): [每帧元素]}"""
    L, F, I, R = map(kanim.load_anim, (NEW, POLES, IDLE, 'anim_loco_destructive')); o = {}
    for a, base in (('ladder', LADDER), ('pole', POLE)): o[IDLE, a + '_idle'] = [rest_on(k, 40, base) for k in range(40)]; o[IDLE, a + '_idle_pst'] = [base]
    def cycle(f, name, pre, n, pst, fn, base, t=2, last=None):
        o[f, name + '_pre'] = chain(pre, base, fn(0), t); o[f, name + '_loop'] = [fn(k) for k in range(n)]; o[f, (last or name) + '_pst'] = settle(pst, fn(0), base, pst - 3)
    cycle(NEW, 'ladder_ladder_0_1', 6, 16, 7, lambda k: rungs(k, 16), LADDER); cycle(NEW, 'ladder_ladder_0_-1', 6, 16, 7, lambda k: rungs(k, 16, True), LADDER)
    cycle(POLES, 'pole_pole_0_1', 12, 32, 13, inch, POLE); cycle(POLES, 'pole_pole_0_-1', 6, 16, 8, whee, POLE)
    for f, (u, d) in SLOW.items(): cycle(f, u, 10, 36, 11, lambda k: rungs(k, 36, False, True), LADDER, 4); cycle(f, d, 6, 36, 11, lambda k: rungs(k, 36, True, True), LADDER, 2, d.replace('climb', 'clim') if 'climb_dn' in d else None)
    for f, src in ((NEW, L), (POLES, F), ('anim_loco_destructive', R)):
        for nm, (_, fs) in src.items():
            q = nm.split('_')
            if len(q) == 4 and q[0] in END and q[1] in END and {'ladder', 'pole'} & set(q[:2]) and (f != 'anim_loco_destructive' or len(fs) != len(L[nm][1])): o[f, nm] = cross(nm, fs)
    van = {f: kanim.load_anim(f) for f in {k[0] for k in o}}; out = {}
    for (f, nm), ps in o.items():
        fs = van[f][nm][1]; assert len(fs) == len(ps), (f, nm, len(fs), len(ps)); c = torso(fs); r = []
        for i, p in enumerate(ps):
            e = fig(P(p, hl=(-1 if p['hl'] < 0 else 1) * max(.3, abs(p['hl'])))); m = next(x['m'] for x in e if x['sym'] == 'aidupe_torso')
            for x in extras(f, nm, i, len(ps), e):  # 搬着的东西跟着自己的身体走
                if any(x['sym'] == y['sym'] for y in e): continue  # 原版个别帧里同一个挂点写了两次
                r_ = x['m']; e.append(dict(x, m=(*r_[:4], r_[4] + m[4] - c[i][0], r_[5] + m[5] - c[i][1])) if x['sym'] == 'snapto_chest' else x)
            r.append(e)
        out[f, nm] = r
    return out
