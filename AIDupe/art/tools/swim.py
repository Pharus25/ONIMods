"""单独设计的动作：在水里（游泳、踩水、下水、上岸、各种状态的待机、吃饭、睡觉）。

她是鲸鱼，所以靠尾巴打水往前蹿，两只手像鳍一样划。身体的位置和方向取自原版，换方向时接得上。
头发和尾巴在水里不往下垂，用 flow() 按画面里的方向摆：头发 0 是垂下、90 是飘向左边；尾巴 0 是伸向左边、-90 是朝下、90 是朝上。"""
import functools
import climb
from climb import LADDER, POLE, SOFT, torso

from moods import *

F = 'anim_loco_swim'
KEYS = [k for k in STAND if k not in DISCRETE]


# ---------- 工具 ----------
def flow(p, hair, tail): return P(p, ha=hair - damp(p['rot'] + p['lean']), tl=tail - p['rot'])


def upper(p): return mul(mul((1, 0, 0, 1, p['x'], p['y']), about(HIP, p['rot'], sx=1 + p['sq'] * .6, sy=1 - p['sq'])), about(HIP, p['lean']))


def hands(p, near=None, far=None):
    """手放在画面里固定的位置（而不是跟着身体转）。"""
    I = inverse(upper(p)); o = {}
    for s, q in (('n', near), ('f', far)):
        if q: o[s + 'x'], o[s + 'y'] = map(float, at(I, q))
    return P(p, **o)


def mixw(a, b, u, first=None):
    """两个姿势之间：数值按 u 混合，开关在 first 为真时用 a 的。"""
    f = u < .5 if first is None else first; return {**{k: v for k, v in (a if f else b).items() if k != 'pop'}, **{k: a[k] + (b[k] - a[k]) * u for k in KEYS}}


def show(p):
    """参数 -> 元素：手肘在头后面时前臂不挡脸，再加上小特效和气泡。"""
    q = {k: v for k, v in p.items() if k in STAND}; q['hl'] = (-1 if q['hl'] < 0 else 1) * max(.3, abs(q['hl'])); els = fig(q)
    i = next(j for j, e in enumerate(els) if e['sym'] == 'aidupe_head'); H = els[i]['m']; I = inverse(H); hid = [e for e in els[:i] if e['sym'] == 'aidupe_sleeve' and np.hypot(*((np.array(at(I, e['m'][4:])) - (3, -71)) / (84, 80))) < 1.02]
    if hid and not p['bk']: els = [e for e in els if not any(e is x for x in hid)]; j = next(j for j, e in enumerate(els) if e['sym'] == 'aidupe_skirt'); els[j:j] = hid
    if p.get('mir'): els = [dict(e, m=mul((-1, 0, 0, 1, 2 * p['x'], 0), e['m'])) for e in els]
    for kind, x, y, s, al, deg in p.get('pop', ()):
        if al > .03 and s > .05: x, y = at(H, (x, y)); els.insert(0, E('fx', kind, rot(deg, x, y, s), min(1., al)))
    for x, y, s, al in p.get('bb', ()): els.append(E('bubble', 0, (s, 0, 0, s, x - 16 * s, y + 16 * s), al))
    return els


def bubbles(ps, *starts, life=18, drift=(0., -70.), size=.55, tail=True):
    """一串气泡，画在她身后，不挡脸。tail 是从尾巴尖冒出来，否则从头的两边冒。drift 是一生里漂多远；整个人往前游时，气泡相对地往后落。"""
    n = len(ps)
    for i, a in enumerate(starts):
        b = min(n - 1, a + life); p = ps[a]
        if tail: x0, y0 = at(next(e['m'] for e in show(p) if e['sym'] == 'aidupe_tail'), (-70., 0.))
        else: x0, y0 = at(head_of(p), ((82., -30.), (-84., -40.), (70., -5.))[i % 3])
        for k in range(a, b):
            u = (k - a) / life; s = size * (1., .7, .85)[i % 3] * (.5 + .5 * ease(0, .3, u)); al = ease(0, .12, u) * (1 - ease(.75, 1, (k - a) / (b - a)))
            ps[k]['bb'] = ps[k].get('bb', []) + [(x0 + drift[0] * u + 5 * S(k * .5 + i), y0 + drift[1] * u, s, al)]
    return ps


def head_of(p): return mul(mul(upper(p), about(NECK, p['hr'], p['hx'], p['hy'])), HEAD0)


def paddle(c, l, near=1., far=1.):
    """两只手像鳍一样扇：c、l 从 1（伸在前面）到 -1（贴着身体）。"""
    return {**arm('n', 78 + 40 * c * near, 84 + 44 * l * near, 50., 38.), **arm('f', 76 + 42 * c * far, 86 + 46 * l * far, 46., 38.)}


# ---------- 踩水和四个方向的游法。每个函数返回第 k 帧的参数 ----------
WET = P(STAND, gnd=0, f1=1, f2=1, nf=2, ff=2, skw=.05, skh=.02)


def tread(k, n=37, dy=0.):
    """踩水：手在两边轻轻拨水，脚一前一后地蹬，尾巴慢慢扇，头发浮起来。"""
    w = TAU * k / (n - 1); b = (1 - C(w)) / 2
    p = P(WET, x=-12., y=-13. + 10 * b + dy, rot=5., hr=-4 + 2.2 * S(w), hy=1.5 * S(w - .6), **arm('n', 56 + 13 * C(w), 66 + 22 * C(w - .7), 50., 28.), **arm('f', 52 + 13 * C(w), 64 + 22 * C(w - .7), 45.3, 29.), a1=17 * S(w + .5), a2=-17 * S(w + .5), l1=5 * S(w), l2=-5 * S(w), er=6 * C(w - .5), el=-6 * C(w - .5), ah=7 * S(w - .8), skw=.06 + .04 * S(w), skh=.03 * S(w - .7), hl=.9 + .03 * S(w - .4), hs=.04 * S(w - .8))
    return flow(p, 5. + 3 * S(w - .7), -10 + 15 * S(w - .5))


def glide(k, n=24):
    """往前游：尾巴上下打水，身子跟着起伏，两手往前一伸再划到身边，借力滑出去。"""
    w = TAU * k / n; c, l = C(w - .15), C(w - .75); push = max(0., S(w))
    p = P(WET, x=-52. + 5 * S(w - .5), y=-65. - 6 * S(w), rot=47. + 5 * S(w - .9), hr=-31. - 5 * S(w - .9) + 2.5 * S(w), hy=-2 * push, sq=-.03 * push + .015, **paddle(c - .5, l - .6, .8), a1=6 + 13 * S(w - 1.5), a2=2 + 13 * S(w - 1.8), f1=3, f2=3, er=-10 + 9 * S(w - 1.2), el=-4 - 9 * S(w - 1.2), ah=-20 + 9 * S(w - 1.4), skw=-.02 + .04 * S(w - 1.), hl=.96 + .04 * S(w - 1.2), hs=.06 * S(w - 1.5))
    return flow(p, 60. + 7 * S(w - 1.3), 2 + 27 * S(w - .6))


def doggy(k, n=24):
    """贴着水面：脸露在外面，两只手在下巴底下轮流扒水，像小狗一样。"""
    w = TAU * (k - 19) / n
    p = P(WET, x=-50., y=-64. - 2.5 * C(2 * w), rot=43. + 2 * S(2 * w), hr=-36. + 3 * S(w), hy=-3. + 1.5 * S(2 * w), nl=34., nu=46., nb=1., fl=34., fu=45., fb=-1., nf=3, ff=3, a1=8 + 17 * S(w), a2=4 - 17 * S(w), f1=3, f2=3, er=6 + 6 * S(2 * w), el=-6 - 6 * S(2 * w), ah=8 * S(2 * w - .8), skw=-.01, hl=.95)
    p = hands(p, (46. + 36 * C(w + np.pi), -152. - 20 * S(w + np.pi)), (92. + 36 * C(w), -146. - 20 * S(w))); return flow(p, 64. + 4 * S(2 * w - 1), -4 + 20 * S(2 * w - .6))


def rise(k, n=24):
    """往上游：两手往上伸，再往两边一扇，蹬腿，尾巴在下面甩。"""
    w = TAU * k / n; c, l = C(w - .15), C(w - .75); push = max(0., S(w))
    p = P(WET, x=3. + 4 * S(w), y=-10. - 6 * S(w), rot=0. + 2 * S(w - .8), hr=-5. - 3 * push, hy=2 * c, sq=-.045 * push + .02, **paddle(c, l), a1=9 + 11 * S(w - 1.2), a2=-9 - 11 * S(w - 1.2), l1=7 * C(w), l2=7 * C(w), er=-14 + 12 * S(w - 1.1), el=14 - 12 * S(w - 1.1), ah=-14 + 12 * S(w - 1.2), skw=-.04 + .07 * S(w - 2.2), skh=.05 - .04 * S(w - 2.2), hl=1.05 + .05 * S(w - 1.4), hs=.03 * S(w - 1.4))
    return flow(p, 3 + 3 * S(w - 1.4), -52 + 24 * S(w - .8))


def dive(k, n=24):
    """往下潜：头朝下，头发和尾巴都往上飘。"""
    w = TAU * k / n; c, l = C(w - .15), C(w - .75); push = max(0., S(w))
    p = P(WET, x=16. - 4 * S(w), y=-66. + 6 * S(w), rot=170. + 3 * S(w - .8), hr=-10. - 3 * S(w), sq=-.04 * push + .02, **paddle(c, l), a1=7 + 10 * S(w - 1.2), a2=-7 - 10 * S(w - 1.2), f1=3, f2=3, er=-14 + 12 * S(w - 1.1), el=14 - 12 * S(w - 1.1), ah=-14 + 12 * S(w - 1.2), skw=-.06 + .03 * S(w - 2.2), skh=.03, hl=.95 + .05 * S(w - 1.4))
    return flow(p, 176. + 4 * S(w - 1.4), 82 + 24 * S(w - .8))


def slant(k, n, down, path):
    """斜着游：和往前游一样，只是身体对着斜的方向。一圈正好游到斜对面的格子，路线照原版。"""
    w = TAU * k / n; g = glide(k, n); a, h, r0 = (138., -36., 134.) if down else (44., -33., 40.); dx, dy = path[k][0] - path[0][0], path[k][1] - path[0][1]; x0, y0 = (-24., -153.) if down else (-6., -118.)
    p = P(g, x=x0 + dx, y=y0 + dy, rot=a + 4 * S(w - .9), hr=h - 4 * S(w - .9) + 2.5 * S(w)); return flow(p, r0 + 7 * S(w - 1.3), (50 if down else -26) + 27 * S(w - .6))


# ---------- 换方向 ----------
def turn(a, b, n=12):
    """从一种游法换到另一种：先收手蜷腿，尾巴用力一甩，再朝新方向伸展开。"""
    o = []; far = abs(b['rot'] - a['rot']) / 170
    for k in range(n):
        u = ease(1, n - 1, k); g = pulse(k, 0, n - 1); q = mixw(a, b, u); tuck = paddle(-.35, -.7); w = .85 * g
        q = {**q, **{s: q[s] + (tuck[s] - q[s]) * w for s in tuck}}; o.append(add(q, sq=(.05 + .03 * far) * g, l1=13 * g, l2=13 * g, a1=-12 * g, a2=14 * g, tl=(20 + 22 * far) * S(TAU * u) * g ** .5, er=-10 * g, el=10 * g, ah=-9 * S(TAU * u) * g, hs=.05 * S(TAU * u) * g))
        if g > .5: o[-1].update(f1=2, f2=2)
    return o


def pathof(fs, a, b, d=(0., 0.), kx=1.):
    """身体沿原版的路线走，两头对准自己的姿势。返回每一帧的 (x, y)。"""
    return [(p['x'], p['y']) for p in climb.ride([{} for _ in fs], fs, a, b, d, kx)]


T0 = tread(0); STATE = {'treading': T0, 'horizontal': glide(0), 'shallow': doggy(0), 'up': rise(0), 'down': dive(0)}
WAY = {'swim_1_0': 'horizontal', 'shallow_swim_1_0': 'shallow', 'swim_0_1': 'up', 'swim_0_-1': 'down', 'swim_1_1': 'up_diagonal', 'swim_1_-1': 'down_diagonal'}


# ---------- 下水、上岸 ----------
BALL = dict(sq=.09, lean=8., hr=4., hy=5., a1=-34., a2=-26., l1=30., l2=30., nx=-22., ny=-74., nl=36., nu=48., nb=1., fx=48., fy=-72., fl=36., fu=46., fb=-1., er=18., el=-18., ah=14., skw=.02, skh=-.12)  # 抱着膝盖缩成一团
CHEER = dict(sq=-.05, lean=2., rot=3., hr=-7., hy=-2., a1=24., a2=-26., l1=8., l2=8., nx=-92., ny=-214., nl=46., nu=48., nb=-.8, fx=124., fy=-212., fl=46., fu=46., fb=.8, er=18., el=-18., ah=16., skw=.09, skh=-.04)  # 跳起来，两手举高
SINK = dict(sq=0., lean=0., rot=-3., hr=5., hy=1., a1=10., a2=-12., l1=4., l2=4., nx=-96., ny=-178., nl=40., nu=48., nb=-.7, fx=120., fy=-174., fl=40., fu=46., fb=.7, er=26., el=-26., ah=-8., skw=.1, skh=.02)  # 沉下去时手、耳朵、裙子都往上飘
PUSH = dict(sq=-.04, rot=0., lean=0., hr=-6., hy=-1., a1=12., a2=-14., l1=0., l2=0., nx=-56., ny=-94., nl=34., nu=50., nb=1., fx=68., fy=-88., fl=34., fu=46., fb=-1., er=-14., el=14., ah=-14., skw=-.03, skh=.05)  # 往上一划


def key(p, hair, tail): return {'ha': hair - damp(p.get('rot', 0.) + p.get('lean', 0.)), 'tl': tail - p.get('rot', 0.), **p}


def tracked(n, keys, start):
    """play()，但是关键姿势按帧排好序，开关和数值分开写也行。"""
    keep = {k: v for k, v in start.items() if k in STAND}; return play(n, sorted(keys, key=lambda q: q[0]), keep)


def on(path, ps): return [P(p, x=x, y=y) for p, (x, y) in zip(ps, path)]


def plunge(fs, a, d, e, b, off=None, apex=None):
    """扑通跳下水：跳起来，抱成一团砸进水里（第 e 帧），沉到底（第 b 帧），再浮上来踩水。"""
    n = len(fs); m = n - 1; keys = []; floor = off is not None
    if floor: keys += [(off - 2, dict(sq=.12, lean=9., hr=3., hy=5., nx=-84., ny=-114., nl=34., nu=48., fx=32., fy=-92., fl=34., er=-14., el=14., ah=-14., skw=.07, tl=-10.)), (off, dict(gnd=0, f1=1, f2=1, nf=2, ff=2, ey=STAR, mo=6)), (apex, key(CHEER, 0., 25.))]
    keys += [(max(1, e - 1), {**key(BALL, 0., 30.), 'hl': .8}), (max(1, e - 4), dict(gnd=0, f1=2, f2=2, nf=0, ff=0, fup=1, tm=0, bk=0, hd=0, tf=0, ey=4, mo=7)), (e + 2, dict(hold=' '.join(BALL)))]
    keys += [((e + b) / 2 + 1, {**key(SINK, 0., 40.), 'hl': -.62}), (e + 3, dict(nf=2, ff=2, fup=0, f1=1, f2=1)), (b, {**key(SINK, 0., 20.), 'hl': .75, 'hy': 3.}), (b + 1, dict(ey=1, mo=8)), ((b + m) / 2 + .5, {**key(PUSH, 2., -45.), 'hl': 1.04}), ((b + m) / 2 + 1, dict(ey=5, mo=1)), (m - 1, dict(ey=0, mo=0)), (m, SOFT(T0))]
    ps = on(pathof(fs, a, T0, d), tracked(n, keys, a)); r = range(b - 4, min(m - 4, b + 4), 3); return bubbles(ps, *r, life=14, drift=(6., -80.), size=.8, tail=False)


def wade(fs, a, b, d=(0., 0.), t=5):
    """在浅的地方下水、上岸：往下一蹲，再漂起来（或者站稳）。"""
    n = len(fs); m = n - 1; wet = b is not STAND; mid = mixw(a, b, .5); o = tracked(n, [(t, {**{k: mid[k] for k in KEYS if k not in 'xy'}, 'sq': .1, 'lean': 5., 'hr': 3., 'hy': 5., 'er': -12., 'el': 12., 'ah': -12., 'skw': .1, 'nx': -78., 'ny': -112., 'nl': 28., 'fx': 82., 'fy': -104., 'fl': 28.}), (m, SOFT(b))], a)
    sw = t if wet else t + 1; hard = lambda p: {k: v for k, v in p.items() if k in DISCRETE}; return [{**p, **hard(a if k < sw else b)} for k, p in enumerate(on(pathof(fs, a, b, d), o))]


def beach(fs):
    """游到岸边：最后一划冲上去，两脚着地，晃一下站稳。"""
    n = len(fs); m = n - 1; a = STATE['horizontal']; keys = [(6, {**key(CHEER, 24., 10.), 'rot': 22., 'hr': -16., 'nx': -84., 'ny': -160., 'fx': 116., 'fy': -150., 'hl': .95}), (12, dict(rot=8., lean=6., hr=-4., a1=-20., a2=18., l1=4., l2=4.)), (13, dict(gnd=1, nf=1, ff=1, mo=1, ey=5)), (15, dict(sq=.12, lean=7., rot=0., hr=5., hy=6., a1=10., a2=-12., l1=0., l2=0., nx=-64., ny=-104., nl=30., nu=50., nb=1., fx=70., fy=-92., fl=30., fu=46., fb=-1., er=-14., el=14., ah=-14., tl=-10., ha=0., hs=.04, hl=1., skw=.08, skh=-.04)), (m - 2, dict(f1=0, f2=0, ey=0, mo=0)), (m, SOFT(STAND))]
    return on(pathof(fs, a, STAND, (200., 0.)), tracked(n, keys, a))


def ashore(fs, d, c, r, u, top):
    """爬上比水面高的岸：扒住岸边，撑上去，跪着爬两步站起来。和平地上爬高处是同一套动作。"""
    import jump
    keys, more = jump.pull(len(fs), c, r, u, top, (100., d[1])); t = Track([(q, {k: v for k, v in w.items() if k not in ('gnd',)} if q < top else w) for q, w in keys], {k: v for k, v in T0.items() if k in STAND}); return [more(P(t.at(k), x=x, y=y), k) for k, (x, y) in enumerate(pathof(fs, T0, STAND, d))]


def grab(fs, b, d, go):
    """从水里抓住梯子或滑杆：沉一下，尾巴一甩蹿起来，抓住。"""
    n = len(fs); m = n - 1; up = d[1] < 0; ladder = b is LADDER; back = {k: v for k, v in climb.CLIMB.items() if k in DISCRETE}; hi = dict(nx=-110., ny=-212., nl=40., nu=48., nb=1., fx=116., fy=-204., fl=40., fu=48., fb=-1.) if ladder else {k: POLE[k] for k in ('nx', 'ny', 'nl', 'nu', 'nb', 'fx', 'fy', 'fl', 'fu', 'fb')}
    keys = [(max(2, go - 2), dict(sq=.1, rot=4., hr=5., hy=5., a1=-8., a2=8., l1=12., l2=12., nx=-88., ny=-120., fx=98., fy=-114., tl=30., er=-12., el=12., ah=-12., hl=.7)), (go + 1, {**hi, 'sq': -.06, 'rot': 0., 'lean': 0., 'hr': -6. if not ladder else 0., 'a1': 8., 'a2': -8., 'l1': 0., 'l2': 0., 'tl': -40., 'ha': 0., 'hl': 1.05 if not ladder else .95, 'er': -12., 'el': 12., 'ah': 12.}), (m - 2, {**SOFT(b), 'sq': .07, 'hy': 3., 'er': -8., 'el': 8.}), (m, SOFT(b))]
    q = on(pathof(fs, T0, b, d, .6), tracked(n, keys, T0)); hard = {k: v for k, v in b.items() if k in DISCRETE}; o = []
    for k, p in enumerate(q): o.append(p if k < go else {**p, **(back if ladder and k < m - 3 else hard), 'f1': 1, 'f2': hard['f2']})
    return o


# ---------- 泡在水里待着 ----------
def afloat(k, n, p, beats=1, amp=1.):
    """手已经摆好的姿势，加上踩水的腿、尾巴和漂起来的头发。第 0 帧的脚步和踩水的第 0 帧一样。"""
    w = TAU * k / n * beats; b = (1 - C(w)) / 2; p = {**WET, **p}
    return flow(add(p, y=9 * b * amp, a1=17 * S(w + .5), a2=-17 * S(w + .5), l1=5 * S(w), l2=-5 * S(w), hl=.03 * S(w - .4), hs=.04 * S(w - .8), skh=.03 * S(w - .7)), 5. + 3 * S(w - .7), -10 + 15 * S(w - .5))


FLOATY = dict(x=-12., y=-13., rot=5., hl=.9)


def cold(k, n=36):
    """抱着胳膊、卷着尾巴发抖，只有两只脚在蹬。"""
    w = TAU * k / 12; v = TAU * k / n; p = afloat(k, n, {**FLOATY, **HUG, **CURL, 'sq': .05, 'lean': 4., 'hr': 2., 'hy': 5., 'er': -16., 'el': 16., 'ey': TEARY, 'mo': TEETH}); p.update(tl=-34. + 4 * S(v)); p['ey'] = 4 if 20 <= k < 28 else TEARY
    return add(p, x=1.5 * S(3 * w), hr=.9 * S(3 * w + 1), ny=1.2 * S(3 * w), fy=-1.2 * S(3 * w), ah=6 * S(2 * w), er=3 * S(2 * w), el=-3 * S(2 * w))


def hot(k, n=33):
    """泡在水里还是热：蔫蔫地漂着，一只手扇风。"""
    w = TAU * k / n; fan = S(4 * w); p = afloat(k, n, {**FLOATY, **arm('n', 30, 22, 50., 26.), 'sq': .04, 'lean': 6., 'hr': 3., 'hy': 5., 'er': -14., 'el': 14., 'ey': 6, 'mo': 6, 'nf': 1, 'ff': 3, 'fup': 1, 'fx': 112. + 9 * fan, 'fy': -180., 'fl': 42., 'fu': 44., 'fb': 1., 'fa': 16 * fan})
    return add(P(p, mo=6 if S(2 * w) < .3 else 5), hr=2 * S(w), hy=2 * S(2 * w))


def sick(k, n=34):
    """捂着肚子，跟着水流晃来晃去。"""
    w = TAU * k / n; p = afloat(k, n, {**FLOATY, **BELLY, 'sq': .03, 'lean': -2., 'hr': -4., 'hy': 3., 'ey': 6, 'mo': WAVY, 'er': -14., 'el': 14.}); return add(p, rot=5 * S(w), x=3 * S(w), hr=5 * S(w - .6), er=3 * S(w), el=-3 * S(w))


def queasy(k, n=63):
    """一阵恶心：鼓着腮帮子憋住，咽下去，喘口气，吐一串泡泡。"""
    p = sick(k * 2 % 126 / 126 * 34 * 2 % 34); u = ease(4, 14, k) * (1 - ease(44, 58, k)); g = pulse(k, 36, 48); w = TAU * k / 9; p = add(p, sq=.06 * u - .05 * g, hr=6 * u - 9 * g, hy=4 * u, x=1.2 * S(w) * u, er=-6 * u + 18 * g, el=6 * u - 18 * g, ny=-3 * u, fy=-3 * u, tl=16 * g - 6 * u, ah=5 * S(w) * u)
    if 8 <= k < 47: p.update(ey=4, mo=7 if k < 40 else 4)
    elif 47 <= k < 57: p.update(ey=6, mo=6)
    return p


def into(n, b): return [add(mixw(T0, b, ease(0, n, k + 1), k < n // 2), sq=.05 * pulse(k, -1, n), hy=3 * pulse(k, -1, n), ah=-7 * pulse(k, -1, n)) if k else dict(T0) for k in range(n)]
def out_of(n, a): return [add(mixw(a, T0, ease(0, n - 1, k), k < (n + 1) // 2), sq=.045 * pulse(k, 0, n - 1), er=-6 * pulse(k, 0, n - 1), el=6 * pulse(k, 0, n - 1), ah=7 * pulse(k, 0, n - 1)) for k in range(n)]


# ---------- 在水里吃饭 ----------
MEAL = {**FLOATY, **NIBBLE, 'food': 1, 'ey': 5, 'mo': 7}


def munch(k, n=37):
    """漂着捧着小口吃：一圈咬两口，其余时间鼓着腮帮子嚼。"""
    a, b = pulse(k, 9, 21), pulse(k, 25, 36); bite = a + b; w = TAU * k / n; up = abs(S(3 * w)) * (1 - bite); p = afloat(k, n, MEAL)
    p = add(p, dy=-13. * bite, ny=-8. * bite, fy=-8. * bite, nb=-.45 * bite, fb=.45 * bite, hr=3.5 * bite + 1.6 * S(w), hy=5. * bite - 1.5 * up, sq=.012 * up, ah=5 * S(2 * w), er=4 * up, el=-4 * up); m = 6 if 11 <= k < 15 or 27 <= k < 31 else (7, 2)[k // 3 % 2] if not 15 <= k < 18 else 7; return P(p, mo=m, ey=1 if m == 6 else 5)


def eat():
    """吃之前先眯眼笑着点点头，吃完双手合十。腿和尾巴一直在踩水。"""
    n = 37; a, z = munch(0), dict(T0); base = [tread(k) for k in range(n)]; move = {k for k in KEYS if k not in ('x', 'y', 'a1', 'a2', 'l1', 'l2', 'tl', 'ha', 'hl', 'hs', 'skh', 'rot')}
    def over(keys, start):
        o = []
        for p, q in zip(base, tracked(n, keys, start)): o.append({**p, **{k: v for k, v in q.items() if k in move or k in DISCRETE}})
        return o
    grip = {k: a[k] for k in move}; carry = {**T0, 'food': 1, 'dx': -50., 'dy': -136., 'ds': .7}
    pre = over([(2, dict(hold='nx ny fx fy dx dy ds')), (4, dict(fup=1, nf=1, ff=1)), (11, {**{k: v for k, v in GRIP.items()}, 'hr': 0.}), (12, dict(ey=5, mo=8)), (17, dict(hr=9., hy=4., ah=-9.)), (21, dict(hr=0., hy=0., ah=0., hold='dy ny fy nb fb sq')), (22, dict(ey=1, mo=6)), (27, dict(hr=-8., hy=-3., dy=-130., ny=-136., fy=-134., er=10., el=-10.)), (31, dict(hr=6., hy=6., dy=-146., ny=-148., fy=-146., nb=.55, fb=-.55, sq=.05)), (32, dict(ey=5, mo=7)), (n - 1, grip)], carry)
    pst = over([(1, dict(food=0, nf=3, ff=3, mo=7)), (6, dict(mo=8, ey=2, nx=4., ny=-130., nl=34., nu=44., nb=1., na=-60., fx=20., fy=-128., fl=34., fu=44., fb=-1., fa=-60.)), (12, dict(hr=9., hy=4.)), (17, dict(hr=0., hy=0., hold='nx ny nl nu nb na fx fy fl fu fb fa')), (20, dict(ey=5, mo=YUM, nf=1, ff=1)), (26, dict(fup=0, nf=2, ff=2)), (n - 4, dict(ey=0, mo=0)), (n - 1, {k: T0[k] for k in move})], {k: v for k, v in a.items() if k in STAND})
    return dict(working_pre=pre, working_loop=[munch(k) for k in range(n)], working_pst=pst)


# ---------- 在水里睡觉 ----------
NAP = P(STAND, x=-8., y=-6., rot=-9., gnd=0, a1=-42., a2=-34., f1=3, f2=3, skf=1, hr=15., hl=.8, ey=2, mo=8, **HOLD)


def nap(k, n=56):
    """抱着尾巴漂着睡：慢慢地一浮一沉，鼻涕泡一大一小。"""
    w = TAU * k / n; brt = ease(4, 22, k) * (1 - ease(26, 48, k)); o = ease(24, 46, k) - ease(50, 56, k); tw = pulse(k, 30, 35) - .6 * pulse(k, 34, 39)
    p = add(NAP, y=5 * (1 - C(w)), rot=4 * S(w), hr=-3 * S(w - .5) - 1.6 * brt, sq=.03 * brt, a1=4 * S(w - .8), a2=4 * S(w - 1.2), er=9 * tw - 4, el=4., ah=4 * S(w - .8), ny=-2 * brt, fy=-2 * brt, hs=.05 * S(w - .6), skh=.03 * S(w)); p['tl'] += 2.5 * S(w); p['bub'] = .25 + .75 * o; p['mo'] = 3 if 24 <= k < 52 else 8
    p['ha'] = 8. + 5 * S(w - .8) - damp(p['rot'] + p['lean']); return p


NAPS = {k: v for k, v in NAP.items() if k not in DISCRETE}; NAPD = {k: v for k, v in NAP.items() if k in DISCRETE}


def wake(n, kind):
    """睡到一半被吵醒：light 抬手挡光，cold 抱着胳膊发抖，afraid 害怕地左右看；然后抱起尾巴接着睡。"""
    s = nap(0); pose_ = {'light': {**FLOATY, **arm('n', 40, 40, 50., 28.), 'fx': 104., 'fy': -226., 'fl': 48., 'fu': 48., 'fb': 1., 'ff': 3, 'fa': 20., 'fup': 1, 'hr': 8., 'hy': 3., 'ey': 4, 'mo': 4}, 'cold': {**FLOATY, **HUG, 'sq': .05, 'lean': 4., 'hr': 2., 'hy': 5., 'er': -16., 'el': 16., 'ey': TEARY, 'mo': TEETH}, 'afraid': {**FLOATY, **CHEST, 'sq': .04, 'hy': 4., 'er': 14., 'el': -14., 'ey': 1, 'mo': WAVY}}[kind]
    o = []
    for k in range(n):
        v = TAU * k / (36 if kind != 'light' else 37); q = afloat(k, 36 if kind != 'light' else 37, pose_); amp = ease(12, 20, k) * (1 - ease(n - 20, n - 13, k))
        if kind == 'light': q = add(q, hr=3 * S(k * .22), fy=2 * S(k * .3), ah=5 * S(k * .2)); q['ey'] = 4 if k < 70 else 6; q['mo'] = 4 if k < 70 else 5
        elif kind == 'cold': q = add(q, x=1.6 * amp * S(k * 2.5), hr=1.2 * amp * S(k * 2.2), ny=1.4 * amp * S(k * 2.3), fy=1.4 * amp * S(k * 2.3 + 1), ah=6 * amp * S(k * 1.9)); q['ey'] = 4 if k % 41 < 12 else TEARY
        else: look_ = ease(20, 27, k) - 2 * ease(48, 56, k) + 2 * ease(78, 86, k) - ease(104, 112, k); q = add(q, hr=-9 * look_, hx=-5 * look_, x=.9 * amp * S(k * 2.4)); q['ey'] = 2 if k % 41 in (12, 13, 14) else 1 if k % 60 < 40 else TEARY
        a, b = n - 20, n - 6; u = ease(4, 15, k) * (1 - ease(a, b, k)); p = mixw(s, q, u)
        if kind == 'light': c = pulse(k, 4, 15) + pulse(k, a, b); p = add(p, fx=34 * c, fy=10 * c)  # 手从脸旁边绕，不划过眼睛
        if k < 9 or k > n - 12: p.update(ey=6 if 3 <= k < 9 or n - 12 < k < n - 6 else 2, mo=5 if k >= 3 and k < n - 6 else 8)
        p['bub'] = .25 * (1 - ease(0, 3, k)) + .25 * ease(n - 5, n - 1, k); o.append(p)
    return o


def stir(n):
    """听到动静：耳朵抖一抖，睁一只眼瞄一下，换个姿势又睡着了。"""
    return tracked(n, [(3, dict(ey=1, mo=5, er=16., bub=0., hr=6.)), (6, dict(er=-8., sq=.03)), (9, dict(er=12.)), (13, dict(er=0., sq=0.)), (18, dict(ey=6)), (24, dict(hold='hr rot')), (32, dict(hr=19., rot=-13., ey=4, mo=4, sq=.04)), (38, dict(hold='sq hr rot')), (n - 10, dict(ey=2, mo=8)), (n - 4, dict(bub=.25)), (n - 1, {k: nap(0)[k] for k in KEYS})], nap(0))


def doze(n):
    """打个哈欠，迷迷糊糊地抱起尾巴，蜷起来。"""
    y = {**T0, **YAWN, 'fup': 1}; s = nap(0); o = []
    for k in range(n): p = mixw(T0, y, ease(1, 6, k), k < 3) if k < 9 else mixw(y, s, ease(8, n - 1, k), k < 13); p['bub'] = .25 * ease(n - 4, n - 1, k); o.append(p)
    return o


def rouse(n):
    """醒了：松开尾巴，使劲伸个懒腰，接着踩水。"""
    s = nap(0); up = afloat(0, 37, {**FLOATY, 'nx': -100., 'ny': -218., 'nl': 50., 'nu': 50., 'nb': 1., 'fx': 128., 'fy': -216., 'fl': 50., 'fu': 50., 'fb': -1., 'fup': 1, 'sq': -.05, 'hr': -6., 'er': 12., 'el': -12., 'ey': 4, 'mo': 6}); o = []
    for k in range(n):
        p = mixw(s, up, ease(3, 13, k), k < 7) if k < 19 else mixw(up, T0, ease(20, n - 1, k), k < 25); p['bub'] = .25 * (1 - ease(0, 3, k))
        if k < 9: p.update(ey=2 if k < 3 else 6, mo=8 if k < 3 else 5)
        elif 21 <= k < 28: p.update(ey=5, mo=1)
        o.append(p)
    return o


def tube_down():
    import tube; return tube.ride_down(0)


def poses():
    """{(文件, 动作名): [每帧参数]}"""
    van = {k: v[1] for k, v in kanim.load_anim(F).items()}; o = {}; s = dict(STATE)
    for nm, down in (('swim_swim_1_1_loop', False), ('swim_swim_1_-1_loop', True)): n = len(van[nm]); o[F, nm] = [slant(k, n, down, torso(van[nm])) for k in range(n)]; s[WAY[nm[5:-5]]] = o[F, nm][0]
    o[F, 'treading_loop'] = [tread(k) for k in range(37)]; o[F, 'shallow_treading_loop'] = [tread(k, dy=100.) for k in range(37)]; o[F, 'shallow_swim_1_0_loop'] = [doggy(k) for k in range(24)]
    for nm, f in (('1_0', glide), ('0_1', rise), ('0_-1', dive)): o[F, f'swim_swim_{nm}_loop'] = [f(k) for k in range(24)]
    for nm, dr, *st in (('1_0', (-76., -24.), 3, 9), ('0_1', (4., 60.), 3, 9), ('0_-1', (6., -90.), 3, 9), ('1_1', (0., -34.), 4, 12, 19), ('1_-1', (0., -50.), 4, 12, 19)): bubbles(o[F, f'swim_swim_{nm}_loop'], *st, life=13, drift=dr, size=.7)
    for nm in van:
        if '_trans_' in nm: a, b = nm.split('_trans_'); o[F, nm] = turn(s[a], s[WAY[b]], len(van[nm]))
    g = lambda nm, fn, *a: o.update({(F, nm): fn(van[nm], *a)}); ST = STAND
    g('floor_swim_1_-1', plunge, ST, (200., 200.), 24, 33, 12, 18); g('floor_swim_1_-2', plunge, ST, (200., 400.), 24, 33, 12, 18); g('ladder_swim_0_1', plunge, LADDER, (0., 200.), 3, 12); g('ladder_swim_0_0', plunge, LADDER, (0., 0.), 3, 9); g('pole_swim_0_-1', plunge, POLE, (0., 200.), 4, 9); g('tube_swim_0_-1', plunge, tube_down(), (0., 200.), 6, 13)
    for nm in ('floor_swim_0_1',): g(nm, wade, ST, T0)
    for nm in ('swim_floor_0_1', 'swim_floor_0_0'): g(nm, wade, T0, ST)
    g('floor_swim_1_0', wade, ST, s['horizontal']); g('floor_shallow_swim_1_0', wade, ST, s['shallow']); g('pole_swim_0_0', wade, POLE, T0)
    o[F, 'swim_floor_1_0'] = beach(van['swim_floor_1_0']); g('swim_floor_1_1', ashore, (200., -200.), 4, 8, 11, 17); g('swim_floor_1_2', ashore, (200., -400.), 5, 12, 25, 32)
    g('swim_ladder_0_0', grab, LADDER, (0., 0.), 7); g('swim_ladder_0_1', grab, LADDER, (0., -200.), 7); g('swim_pole_0_0', grab, POLE, (0., 0.), 6); g('swim_pole_0_1', grab, POLE, (0., -200.), 10)
    for nm, f, n, a, b in (('cold', cold, 36, 9, 9), ('hot', hot, 33, 6, 12), ('sick', sick, 34, 9, 14)): I_ = f'anim_idle_{nm}_swim'; o[I_, 'idle_default'] = [f(k, n) for k in range(n)]; o[I_, 'idle_pre'] = into(a, f(0, n)); o[I_, 'idle_pst'] = out_of(b, f(0, n))
    o['anim_idle_sick_swim', 'idle_emote'] = bubbles([queasy(k) for k in range(63)], 47, 49, life=11, drift=(10., -60.), size=.7, tail=False)
    o.update({('anim_eat_swim', k): v for k, v in eat().items()}); Z = 'anim_sleep_swim'
    o[Z, 'working_pre'] = doze(19); o[Z, 'working_loop'] = [nap(k) for k in range(56)]; o[Z, 'working_pst'] = rouse(36); o[Z, 'interrupt'] = wake(129, 'light'); o[Z, 'interrupt_cold'] = wake(136, 'cold'); o[Z, 'interrupt_afraid'] = wake(136, 'afraid'); o[Z, 'interrupt_light'] = stir(57); return o


def finish(o):
    """参数 -> 元素，加上原版的挂点。搬着的东西跟着自己的身体走，狗刨的水花跟着手走。"""
    van = {f: kanim.load_anim(f) for f in {k[0] for k in o}}; out = {}; sym = lambda e, s: next(x['m'] for x in e if x['sym'] == s)
    for (f, nm), ps in o.items():
        fs = van[f][nm][1]; assert len(fs) == len(ps), (f, nm, len(fs), len(ps)); r = []
        for i, p in enumerate(ps):
            e = show(p); m = sym(e, 'aidupe_torso'); c = sym(fs[i], 'torso')
            for x in extras(f, nm, i, len(ps), e):
                if any(x['sym'] == y['sym'] for y in e): continue
                a = x['m']
                if x['sym'] == 'snapto_chest': x = dict(x, m=(*a[:4], a[4] + m[4] - c[4], a[5] + m[5] - c[5]))
                if x['sym'] == 'splash_freestyle_fx': x = dict(x, m=(*a[:4], a[4] + 34, a[5] + 14))
                e.append(x)
            r.append(e)
        out[f, nm] = r
    return out


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    return finish(poses())


def preview(D, bg=(205, 222, 238, 255), follow=True):
    """快速看姿势，不画挂点：python swim.py 图.png "loco_swim.*_loop" ...；加 --stay 时镜头不跟着走，并画出格子。"""
    import fnmatch, sys
    from render import draw
    from PIL import Image, ImageDraw
    d = HandDupe(); stay = '--stay' in sys.argv; J = [(k, v) for k, v in D.items() if any(fnmatch.fnmatch(k[0][5:] + '.' + k[1], q) for q in sys.argv[2:])]; N = 12; W = 176; s = Image.new('RGB', (N * W, len(J) * W))
    for y, ((f, nm), r) in enumerate(J):
        H = [at(upper(p), (5, -130)) for p in r]; X, Y = [q[0] for q in H], [q[1] for q in H]; c = min(.46, W / (max(max(X) - min(X), max(Y) - min(Y)) + 330)) if stay else .46
        for x in range(N):
            i = round(x * (len(r) - 1) / (N - 1)); hx, hy = ((min(X) + max(X)) / 2, (min(Y) + max(Y)) / 2) if stay else H[i]; ox, oy = W / 2 - hx * c, W / 2 - hy * c; q = draw(show(r[i]), d, size=(W, W), origin=(ox, oy), scale=c, bg=bg); t = ImageDraw.Draw(q)
            if stay: [t.line((ox + (g * 200 - 100) * c, 0, ox + (g * 200 - 100) * c, W), fill=(150, 170, 190)) for g in range(-4, 6)]; [t.line((0, oy + g * 200 * c, W, oy + g * 200 * c), fill=(150, 170, 190)) for g in range(-5, 5)]
            t.text((3, 2), (nm + ' ' if x == 0 else '') + str(i), fill=(200, 0, 0)); s.paste(q.convert('RGB'), (x * W, y * W))
    s.save(sys.argv[1])


if __name__ == '__main__': preview(poses())
