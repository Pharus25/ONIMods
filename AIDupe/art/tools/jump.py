"""单独设计的动作：跳跃和掉落。

身体走的路线、手抓平台边的位置都取自原版，姿势重新摆。各种心情的走法里长度不同的，把同一套姿势按原版的节奏拉长。"""
from climb import *

LIP = 27.  # 砖块画在人物前面，砖沿比格子高一截，手要按在这么高才看得见
SHARE = (NEW, 'anim_loco_cry', 'anim_loco_happy')
WIND = dict(sq=.1, lean=9., hr=2., hy=5., a1=10., a2=-14., er=-14., el=14., ah=-14., skw=.07, skh=-.03, tl=-10., nx=-82., ny=-112., nl=34., nu=48., nb=1., fx=30., fy=-92., fl=34., fu=46., fb=-1., ha=-3.)  # 蓄力：蹲下，手往后甩
LEAP = dict(sq=-.05, lean=4., rot=5., hr=-7., hy=-2., a1=-46., a2=44., l1=-8., l2=-4., er=16., el=-16., ah=16., tl=30., skw=.1, skh=-.1, ha=16., hs=-.14, hl=.92, nx=-76., ny=-132., nl=34., nu=48., nb=1., fx=112., fy=-172., fl=44., fu=46., fb=-1.)  # 跨出去：手脚前后分开
DIVE = dict(sq=-.02, lean=0., rot=-3., hr=5., hy=1., a1=14., a2=-18., l1=-2., l2=-10., er=30., el=-30., ah=-22., tl=48., skw=.12, skh=.05, ha=4., hs=0., hl=.62, nx=-30., ny=-74., nl=44., nu=50., nb=1., fx=48., fy=-70., fl=42., fu=46., fb=-1.)  # 往下落：两手按住裙子，耳朵、头发飘起来
LANDED = dict(sq=.14, lean=8., rot=0., hr=6., hy=7., a1=14., a2=-16., l1=0., l2=0., er=-18., el=18., ah=-18., tl=-14., skw=.1, skh=-.06, ha=0., hs=.04, hl=1.04, nx=-58., ny=-98., nl=34., nu=50., nb=1., fx=66., fy=-88., fl=34., fu=46., fb=-1.)
HANG = dict(sq=-.05, lean=2., rot=-3., hr=-7., hy=0., a1=12., a2=-10., l1=-8., l2=-4., er=-8., el=8., ah=6., tl=-8., skw=0., skh=.03, ha=0., hs=0., hl=1., nl=46., nu=44., nb=.9, fl=46., fu=42., fb=.8)  # 挂在平台边上，手由 pin 决定
HEAVE = dict(sq=.06, lean=10., rot=15., hr=-9., hy=3., a1=30., a2=-24., l1=0., l2=14., er=-14., el=14., ah=-12., tl=20., skw=.06, skh=0.)  # 使劲把自己撑上去
KNEEL = dict(sq=.13, lean=10., rot=9., hr=-6., hy=4., a1=26., a2=-30., l1=0., l2=0., er=-6., el=6., ah=-8., tl=-4., skw=.08, skh=-.04, hl=1.)
UP = dict(sq=-.025, lean=-1., rot=0., hr=-3., hy=-1., er=6., el=-6., ah=10., tl=6., skw=0., skh=.02)  # 站起来时稍微拔高一点
STILL = {k: v for k, v in STAND.items() if k not in DISCRETE and k not in ('x', 'y', 'ux', 'uy', 'ua')}
AIRY = dict(f1=1, f2=1, nf=2, ff=2, gnd=0)
GRAB = dict(f1=1, f2=1, nf=3, ff=3, fup=1, gnd=0)
FIRM = dict(f1=1, f2=1, nf=1, ff=1, fup=0, gnd=1)
DONE = {k: STAND[k] for k in ('f1', 'f2', 'nf', 'ff', 'fup', 'gnd', 'ey', 'mo')}


def body(p): return mul(mul((1, 0, 0, 1, p['x'], p['y']), about(HIP, p['rot'], sx=1 + p['sq'] * .6, sy=1 - p['sq'])), about(HIP, p['lean']))


def palm(p, h, way):
    """手腕要转多少，手掌才朝 way 这个方向平贴着（度，0 是朝右，90 是朝下）。"""
    U = body(p); s, m = (SN, False) if h == 'n' else (SF, True); q = limb(p, at(U, s), at(U, (p[h + 'x'], p[h + 'y'])), p[h + 'u'], p[h + 'l'], p[h + 'b'], 0, 0., m)[0][1]['m']
    d = (way - np.degrees(np.arctan2(q[3], q[2])) + 180) % 360 - 180; return float(np.clip(-d if m else d, -80, 80))


def pin(p, w, near, far, ways=(8., 8.)):
    """手按在世界坐标里固定的地方，w 是按住的程度。左右翻过来时先把目标也翻一下。"""
    a, b, c, d, x, y = body(p); k = a * d - b * c; o = {}
    for h, q in (('n', near), ('f', far)):
        u, v = (2 * p['x'] - q[0] if p.get('mir') else q[0]) - x, q[1] - y; lx, ly = (d * u - c * v) / k, (a * v - b * u) / k; o[h + 'x'], o[h + 'y'] = p[h + 'x'] + (lx - p[h + 'x']) * w, p[h + 'y'] + (ly - p[h + 'y']) * w
    p = P(p, **o); return P(p, na=palm(p, 'n', ways[0]) * w, fa=palm(p, 'f', ways[1]) * w)


def hold_on(t, a, b, c, d): return ease(a, b, t) * (1 - ease(c, d, t))


# ---------- 每一段的设计：给出关键姿势，和按时间 t 再加的细节。t 是普通走法里的帧号 ----------
def leap(n, off, land, drop=0., walk=False):
    """往前跳，或者跳到低一格的地方。off 起跳，land 落地；落在格子边上的再往里走两小步。"""
    m = n - 1; fast = (off + land) / 2
    keys = [(off - 2, {**WIND, **FIRM}), (off, dict(**AIRY, mo=6 if drop else 1)), (fast if not drop else off + (land - off) * .45, LEAP)]
    if drop: keys += [(land - 2, {**DIVE}), (land - 3, dict(nf=1, ff=1, ey=4))]
    keys += [(land, {**LANDED, **FIRM, 'ey': 4 if drop else 0, 'mo': 8 if drop else 0, 'flr': drop}), (land + 3, dict(ey=0, mo=0))]
    keys += [((land + m) / 2 + 1, {**STILL, **UP}), (m - 1, DONE), (m, STILL)]
    def more(p, t):
        air = hold_on(t, off, off + 2, land - 2, land); p = add(p, er=9 * S(t * 1.5) * air, el=-9 * S(t * 1.5) * air)  # 耳朵像翅膀一样扇
        if walk: w = hold_on(t, land + 1, land + 3, m - 3, m); p = add(p, a1=20 * S((t - land) * .75) * w, a2=-20 * S((t - land) * .75) * w, hr=2 * S((t - land) * .75) * w)
        return p
    return sorted(keys, key=lambda q: q[0]), more


def pull(n, c, r, u, top, edge, tip=False):
    """爬上高处：蹲下跳起来，两手抓住平台边挂着，再撑上去、跪着爬两步站起来。c 蓄力，r 抓住，u 开始撑，top 上到平台。"""
    m = n - 1; reach = dict(nx=16., ny=-108., nl=40., nu=48., nb=.8, fx=122., fy=-210., fl=48., fu=46., fb=.4, sq=-.08, hr=-9., a1=16., a2=8., er=-16., el=16., ah=-16., tl=-16., skw=-.03, skh=.06, hl=1.06, lean=2.)
    keys = [(c, {**WIND, **FIRM} if not tip else dict(sq=-.05, hr=-8., er=8., el=-8., ah=8.)), (c + 1, {**GRAB, 'nf': 2, 'ff': 2, 'mo': 6} if not tip else dict(**{**GRAB, 'gnd': 1}, mo=6))]
    if r - c > 3: keys += [((c + r) / 2 + .5, reach)]
    elif not tip: keys += [((c + r) / 2, dict(nx=-8., ny=-90., nl=40., nu=48., nb=.8, fx=112., fy=-160.))]
    keys += [(r, {**HANG, 'sq': -.02} if not tip else {**HANG, 'sq': -.05, 'nl': 52., 'nu': 50., 'nb': -.9, 'fl': 52., 'fu': 50., 'fb': .9}), (r + .1, {**GRAB, 'gnd': int(tip), 'mo': 5, 'ey': 0})]
    if u - r > 4 and not tip: keys += [(u - 1, {**HANG, 'sq': .02, 'hy': 4.})]
    if tip: keys += [(u - 1, dict(sq=.1, hy=5., hr=-4., a1=8., a2=-8., er=-12., el=12., skw=.06))]
    keys += [(u, dict(ey=4, mo=4, gnd=0)), ((u + top) / 2, {**HEAVE, **(dict(rot=5., lean=3., hold='nl nu nb fl fu fb') if tip else dict(nl=46., nu=46., fl=46., fu=46., hold='nb fb'))}), (top, {**KNEEL, **{k: GRAB[k] for k in ('nf', 'ff')}, 'gnd': 1, 'fup': 0, 'flr': edge[1], 'nl': 44., 'nu': 48., 'nb': .7, 'fl': 44., 'fu': 46., 'fb': -.6}), (top + 1, dict(ey=0, mo=6)),
             (top + (m - top) * .35, {**KNEEL, 'lean': 7., 'rot': 4., 'sq': .1, 'nx': -34., 'ny': -84., 'fx': 74., 'fy': -80.}), (top + (m - top) * .4, dict(nf=1, ff=1, mo=8)), (top + (m - top) * .75, {**STILL, **UP}), (m - 1, DONE), (m, STILL)]
    pins = ((edge[0] + 6., edge[1] - LIP), (edge[0] + 58., edge[1] - LIP)) if not tip else ((-98., edge[1] - LIP), (104., edge[1] - LIP))
    def more(p, t):
        w = hold_on(t, max(r - 3, c + .5), r, top, top + (m - top) * .3); hang = hold_on(t, r, r + 3, u, u + 2) if not tip else 0.; push = hold_on(t, u, u + 2, top - 1, top + 1); step_ = hold_on(t, top, top + 2, m - 3, m)
        p = add(p, a1=16 * S(t * .8) * hang + 14 * S(t * 1.6) * push + 14 * S((t - top) * .8) * step_, a2=-16 * S(t * .8) * hang - 14 * S(t * 1.6) * push - 14 * S((t - top) * .8) * step_, tl=12 * S(t * .7) * hang, hr=1.5 * S(t * .8) * hang)
        return pin(add(p, y=-24 * hang), w, *pins, ways=(172., 8.) if tip else (8., 8.))
    return sorted(keys, key=lambda q: q[0]), more


def lower(n, turn, over, go, land, drop, away=False):
    """爬下去：走到边上转过身，趴着把脚放下去，两手挂在平台边，再松手落地。turn 转身，over 离开平台，go 松手，land 落地。"""
    m = n - 1; edge = (100., 0.)
    keys = [(turn - 1, dict(sq=.1, lean=9., hr=8., hy=5., er=-8., el=8., ah=-8., tl=-6., a1=12., a2=-14., nx=-50., ny=-90., fx=74., fy=-84., skw=.06)), (turn - 1.5, FIRM), (turn, dict(mir=1, nf=3, ff=3, fup=1, mo=5)),
            (turn + 2, dict(sq=.12, lean=14., rot=10., hr=-6., a1=22., a2=-14., nl=44., nu=46., nb=.8, fl=44., fu=44., fb=-.7)), (over, {**HEAVE, 'rot': 18., 'hr': -4., 'a1': 34., 'a2': 6.}), (over + .1, dict(gnd=0, ey=4)), (over + 5, {**HANG, 'sq': -.06}), (over + 6, dict(ey=0, mo=5)), (go - 2, {**HANG, 'sq': .03, 'hy': 4.}),
            (go, dict(mir=0, **AIRY, fup=0, mo=6))]
    if away: keys += [(go + 2, {**LEAP, 'sq': 0., 'hl': .8}), (land - 1, {**DIVE, 'hl': .8})]
    else: keys += [(go + 1, {**DIVE, 'hl': .9, 'nx': -96., 'ny': -196., 'fx': 122., 'fy': -196., 'nb': -.8, 'fb': .8}), (go + 3, dict(nf=1, ff=1, ey=4)), (land - 1, DIVE)]
    keys += [(land, {**LANDED, **FIRM, 'sq': .17, 'flr': drop, 'ey': 4, 'mo': 8}), (land + 4, dict(ey=0, mo=0)), ((land + m) / 2 + 1, {**STILL, **UP}), (m - 1, DONE), (m, STILL)]
    def more(p, t):
        hang = hold_on(t, over + 2, over + 5, go - 1, go); step_ = hold_on(t, land + 2, land + 4, m - 3, m) * (not away)
        p = add(p, a1=16 * S(t * .9) * hang + 18 * S((t - land) * .7) * step_, a2=-16 * S(t * .9) * hang - 18 * S((t - land) * .7) * step_, tl=12 * S(t * .7) * hang, hr=3 * S(t * .6) * hang)
        return pin(add(p, y=-24 * hang), hold_on(t, turn - .1, turn + 1, go - .6, go - .1), (edge[0] - 62., -LIP), (edge[0] - 14., -LIP))
    return sorted(keys, key=lambda q: q[0]), more


JUMPS = {
    'floor_floor_2_0': leap(23, 6, 15), 'floor_floor_1_-1': leap(24, 6, 16, 200.), 'floor_floor_2_-1': leap(30, 6, 15, 200., True), 'floor_floor_0_-1': leap(16, 3, 8, 200.),
    'floor_floor_1_1': pull(25, 3, 6, 9, 14, (100., -200.)), 'floor_floor_2_1': pull(39, 4, 12, 22, 28, (300., -200.)), 'floor_floor_1_2': pull(43, 5, 12, 25, 32, (100., -400.)), 'floor_floor_0_1': pull(31, 2, 3, 10, 16, (0., -200.), True),
    'floor_floor_1_-2': lower(40, 6, 10, 21, 27, 400.), 'climb_down_2_-1': lower(38, 6, 10, 21, 28, 200., True)}


def pace(base, mine):
    """别的走法里同一段的节奏：每一帧对应普通走法的第几帧（两条路线对齐，再抹平）。"""
    a, b = np.array(base), np.array(mine); n, m = len(a), len(b); d = np.hypot(*(b[:, None] - a[None]).transpose(2, 0, 1)) + 60 * abs(np.arange(m)[:, None] / (m - 1) - np.arange(n)[None] / (n - 1)); c = np.full((m, n), 1e18); c[0, 0] = 0
    for i in range(m):
        for j in range(n):
            if i or j: c[i, j] = d[i, j] + min(c[i - 1, j] if i else 1e18, c[i, j - 1] if j else 1e18, c[i - 1, j - 1] if i and j else 1e18)
    i, j, w = m - 1, n - 1, {}
    while i or j: w.setdefault(i, []).append(j); i, j = min(((i - 1, j - 1), (i - 1, j), (i, j - 1)), key=lambda q: c[q] if min(q) >= 0 else 1e19)
    w.setdefault(0, []).append(0); t = np.array([np.mean(w[k]) for k in range(m)]); s = np.convolve(np.pad(t, 2, 'edge'), (.1, .2, .4, .2, .1), 'valid'); s[0], s[-1] = 0, n - 1; return s


def bound(nm, mine):
    """暴食和破坏的走法不抓平台边，整个人蹦过去：从原版路线里量出什么时候起跳、什么时候落地。"""
    y = [q[1] for q in mine]; drop = -200. * int(nm.split('_')[-1]); go = next(k for k, v in enumerate(y) if v < y[0] - 5 or v > y[0] + 25); off = max(range(go + 1), key=lambda k: y[k]) + 1 if y[go] < y[0] else go - 1
    return leap(len(y), max(3, off), max(k for k, v in enumerate(y) if v < y[0] + drop - 12) + 1, drop)


def act(design, mine, base=None):
    """摆出一整段：姿势来自 design，路线来自 mine（原版这一段每一帧上身的位置）。给了 base 就按两条路线的对应关系拉长。"""
    keys, more = design; t = Track(keys); ts = pace(base, mine) if base else range(len(mine)); o = []
    for k, q in zip(ts, mine): p = t.at(k); o.append(more(P(p, x=q[0] - mine[0][0], y=q[1] - mine[0][1]), k))
    return o


# ---------- 掉落 ----------
TUMBLE = P(STAND, x=6., y=-34., rot=9., lean=3., hr=-6., nx=-88., ny=-222., nl=48., nu=48., nb=.8, fx=122., fy=-214., fl=48., fu=46., fb=-.8, a1=20., a2=-24., er=34., el=-34., ah=-26., tl=66., skw=.14, skh=.06, hl=-.72, ha=0., f1=1, f2=1, nf=2, ff=2, gnd=0, ey=4, mo=6)


def tumble(k, n=10):
    """一直往下掉：手乱挥，脚乱蹬，头发、耳朵、裙子都被风吹起来。"""
    w = TAU * k / n; return add(TUMBLE, x=2 * S(2 * w), rot=2.5 * S(w), hr=3 * S(w + .6), nx=12 * S(w), ny=20 * C(w), fx=12 * S(w), fy=-20 * C(w), a1=26 * S(w), a2=-26 * S(w), l1=8 * S(w) - 6, l2=-8 * S(w) - 6, er=9 * S(2 * w), el=-9 * S(2 * w + 1), ah=8 * S(2 * w), tl=9 * S(w - .8), hl=.07 * S(2 * w), hs=.06 * S(w), skw=.03 * S(2 * w), skh=.03 * S(2 * w + 1))


FLAT = P(LIE, x=LIE['x'] + GROUND[0], y=LIE['y'] + GROUND[1], tm=0, tf=0, tx=0., ty=0., ts=1., tl=-18., fup=0, nf=1, ff=2, nx=-50., ny=-96., nl=34., nu=50., nb=1., fx=72., fy=-218., fl=48., fu=48., fb=-.5, a1=4., a2=-24., ey=3, mo=4, er=-10., el=10.)
SOFTLY = lambda p: {k: v for k, v in p.items() if k not in DISCRETE}


def slip(n):
    """脚下一空：愣一下，慌忙举手，整个人往下掉。"""
    a = tumble(-1); q = play(n + 1, [(1, dict(sq=-.04, ah=18., er=18., el=-18.)), (n, SOFTLY(a))], STAND)[1:]; return [{**p, **({'ey': 1, 'mo': 6} if k < 1 else HARD(a))} for k, p in enumerate(q)]


def plop(n):
    """掉得不高：两脚着地蹲稳，晃一晃，松口气站起来。"""
    land = 4; m = n - 1; return play(n, [(land - 1, {**DIVE, 'x': 2., 'y': -14., 'hl': -.5, 'nx': -78., 'ny': -150., 'fx': 96., 'fy': -140.}), (land, dict(gnd=1, nf=1, ff=1)), (land + 1, {**LANDED, 'sq': .2, 'x': 0., 'y': 24.}), (land + 2, dict(mo=8)), (land + 5, dict(y=12., sq=.1, hr=-6.)), (land + 9, dict(hr=6., y=10., sq=.08)), (land + 10, dict(ey=0, mo=6)),
                                          (m - 6, {**STILL, **UP, 'x': 0., 'y': 0.}), (m - 5, dict(mo=8)), (m - 1, DONE), (m, {**STILL, 'x': 0., 'y': 0.})], tumble(0))


def splat(n):
    """摔得很重：啪地趴在地上，眼冒金星，过一会儿举手表示没事，撑起来坐好，甩甩头再站起来。"""
    s = n - 111; m = n - 1; a, b = 60 + s, 84 + s; flat = {k: v for k, v in FLAT.items() if k in DISCRETE}; sit = {**SITTING, 'gnd': 1, 'x': FLAT['x'] + 58., 'y': SIT['y'], 'nx': -46., 'ny': -86., 'nl': 34., 'nu': 50., 'fx': 62., 'fy': -80., 'fl': 34., 'fu': 46., 'tm': 0, 'tx': 0., 'ty': -8., 'ts': 1., 'tl': 4.}; sit = {k: v for k, v in sit.items() if k not in DISCRETE}
    keys = [(1.5, dict(rot=46., y=-20.)), (2, {**flat, 'gnd': 0}), (3, {**SOFTLY(FLAT), 'sq': .16, 'tl': 30.}), (6, dict(sq=-.05, y=FLAT['y'] - 9., tl=-30., ah=16.)), (9, dict(sq=.06, y=FLAT['y'], tl=-14., ah=-8.)), (13, dict(sq=0., tl=-18., ah=0.)), (a, dict(hold='nx ny nl nu nb fx fy hr tl er')), (a + 1, dict(ey=2, mo=5, nf=2)),
            (a + 8, dict(nx=-96., ny=-150., nl=44., nu=46., nb=.4, hr=-3., er=8.)), (a + 9, dict(ey=6)), (b - 4, dict(hold='nx ny nl nu nb', mo=8)), (b, dict(nx=-50., ny=-96., nl=34., nu=50., nb=1., hold='x y rot a1 a2 fx fy fl fu fb hr hl lx tx ty ts')), (b + 1, dict(ey=4, mo=5)), (b + 3, {**SITFLIP, 'tm': 0, 'tf': 2, 'fup': 0, 'nf': 1, 'ff': 1, 'gnd': 1, 'ey': 4, 'mo': 4}), (b + 6, {**sit, 'er': -10., 'el': 10.}),
            (b + 14, dict(hold='x y a1 a2 nx ny fx fy hl', ey=6, mo=5)), (b + 16, dict(f1=1, f2=1, skf=0, tf=0, ey=0, mo=6)), (b + 19, {**STILL, 'x': 0., 'y': 8., 'sq': .08, 'hr': 4.}), (b + 23, {**STILL, **UP, 'x': 0., 'y': 0.}), (b + 21, dict(mo=8)), (m - 1, DONE), (m, {**STILL, 'x': 0., 'y': 0.})]
    o = []
    for k, p in enumerate(play(n, sorted(keys, key=lambda q: q[0]), tumble(0))):
        lie = hold_on(k, 12, 18, b - 2, b); wave = hold_on(k, a + 6, a + 9, b - 5, b - 2); shake = hold_on(k, b + 6, b + 8, b + 13, b + 15)
        o.append(add(p, sq=.018 * (1 - C(k * TAU / 45)) * lie, tl=5 * S(k * .13) * lie, er=10 * (pulse(k, 30, 36) + pulse(k, 38, 43)) * lie, ny=16 * S(k * .75) * wave, hr=11 * S((k - b - 6) * 1.55) * shake, ah=12 * S((k - b - 6) * 1.55 - 1) * shake, el=0.))
    return o


FALLS = dict(fall_pre=slip, fall_loop=lambda n: [tumble(k, n) for k in range(n)], fall_pst=plop, fall_hard_pst=splat)


def same_as(file, anim):
    """各种心情的走法依次看普通、哭泣、开心的走法里有没有同名的段，长度也一样就共用。"""
    return SHARE if file.startswith('anim_loco_') and (anim in JUMPS or anim in FALLS) else ()


def moody(p): return {**p, 'mo': 0 if p['mo'] in (1, 5, 8) else p['mo']}  # 心情不好的走法不露出笑脸，嘴交给游戏的表情来画


def show(p):
    e = fig(P(p, hl=(-1 if p['hl'] < 0 else 1) * max(.3, abs(p['hl'])))); return [dict(x, m=mul((-1, 0, 0, 1, 2 * p['x'], 0), x['m'])) for x in e] if p.get('mir') else e


def clips():
    """{(文件, 动作名): [每帧元素]}"""
    L = kanim.load_anim(NEW); base = {nm: torso(L[nm][1]) for nm in JUMPS}; o = {(NEW, nm): act(JUMPS[nm], base[nm]) for nm in JUMPS}; o.update({(NEW, nm): f(len(L[nm][1])) for nm, f in FALLS.items()})
    for f in ('cry', 'destructive', 'binge_eat', 'happy'):
        for nm, (_, fs) in kanim.load_anim('anim_loco_' + f).items():
            if nm not in JUMPS or f == 'happy' and len(fs) == len(base[nm]): continue
            c = torso(fs); ps = act(bound(nm, c), c) if f == 'binge_eat' or f == 'destructive' and nm != 'floor_floor_0_1' else act(JUMPS[nm], c, base[nm]); o['anim_loco_' + f, nm] = ps if f == 'happy' else [moody(p) for p in ps]
    o['anim_loco_singer', 'fall_hard_pst'] = splat(len(kanim.load_anim('anim_loco_singer')['fall_hard_pst'][1]))
    return {(f, nm): [e + extras(f, nm, i, len(ps), e) for i, e in enumerate(map(show, ps))] for (f, nm), ps in o.items()}
