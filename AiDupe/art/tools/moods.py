"""单独设计的动作：各种状态的待机，以及各种心情的走和跑。

走和跑都从定稿的 motion.walk、motion.run 变化出来：脚步的节奏不变，换手臂、身体和表情。待机的开始、结束由 enter()、leave() 从站姿过渡。
除了 fig() 的参数，这里多了几个：t1、t2 两条腿的角度，h1、h2 抬高多少，s1、s2 胯上的位置（鞋底自动贴地），pop 是小特效 [(种类, x, y, 大小, 透明度, 角度)]，坐标以头为准。"""
import functools
import kanim, motion
from daily import *
from motion import leg

SWEAT, TEAR, PUFF, NOTE, ANGER, HEART = range(6)
FIERCE, STAR, TEARY, DIZZY = 7, 8, 9, 10  # 眼睛
SCREAM, TEETH, WAVY, YUM, WHISTLE = 9, 10, 11, 12, 13  # 嘴
S0 = P(STAND, t1=14., t2=-4., h1=0., h2=0., s1=-25., s2=19., air=0.)
L1, L2 = 'anim_loco_', 'floor_floor_1_0_'


# ---------- 摆姿势 ----------
def arm(side, up, low, u=None, l=None):
    """手臂：上臂、前臂离开竖直线的角度，正数朝身体外侧，0 是垂下。返回手的位置和手肘的弯向。"""
    s, (sx, sy), u0, l0 = (-1, SN, 50., 19.6) if side == 'n' else (1, SF, 45.3, 22.1); u, l = u or u0, l or l0; r = np.radians
    e = np.array([s * np.sin(r(up)) * u, np.cos(r(up)) * u]); h = e + [s * np.sin(r(low)) * l, np.cos(r(low)) * l]; return {side + 'x': float(sx + h[0]), side + 'y': float(sy + h[1]), side + 'u': u, side + 'l': l, side + 'b': float(np.sign(h[0] * e[1] - h[1] * e[0]) or 1.)}


def hang(lean, near=0., far=0., bend=8.):
    """身体前倾时手臂照样竖直垂着；near、far 是前后晃的角度，正数往前。"""
    return {**arm('n', 10 - lean - near, 4 - lean - near - bend, 50., 24.), **arm('f', 6 + lean + far, 4 + lean + far + bend, 45.3, 26.)}


def inverse(m):
    a, b, c, d, x, y = m; k = a * d - b * c; return (d / k, -b / k, -c / k, a / k, (c * y - d * x) / k, (b * x - a * y) / k)


def body(p):
    q = {k: v for k, v in p.items() if k not in ('t1', 't2', 'h1', 'h2', 's1', 's2', 'pop', 'air')}; els = fig(P(q, gnd=0)); lg = [e for e in els if e['sym'] == 'aidupe_leg']; H = next(e['m'] for e in els if e['sym'] == 'aidupe_head')
    for e, a in zip(lg, '12'): fr, m = leg(p['s' + a] + p['x'], -63 + p['y'], p['t' + a], p['f' + a], p['h' + a] + p['air']); e.update(frame=fr, m=tuple(map(float, m)))
    i = next(j for j, e in enumerate(els) if e['sym'] == 'aidupe_head'); I = inverse(H); hid = [e for e in els[:i] if e['sym'] == 'aidupe_sleeve' and np.hypot(*((np.array(at(I, e['m'][4:])) - (3, -71)) / (84, 80))) < 1.02]  # 手肘在头后面：前臂不挡脸
    if hid: els = [e for e in els if not any(e is x for x in hid)]; j = next(j for j, e in enumerate(els) if e['sym'] == 'aidupe_skirt'); els[j:j] = hid
    for kind, x, y, s, al, deg in p.get('pop', ()):
        if al > .03 and s > .05: x, y = at(H, (x, y)); els.insert(0, E('fx', kind, rot(deg, x, y, s), min(1., al)))
    return els


NUM = [k for k in S0 if k not in DISCRETE]


def mix(a, b, u, first):
    """两个姿势之间：数值按 u 混合，表情、手形之类的开关用 a 还是 b 由 first 决定。"""
    return {**{k: v for k, v in (a if first else b).items() if k != 'pop'}, **{k: a[k] + (b[k] - a[k]) * u for k in NUM}}


def enter(n, b, t=None, dip=1.):
    """从站姿到 b 的 n 帧。"""
    t = n // 2 if t is None else t; return [add(mix(S0, b, ease(0, n, k), k < t), sq=.045 * dip * pulse(k, 0, n), hy=3 * dip * pulse(k, 0, n), ah=-7 * dip * pulse(k, 0, n)) for k in range(n)]


def leave(n, a, t=None, dip=1.):
    """从 a 回到站姿的 n 帧。"""
    t = (n + 1) // 2 if t is None else t; return [add(mix(a, S0, ease(0, n - 1, k), k < t), sq=.045 * dip * pulse(k, 0, n - 1), er=-5 * dip * pulse(k, 0, n - 1), el=5 * dip * pulse(k, 0, n - 1), ah=6 * dip * pulse(k, 0, n - 1)) for k in range(n)]


def fall_(k, n, a, b, x, y, dx, dy, s=1., deg=0.):
    """一个小特效的一生：第 a 到 b 帧从 (x, y) 移动 (dx, dy)，淡入淡出。"""
    u = ((k - a) % n) / (b - a)
    if u >= 1: return None
    return (x + dx * u, y + dy * u, s * (.6 + .4 * ease(0, .25, u)), ease(0, .15, u) * (1 - ease(.7, 1, u)), deg)


def fxs(*q): return [(k, *f) for k, f in q if f]


# 常用的手势
CLASP = dict(nx=2., ny=-88., nl=34., nu=44., nb=1., nf=1, fx=26., fy=-86., fl=34., fu=42., fb=-1., ff=1, fup=1)  # 双手叠在围裙前
HIPS = dict(nx=-34., ny=-94., nl=38., nu=46., nb=1., nf=0, fx=44., fy=-92., fl=38., fu=44., fb=-1., ff=0)
HUG = dict(nx=38., ny=-116., nl=42., nu=40., nb=1., nf=3, na=28., fx=-16., fy=-122., fl=44., fu=42., fb=-1., ff=3, fa=28., fup=1)  # 抱着胳膊
BELLY = dict(nx=8., ny=-98., nl=36., nu=42., nb=1., nf=1, fx=32., fy=-106., fl=36., fu=40., fb=-1., ff=1, fup=1)
CHEST = dict(nx=-2., ny=-130., nl=36., nu=36., nb=1., nf=1, fx=28., fy=-132., fl=36., fu=36., fb=-1., ff=1, fup=1)
FISTS = dict(nx=-40., ny=-142., nl=32., nu=36., nb=-1., nf=0, fx=68., fy=-140., fl=32., fu=36., fb=1., ff=0, fup=1)  # 两只小拳头举在胸口两边
TEMPLES = dict(nx=-82., ny=-212., nl=46., nu=48., nb=-1., nf=1, fx=108., fy=-210., fl=46., fu=46., fb=1., ff=1, fup=1)  # 按着太阳穴
PRESS = dict(nx=-2., ny=-74., nl=38., nu=50., nb=1., nf=3, fx=22., fy=-72., fl=38., fu=48., fb=-1., ff=3, fup=1)  # 捂着裙子
HANDS = ('nx', 'ny', 'nl', 'nu', 'nb', 'na', 'fx', 'fy', 'fl', 'fu', 'fb', 'fa')


def wag(p, w, tail=7., ear=2., hair=1.2, late=.7):
    """尾巴、耳朵、头发跟着 w 轻轻晃。"""
    return add(p, tl=tail * S(w - late), er=ear * S(w), el=-ear * S(w), ah=ear * 1.6 * S(w - .9), ha=hair * S(w - .5), hs=-.02 * S(w - .6), sk=tail * .1 * S(w - .3))


# ---------- 待机：每个函数返回第 k 帧的参数，n 帧一圈 ----------
def healthy(k, n):
    """双手叠在围裙前，左右轻轻晃，偶尔踮一下脚眯眼笑。"""
    w = TAU * k / n; tip = pulse(k / n, .52, .8); br = (1 - C(3 * w)) / 2
    p = wag(P(S0, **CLASP, mo=1), 2 * w, 9., 2.); return P(add(p, x=2.4 * S(w), lean=1.8 * S(w), hr=3.2 * S(w - .5) - 2 * tip, y=1.4 * br - 5 * tip, sq=.014 * br - .012 * tip, er=9 * tip, el=-9 * tip, sk=2.5 * S(w - .5), t1=-4., h1=0.), ey=5 if .57 < k / n < .76 else 0, f1=1 if tip > .3 else 0, f2=1 if tip > .3 else 0)


def happy(k, n):
    """小拳头举在胸前，开心地一蹦一蹦。"""
    w = TAU * k / n * 2; hop = abs(S(w / 2)) ** 1.2; land = max(0., C(w)) ** 6
    p = P(S0, **FISTS, ey=5, mo=1 if hop < .6 else 6); return wag(add(p, y=-13 * hop + 4 * land, air=10 * hop, sq=.05 * land - .02 * hop, hr=4 * S(w / 2), ny=-5 * hop, fy=-5 * hop, skw=.05 * land, skh=.04 * hop, er=12 * hop, el=-12 * hop, h1=4 * hop, f1=0), w, 12.)


def cold(k, n, m=16, teeth=False):
    """抱着胳膊缩成一团发抖，尾巴卷到身前，哈出一口白气。"""
    w = TAU * k / m; sh = S(3 * w); v = TAU * k / n
    p = P(S0, **HUG, y=9., sq=.06, lean=5., hr=3., hy=5., ey=9, mo=TEETH if teeth else WAVY, f1=1, f2=1, t1=2., t2=6., er=-16., el=16., tm=1, tl=-34., tx=-14., ty=6., ts=.84, tf=1, hl=.93)
    p = add(p, x=1.5 * sh, hr=.9 * S(3 * w + 1) + 1.2 * S(v), ny=1.2 * sh, fy=-1.2 * sh, ah=6 * S(2 * w), er=3 * S(2 * w), el=-3 * S(2 * w), tl=3 * S(v), sq=.01 * S(2 * v)); p['ey'] = 4 if teeth or k % 48 in range(28, 36) else TEARY
    if n > 20: p['pop'] = fxs((PUFF, fall_(k, n, 8, 34, 26, -4, 44, -16, .95)))
    return p


def hot(k, n, fever=False):
    """热得直不起腰，一只手给自己扇风，汗珠往下滑。发烧时改成扶着额头。"""
    w = TAU * k / n; fan = S(6 * w); L = 9.
    p = P(S0, y=5., sq=.04, lean=L, hr=2., hy=5., ey=6, mo=6, f1=1, f2=1, t1=10., t2=-2., er=-14., el=14., tl=-10., **hang(L)); p = P(p, nf=1, ff=3, fup=1)
    br = S(2 * w)
    if fever: p = P(p, fx=106., fy=-220., fl=48., fu=48., fb=1., ff=1); p = add(p, hr=4 + 3.5 * S(w), x=2.5 * S(w), fy=1.5 * br)
    else: p = P(p, fx=112. + 9 * fan, fy=-182., fl=42., fu=44., fb=1., fa=16 * fan); p = add(p, hr=1.5 * S(w), ha=1.6 * abs(fan))
    p = wag(add(p, sq=.02 * br, hy=2.2 * br, ny=1.5 * br), w, 5., 3.); p['pop'] = fxs((SWEAT, fall_(k, n, 0, n * .55, -52, -78, -2, 44, .9)), (SWEAT, fall_(k, n, n // 2, n * 1.02, 74, -66, 2, 38, .75))); p['mo'] = 6 if br < .3 else 5; return p


def slouch(k, n):
    """垂头丧气，手臂和耳朵都耷拉着，叹一口气。"""
    w = TAU * k / n; L = 11.; sw = 4 * S(w); p = P(S0, y=5., sq=.05, lean=L, hr=5., hy=7., ey=6, mo=4, er=-20., el=20., ah=-14., tl=-14., t1=8., t2=2., f1=1, f2=1, **hang(L, sw, sw)); return wag(add(p, sq=.018 * S(w), hy=2 * S(w - .4), y=.8 * S(w)), w, 5., 2.)


def sick(k, n):
    """捂着肚子左右晃，难受得直冒汗。"""
    w = TAU * k / n; p = P(S0, **BELLY, y=4., sq=.03, lean=-2., hr=-3., hy=3., ey=6, mo=WAVY, er=-14., el=14., t1=20., t2=-12., f1=1, f2=1, tl=-8.)
    p = wag(add(p, lean=3 * S(w), x=3 * S(w), hr=4 * S(w - .5), y=1.6 * C(2 * w), ny=2 * S(w), fy=2 * S(w)), w, 6., 3.); p['pop'] = fxs((SWEAT, fall_(k, n, 4, 26, 70, -72, 3, 36, .8))); return p


def queasy(k, n):
    """一阵恶心涌上来：鼓起腮帮子憋住，咽下去，再喘口气。"""
    p = sick(0, 34); a, b = ease(4, 14, k), ease(44, 58, k); u = a * (1 - b); w = TAU * k / 9; gulp = pulse(k, 36, 48); p = add(p, y=9 * u - 6 * gulp, sq=.06 * u - .05 * gulp, hr=6 * u - 9 * gulp, hy=4 * u, x=1.2 * S(w) * u, er=-6 * u + 18 * gulp, el=6 * u - 18 * gulp, ny=-3 * u, fy=-3 * u, tl=16 * gulp - 6 * u, ah=5 * S(w) * u)
    if 8 <= k < 47: p.update(ey=4, mo=7 if k < 40 else 4)
    elif 47 <= k < 57: p.update(ey=6, mo=6)
    p['pop'] = fxs((SWEAT, fall_(k, n, 10, 32, 72, -70, 3, 38, .85)), (SWEAT, fall_(k, n, 20, 42, -54, -78, -3, 40, .7)), (PUFF, fall_(k, n, 46, 61, 28, -4, 34, -10, .7))); return p


def spores(k, n):
    """头晕，一只手扶着额角，身子慢慢打晃。"""
    w = TAU * k / n; p = P(S0, y=3., sq=.03, lean=4., hr=5., hy=4., ey=6, mo=4, er=-14., el=14., t1=18., t2=-8., f1=1, f2=1, tl=-8., **hang(4., 3 * S(w), 0)); p = P(p, fx=108., fy=-218., fl=48., fu=48., fb=1., ff=1, fup=1)
    return wag(add(p, lean=4 * S(w), hr=5 * S(w - .7), x=3 * S(w), y=1.4 * C(2 * w), hy=1.5 * C(w)), w, 7., 3.)


def ache(k, n, itchy=False):
    """按着太阳穴使劲闭眼，头一抽一抽地疼。过敏时揉着两边，脸皱成一团。"""
    w = TAU * k / n; th = max(0., S(4 * w)) ** 2; p = P(S0, **TEMPLES, y=5., sq=.05, lean=2., hr=0., hy=4., ey=4, mo=WAVY if itchy else TEETH, t1=4., t2=6., f1=1, f2=1, er=-10., el=10., tl=-6.)
    if itchy: q = 4 * w; p = add(p, nx=4 * S(q), ny=4 * C(q) - 4, fx=-4 * S(q), fy=4 * C(q) - 4, hr=3 * S(2 * w)); p['pop'] = fxs((TEAR, fall_(k, n, 0, 14, -44, -14, -8, 26, .8)), (TEAR, fall_(k, n, 14, 28, 52, -10, 8, 24, .8)))
    else: p = add(p, sq=.03 * th, hy=3 * th, nx=4 * th, fx=-4 * th, x=.9 * S(8 * w), hr=2.4 * S(w))
    return wag(p, 2 * w, 8., 4.)


def deep(k, n):
    """深呼吸：吸气时踮脚挺胸、手抬到胸前，再长长地呼出来，手往下按。第 0 帧是呼完的样子。"""
    i = ease(4, 30, k) * (1 - ease(50, 66, k)); o = pulse(k, 50, 96); w = TAU * k / n
    lo, hi = P(S0, nx=-44., ny=-96., nl=28., nb=1., fx=58., fy=-92., fl=28., fb=-1., nf=3, ff=3, sq=.04, y=4., hy=4., hr=3.), P(S0, nx=-14., ny=-138., nl=36., nu=36., nb=1., fx=40., fy=-138., fl=36., fu=36., fb=-1., nf=3, ff=3, sq=-.045, y=-6., hr=-6., hy=-2.)
    p = mix(lo, hi, i, True); p = add(p, er=14 * i - 6 * o, el=-14 * i + 6 * o, ah=-8 * i + 8 * o, skw=.03 * o, tl=12 * i - 6 * o + 5 * S(2 * w), t2=2 * i); up = i > .5
    p.update(fup=1, f1=int(up), f2=int(up), ey=2 if 10 < k < 88 else 0, mo=8 if k < 50 else WHISTLE if k < 92 else 8); p['pop'] = fxs((PUFF, fall_(k, n, 54, 78, 24, -4, 50, 2, 1.1)), (PUFF, fall_(k, n, 66, 90, 24, -4, 42, -8, .8))); return p


def shallow(k, n):
    """手捂着胸口小口小口地喘，不安地看看两边。"""
    w = TAU * k / n; q = 9 * w; side = ease(48, 56, k) - ease(100, 109, k); p = P(S0, **CHEST, sq=.01, y=1., hy=2., ey=1, mo=WHISTLE, t1=6., t2=0.)
    if k % 56 in (30, 31, 32): p['ey'] = 2
    p = add(p, hr=-4 + 8 * side, hx=-3 + 6 * side, sq=.02 * S(q), hy=1.6 * S(q), ny=2 * S(q), fy=2 * S(q), er=5 * S(q) + 6, el=-5 * S(q) - 6, ah=4 * S(q), tl=6 * S(3 * w)); p['mo'] = WHISTLE if S(q) > 0 else 6; return p


def bladder(k, n):
    """夹着腿捂着裙子小步乱跺，中间一阵急得直跳。"""
    w = TAU * k / 14; b = pulse(k, 40, 88); st = S(w); p = P(S0, **PRESS, y=5., sq=.04, lean=6., hr=1., hy=4., ey=TEARY, mo=TEETH, t1=-8., t2=14., s1=-19., s2=14., f1=1, f2=1, er=-10., el=10., tl=-10.)
    p = add(p, h1=(4 + 7 * b) * max(0., st), h2=(4 + 7 * b) * max(0., -st), x=1.8 * st, y=-(1 + 3 * b) * abs(st), lean=3 * b, hr=2 * st + 2 * b, sq=.03 * b, hy=2 * b, tl=(6 + 10 * b) * S(w - .8), er=3 * S(2 * w), el=-3 * S(2 * w), ah=5 * S(2 * w - 1), sk=2 * st)
    if 48 <= k < 82: p.update(ey=4, mo=SCREAM if k % 14 < 8 else TEETH)
    p['pop'] = fxs((SWEAT, fall_(k, n, 2, 28, 72, -76, 4, 42, .9)), (SWEAT, fall_(k, n, 44, 66, -54, -80, -4, 42, .8)), (SWEAT, fall_(k, n, 80, 106, 72, -76, 4, 42, .9))); return p


def fastfeet(k, n):
    """脚停不下来：原地小碎步，越踩越快，停下来得意地蹦一下。"""
    f = 8; w = TAU * k / f; go = ease(0, 6, k) * (1 - ease(74, 80, k)); st = S(w) * go; hop = pulse(k, 82, 98); p = P(S0, **FISTS, ey=1, mo=1, f1=0, f2=0); a = 13 * S(w) * go
    p = add(p, y=-3 * abs(st) - 16 * hop, air=13 * hop, h1=17 * max(0., st), h2=17 * max(0., -st), t1=-10 * max(0., st), t2=-10 * max(0., -st), lean=4 * go, ny=a * .7, fy=-a * .7, nx=a * .5, fx=a * .5, hr=2 * st - 3 * hop, hy=1.5 * abs(st), tl=9 * S(TAU * k / 26) + 14 * hop, er=5 * S(2 * w) * go + 16 * hop, el=-5 * S(2 * w) * go - 16 * hop, ah=7 * S(2 * w) * go, ha=1.5 * st, sq=.05 * pulse(k, 76, 84) + .05 * pulse(k, 96, 103), skw=.03 * abs(st))
    p.update(f1=2 if st > .4 else 0, f2=2 if st < -.4 else 0, ey=5 if k >= 78 or 34 <= k < 50 else 1, mo=1 if k < 78 else 6 if hop > .3 else 1); return p


def animal(k, n):
    """弯腰伸手摸摸看不见的小动物，然后捧着脸冒爱心。"""
    w = TAU * k / n; pet = ease(2, 12, k) * (1 - ease(50, 62, k)); aw = ease(52, 66, k) * (1 - ease(100, 114, k)); st = S(TAU * k / 14); base = P(S0, **CLASP, mo=1, ey=0)
    a = P(base, y=8., lean=14., hr=2., hy=3., sq=.04, fx=104., fy=-96., fl=40., fu=46., fb=-1., nx=30., ny=-88.); b = P(base, nx=-68., ny=-180., nl=42., nu=40., nb=-1., fx=94., fy=-180., fl=42., fu=40., fb=1., y=-2.)
    p = mix(base, a, pet, True); p = mix(p, {**b, **{q: p[q] for q in ('lean', 'y', 'sq')}} if pet > .5 else b, aw, True); p = wag(add(p, fx=9 * st * pet, fy=2 * abs(st) * pet, hr=5 * S(TAU * k / 28) * aw, x=2 * S(TAU * k / 28) * aw, y=-3 * abs(S(TAU * k / 14)) * aw), 4 * w, 9., 3.)
    p.update(fup=1, nf=1, ff=1 if pet < .3 else 3, f1=0, f2=0, ey=STAR if 56 < k < 110 else 5 if 14 < k < 50 else 0, mo=6 if 60 < k < 104 and k % 28 < 16 else 1)
    p['pop'] = fxs(*[(HEART, fall_(k, n, a_, a_ + 30, x, -96, d, -52, .85, 8 * s)) for a_, x, d, s in ((62, -40, -10, -1), (72, 50, 10, 1), (82, 4, 0, 0))]) if 60 < k else []; return p


def banshee(k, n, whole=False):
    """捂着耳朵的人都躲不开：深吸一口气，攥着拳头闭眼大喊。whole 是整段都在喊。"""
    u = 1. if whole else ease(3, 9, k) * (1 - ease(n - 9, n - 2, k)); w = TAU * k / 5; v = TAU * k / n; q = P(S0, **{**hang(-6.)}, nf=0, ff=0); q = P(q, **arm('n', 34, 20), **arm('f', 30, 24)); p = mix(S0, q, u, True)
    p = add(p, lean=-5 * u, hr=-7 * u, hy=-3 * u, sq=-.03 * u, y=-2 * u, x=.9 * S(w * 2) * u, er=16 * u + 4 * S(w) * u, el=-16 * u - 4 * S(w) * u, ah=12 * u + 6 * S(w) * u, tl=20 * u + 5 * S(w) * u, hs=-.08 * u, ha=3 * u + 1.2 * S(w) * u, skw=.05 * u, nx=-2 * S(w) * u, fx=2 * S(w) * u)
    if whole: p = add(p, x=5 * S(v), lean=2.5 * S(v), hr=3 * S(v - .4))
    p.update(nf=0 if u > .3 else 1, ff=0 if u > .3 else 1, t1=14. + 6 * u, t2=-4. - 6 * u, ey=4, mo=SCREAM if u > .5 else 4); return p


def binge(k, n):
    """馋得直搓手，咽口水。"""
    w = TAU * k / n; r = S(4 * w); p = P(S0, nx=2., ny=-126., nl=36., nu=38., nb=1., nf=3, na=-30., fx=22., fy=-124., fl=36., fu=38., fb=-1., ff=3, fa=-30., fup=1, y=3., sq=.03, lean=7., hr=1., hy=3., ey=STAR, mo=YUM, t1=16., t2=-10., f1=1, f2=1)
    p = wag(add(p, ny=4 * r, fy=-4 * r, hr=3 * S(w), x=2 * S(w), sq=.012 * abs(r)), 2 * w, 13., 4.); p['pop'] = fxs((TEAR, fall_(k, n, 6, 30, 14, 4, 0, 26, .7))); return p


def buff(k, n):
    """举起小胳膊秀肌肉：左右各来一下，鼓着脸使劲。"""
    w = TAU * k / n; q = 2 * w; flex = max(0., -C(2 * q)) ; s = S(w);
    p = P(S0, nx=-86., ny=-190. - 12 * flex, nl=40., nu=46., nb=-1., nf=0, fx=112., fy=-186. - 12 * flex, fl=40., fu=44., fb=1., ff=0, fup=1, ey=5, mo=1, t1=20., t2=-12.); p = add(p, nx=14 * flex, fx=-14 * flex, y=4 * flex, sq=.035 * flex, lean=4 * s, hr=5 * s, x=3 * s, hy=2 * flex, skw=.03 * flex)
    p = wag(p, 2 * w, 11., 4.); p.update(ey=4 if flex > .55 else 5, mo=7 if flex > .55 else 1); return p


def coaster(k, n):
    """手枕在脑后，翘着脚吹口哨，尾巴打拍子。"""
    w = TAU * k / n; q = 3 * w; b = S(q); p = P(S0, nx=-82., ny=-226., nl=48., nu=50., nb=-1., nf=1, fx=108., fy=-224., fl=48., fu=48., fb=1., ff=1, fup=0, lean=-5., hr=-4., ey=2, mo=WHISTLE, t1=8., t2=-26., f2=2, h2=5 + 4 * max(0., b))
    p = wag(add(p, hr=3.5 * S(q / 3 * 1) + 1.5 * b, y=.9 * C(2 * q), x=1.5 * S(w), sq=.01 * C(2 * q)), q, 11., 3.); p['pop'] = fxs(*[(NOTE, fall_(k, n, a, a + 40, 84, -34, 30, -78 + d, 1.1, t)) for a, d, t in ((4, 0, -8), (34, 16, 8), (64, -8, 0))]); p['mo'] = WHISTLE if k % 15 < 11 else 8; return p


def distracted(k, n):
    """手指点着下巴，仰头想事情想得出神，换一边歪头，忽然又忘了。"""
    side = ease(68, 78, k) - ease(108, 119, k); w = TAU * k / n; p = P(S0, fx=54., fy=-143., fl=34., fu=36., fb=1., ff=5, fa=-14., fup=1, hr=-6., hy=-1., ey=1, mo=5, nx=10., ny=-104., nl=38., nu=42., nf=1)
    p = wag(add(p, hr=13 * side + 1.2 * S(3 * w), hx=3 * side, lean=-1.5 + 3 * side, fy=1.5 * S(3 * w), y=1. * S(3 * w), t2=-4 * side, er=9 * pulse(k, 66, 80), el=-9 * pulse(k, 98, 112)), 2 * w, 8., 1.5); p['ey'] = 2 if k in (30, 31, 32, 70, 71, 72, 104, 105, 106) else 6 if 40 < k < 66 else 1; p['mo'] = 8 if 40 < k < 66 else WHISTLE if 78 < k < 100 else 5; return p


def foodie(k, n):
    """想着好吃的，舔着嘴唇揉肚子。"""
    w = TAU * k / n; q = 3 * w; p = P(S0, **BELLY, hr=-3., ey=5, mo=YUM, t1=8., t2=-2.); return wag(add(p, nx=9 * C(q) - 4, ny=6 * S(q), fx=3 * S(w), fy=2 * C(w), hr=4 * S(w), x=2 * S(w), lean=1.5 * S(w), y=.8 * S(q), sq=.01 * S(q)), 2 * w, 13., 3.)


def keener(k, n):
    """叉着腰，精神十足地点两下头，再踮脚张望。"""
    w = TAU * k / n; nod = pulse(k, 70, 84) + pulse(k, 84, 98); tip = pulse(k, 18, 58); p = P(S0, **HIPS, ey=1, mo=1, t1=18., t2=-10.)
    p = wag(add(p, hr=-2 + 9 * nod + 4 * S(TAU * (k - 18) / 40) * tip, hy=4 * nod - 2 * tip, y=-6 * tip + 2 * nod, sq=-.015 * tip + .02 * nod, er=10 * tip, el=-10 * tip, ah=10 * tip - 8 * nod), 3 * w, 10., 2.); p.update(f1=int(tip > .3), f2=int(tip > .3), ey=5 if 70 <= k < 98 else 2 if k in (8, 9, 10, 60, 61, 62) else 1); return p


def loner(k, n):
    """一只手抓着另一只胳膊，低头用脚尖在地上画圈。"""
    w = TAU * k / n; q = 4 * w; p = P(S0, nx=38., ny=-102., nl=38., nu=44., nb=1., nf=1, fup=0, hr=5., hy=4., hx=-2., ey=0, mo=0, er=-9., el=9., t1=6., t2=-16., s2=22., f2=1, tm=1, tl=-26., tx=-14., ty=6., ts=.84, tf=1)
    p = add(p, t2=8 * S(q), h2=2 + 2 * C(q), hr=2 * S(w), x=1.6 * S(w), sq=.008 * S(3 * w), hy=1.2 * S(3 * w), ah=3 * S(3 * w), tl=4 * S(2 * w), er=2 * S(3 * w), el=-2 * S(3 * w), ha=1. * S(w)); return p


def mole(k, n):
    """两只小手像鼹鼠一样往前刨。"""
    w = TAU * k / n; q = 3 * w; p = P(S0, y=7., sq=.05, lean=9., hr=-3., hy=3., nf=2, ff=2, fup=1, nl=38., nu=42., fl=36., fu=40., nb=1., fb=-1., nx=56. + 20 * C(q), ny=-104. - 16 * S(q), fx=80. - 18 * C(q), fy=-106. + 16 * S(q), ey=5, mo=1, t1=20., t2=-14., f1=1, f2=1)
    return wag(add(p, x=1.8 * C(q), hr=2.4 * S(q), y=1.4 * C(2 * q), na=20 * S(q), fa=-20 * S(q)), q, 14., 4.)


def singer(k, n):
    """蹲下吸足气，站起来深情地唱一句，手跟着抬起来，最后收回来。"""
    q = play(n, [(4, dict(sq=.05)), (11, dict(y=16., sq=.1, hr=8., hy=6., er=-12., el=12., **{a: CHEST[a] for a in ('nx', 'ny', 'nl', 'nu', 'nb', 'fx', 'fy', 'fl', 'fu', 'fb')})), (13, dict(ey=2, mo=8)), (20, dict(y=-5., sq=-.04, hr=-3., hy=0.)), (21, dict(mo=6)), (30, dict(hold='nx ny nl nu nb', fx=112., fy=-196., fl=44., fu=44., fb=1., hr=-6., er=10., el=-10., lean=-3.)), (31, dict(mo=SCREAM)), (52, dict(hold='nx ny nl nu nb fx fy fl fu fb', hr=-6., lean=-3., er=10., el=-10., y=-3.)), (56, dict(mo=1)), (66, {**{a: STAND[a] for a in HANDS}, 'hr': 4., 'y': 2., 'lean': 0., 'er': 0., 'el': 0.}), (68, dict(ey=0, mo=0)), (n - 1, dict(hr=0., y=0., sq=0., hy=0.))], S0)[k]
    v = pulse(k, 30, 54); q.update(fup=int(8 < k < 62), ff=2 if 24 < k < 58 else 1, f1=int(17 < k < 56), f2=int(17 < k < 56)); q = add(q, fx=5 * S(k * .5) * v, hr=2.5 * S(k * .5) * v, tl=10 * S(TAU * k / 35.5)); q['pop'] = fxs(*[(NOTE, fall_(k, n, a, a + 28, 84, -40, 34, -74 + d, 1.1, t)) for a, d, t in ((24, 0, -8), (34, 20, 8), (42, -8, 0))]) if k > 22 else []; return q


def frail(k, n):
    """体弱：有气无力地站着，勉强笑笑，中间咳两声。"""
    w = TAU * k / n; c = pulse(k, 30, 37) + pulse(k, 38, 45); p = P(S0, y=3., sq=.03, lean=5., hr=2., hy=4., ey=6, mo=8, er=-12., el=12., tl=-8., t1=10., t2=-2., nf=1, **hang(5., 2 * S(w), 0)); p = P(p, fx=30., fy=-128., fl=38., fu=36., fb=-1., ff=0, fup=1)
    p = wag(add(p, hr=2 * S(w) + 6 * c, hy=3 * c, sq=.012 * S(2 * w) + .03 * c, lean=3 * c, fy=-8 * c, x=1.4 * S(w)), w, 5., 2.)
    if 30 <= k < 45: p.update(ey=4, mo=6 if c > .4 else 5)
    p['pop'] = fxs((PUFF, fall_(k, n, 33, 47, 30, -4, 30, -6, .6))); return p


def hold_breath(k, n):
    """憋着气，脸鼓得圆圆的，手捂着胸口，憋得直抖。"""
    w = TAU * k / n; p = P(S0, **CHEST, ey=4, mo=7, y=1., sq=-.01, hr=-2., t1=8., t2=0.); return wag(add(p, x=.9 * S(5 * w), hr=1.2 * S(4 * w), sq=.016 * S(2 * w), hy=1.4 * S(2 * w)), 2 * w, 7., 5.)


def angry(k, n):
    """气得攥紧拳头跺脚，尾巴拍地。"""
    w = TAU * k / n; st = max(0., S(w)); p = P(S0, **{**arm('n', 30, 6), **arm('f', 26, 10)}, nf=0, ff=0, y=2., lean=5., hr=2., hy=3., ey=FIERCE, mo=TEETH, t1=16., t2=-10., er=12., el=-12., ah=8.)
    p = add(p, h2=13 * st, t2=-8 * st, y=-2 * st, sq=.02 * C(w), x=.8 * S(3 * w), hr=2 * S(w), ny=-3 * st, fy=-3 * st, tl=16 * S(w - .5) + 6, er=4 * S(2 * w), el=-4 * S(2 * w), ha=1.2 * S(w)); p['f2'] = 1 if st > .4 else 0; p['pop'] = [(ANGER, 62, -112, .82 + .14 * S(w), 1., 6 * S(w))]; return p


def insane(k, n):
    """转圈眼，抱着头东倒西歪。"""
    w = TAU * k / n; p = P(S0, **TEMPLES, ey=DIZZY, mo=WAVY, y=3., sq=.03, t1=20., t2=-12., f1=1, f2=1); return wag(add(p, lean=7 * S(w), x=5 * S(w), hr=8 * S(w - .8), hy=2 * C(2 * w), y=2 * C(2 * w), h1=5 * max(0., S(w)), h2=5 * max(0., -S(w)), sq=.015 * S(4 * w)), 2 * w, 13., 8.)


def look_around(k, n):
    """左右看看，耳朵竖起来听。"""
    a, b = ease(4, 11, k) - ease(18, 26, k), ease(18, 26, k) - ease(32, 39, k); f = pulse(k, 11, 19) + pulse(k, 25, 33); p = add(S0, hr=-6 * a + 6 * b, hx=-4 * a + 4 * b, lean=-2 * a + 2 * b, hy=-1.5 * (a + b), y=1.6 * pulse(k, 3, 11) + 1.6 * pulse(k, 18, 26), er=13 * f, el=-13 * f, ah=5 * b - 5 * a, tl=9 * S(TAU * k / (n - 1) * 2), ha=-1.2 * a + 1.2 * b); return P(p, ey=2 if k in (6, 7, 20, 21, 22, 34, 35) else 0)


def turn_back(n):
    """背对着镜头整理完东西，转过身来站好。"""
    q = play(n, [(3, dict(y=3., sq=.05, lean=7., nx=-86., ny=-120., nl=40., nu=48., nb=1., fx=106., fy=-122., fl=40., fu=48., fb=-1.)), (18, dict(hold='y sq lean nx ny nl nu nb fx fy fl fu fb')), (23, dict(y=4., sq=.07, lean=3., nx=-64., ny=-96., nl=26., nu=50., fx=70., fy=-90., fl=26., fu=45.3)), (24, dict(bk=0, hd=0, tf=0)), (27, dict(y=-1., sq=-.015, hr=3., er=8., el=-8.)), (32, {a: STAND[a] for a in NUM if a in STAND})], P(S0, bk=1, hd=2, tf=1, **{a: v for a, v in dict(nx=-70., ny=-98., fx=76., fy=-92.).items()}))
    return [add(p, nx=-3 * S(k * .9) * pulse(k, 2, 20), ny=5 * S(k * .9) * pulse(k, 2, 20), fy=-5 * S(k * .9) * pulse(k, 2, 20), hr=2 * S(k * .45) * pulse(k, 2, 20), tl=9 * S(k * .4) * (1 - ease(26, 32, k))) for k, p in enumerate(q)]


# ---------- 走和跑：定稿的步子，换上身 ----------
def walk(k, n=36, amp=25., lift=11., bounce=1., lean=1.5, sway=1., phase=0.):
    ph = TAU * k / n + phase; s, c2 = S(ph), C(2 * ph); up = (1 + c2) / 2; bob = (3.5 - 8 * up) * bounce; st = [motion.step(ph + np.pi, amp, lift), motion.step(ph, amp, lift)]; l = S(ph - .5)
    p = P(S0, y=bob, lean=lean + 2 * s * sway, sq=.02 * (1 - 2 * up) * bounce, hr=-3.2 * s * sway, hy=2.2 * S(2 * ph - .8) * bounce, **arm('n', 22 - 17 * s, 10 - 25 * l), **arm('f', 13 - 17 * s, 20 - 25 * l), sk=4 * S(ph - .5), skw=.03 * S(2 * ph - .9), tl=5 + 10 * S(ph - 1.1), ha=3 + 1.5 * S(ph - .8), hs=-.07 + .06 * S(2 * ph - 1.2),
              ah=-8 + 8 * S(2 * ph - 1.4), er=7 * S(2 * ph - 1), el=-7 * S(2 * ph - 1), s1=-11., s2=14.)
    return P(p, t1=6 + st[0][0], f1=st[0][1], h1=st[0][2], t2=6 + st[1][0], f2=st[1][1], h2=st[1][2], ph=ph)


def run(k, n=16, amp=52., hop=1., lean=8.):
    ph = TAU * k / n; c, hp = C(ph), abs(S(ph)); y = (3 - 18 * abs(c) ** 1.5) * hop; l = C(ph - .35); o = {}
    for a, q in (('1', ph), ('2', ph + np.pi)): sw = max(0., -S(q)); o.update({'t' + a: 4 - amp * C(q), 'f' + a: 2 if sw > .5 else 1 if sw > .12 else 3, 'h' + a: 16 * sw + abs(C(q)) ** 1.5 * 9.1 * hop})
    return P(S0, y=y, lean=lean, sq=.035 * (hp * 2 - 1) * hop, hr=-5 - 2.5 * C(2 * ph - .5), hy=3 * C(2 * ph - 2.4), **arm('n', 10 + 25 * c, -34 + 30 * l), **arm('f', -2 + 22 * c, 30 + 28 * l), sk=3 + 3 * C(ph - .6), skw=.05 * C(2 * ph - 1) - .04, tl=16 + 9 * C(2 * ph - 1.6), ha=15 + 3 * C(2 * ph - 1.4), hl=.9, hs=-.16 + .08 * C(2 * ph - 2),
             ah=-16 + 9 * C(2 * ph - 1.8), er=-8 + 9 * C(2 * ph - 1.2), el=-8 - 9 * C(2 * ph - 1.2), s1=-8., s2=14., **o, ph=ph)


def skip(k, n=28, high=30.):
    """蹦蹦跳跳：一圈跳两下，左右腿轮流提膝，手跟着甩起来。落地在第 10、24 帧。"""
    t = (k - 10) % n; half = n / 2; i = int(t // half); u = (t % half) / half; fly = S(np.pi * np.clip((u - .12) / .86, 0, 1)); land = pulse(((t + 3) % half), 0, 7.); w = TAU * (k - 10) / n; sw = C(w - .5)
    p = P(S0, y=-high * fly + 9 * land, lean=4., sq=.09 * land - .03 * fly, hr=-4. - 4 * fly + 5 * land, hy=4 * land - 2 * fly, **arm('n', 20 + 14 * fly - 34 * sw, 14 + 22 * fly - 40 * sw, 50., 26.), **arm('f', 10 + 16 * fly + 36 * sw, 28 + 24 * fly + 42 * sw, 46., 28.), tl=10 + 16 * fly - 10 * land, ha=6 - 4 * fly, hs=-.08 + .05 * land, hl=.98 - .05 * fly, skw=.05 * fly + .05 * land, skh=.05 * fly, er=18 * fly - 8 * land, el=-18 * fly + 8 * land, ah=-10 + 22 * fly, sk=4., s1=-11., s2=14.)
    lift = high * fly; a = .5 + .5 * np.tanh(3.2 * S(w)); knee = lambda q: (-40 * q + 24 * (1 - q)) * fly + 4 * (1 - fly)
    p.update(t1=knee(a), t2=knee(1 - a), h1=lift * .72 + 16 * a * fly, h2=lift * .72 + 16 * (1 - a) * fly, f1=1 if fly > .15 else 0, f2=1 if fly > .15 else 0, nf=1, ff=1, ph=w); return p


def bound(k, n=25):
    """看见吃的扑过去：一下一下往前扑，落地时低低地压下去。"""
    fly = pulse((k + 4) % n, 0, 17); low = pulse(k, 12, 23); w = TAU * k / n; p = run(0); p = P(p, y=-34 * fly + 10 * low, lean=12. + 6 * fly - 4 * low, rot=0., sq=.09 * low - .04 * fly, hr=-8 * fly + 3 * low, hy=4 * low, t1=34 * fly - 12 * low, t2=-30 * fly + 14 * low, h1=26 * fly, h2=30 * fly, f1=1, f2=1, tl=14 + 14 * fly, er=16 * fly - 10 * low, el=-16 * fly + 10 * low, ah=-14 + 18 * fly, ha=12 - 4 * fly, hs=-.12 + .1 * low, skw=.05 * low + .03 * fly, sk=3.)
    return P(p, nx=58. + 16 * fly, ny=-122. - 12 * fly, nl=42., nu=46., nb=1., nf=2, fx=88. + 18 * fly, fy=-126. - 14 * fly, fl=42., fu=44., fb=-1., ff=2, fup=1, ey=STAR, mo=6 if fly > .3 else YUM, ph=w)


def up_(p, d, **e):
    """换上身：手势 d，再加上小改动 e。"""
    e = {**d, **e}; return add({**p, **{k: v for k, v in e.items() if k in DISCRETE or k in HANDS}}, **{k: v for k, v in e.items() if k not in DISCRETE and k not in HANDS})


def droop(p, lean, sw=10., **e): s = S(p['ph']); return up_(p, hang(p['lean'] + lean, sw * s, sw * s), lean=lean, hr=4., hy=5., er=-16., el=16., nf=1, ff=1, **e)


def drops(p, k, n, a=0, back=True): p['pop'] = fxs((SWEAT, fall_(k, n, a, a + n * .62, -50, -84, -22 if back else -4, 34, .85)), (SWEAT, fall_(k, n, a + n // 2, a + n // 2 + n * .5, 66, -76, -10 if back else 3, 34, .7))); return p


def shiver(p, k): return add(p, x=1.3 * S(k * TAU / 4 + .5), hr=.8 * S(k * TAU / 4 + 1.5))


def tears(p, k, n): p['pop'] = fxs(*[(TEAR, fall_(k, n, a, a + n * .7, x, -14, -46, d, .95, 60)) for a, x, d in ((0, -44, 10), (n // 3, -40, 22), (n // 2, 28, 26), (n * 5 // 6, 30, 16))]); return p


def pump(p, k=1.):
    """跑得有劲：拳头前后使劲摆。"""
    c, l = C(p['ph']), C(p['ph'] - .3); return up_(p, {**arm('n', 8 + 30 * c * k, -50 + 34 * l * k, 48., 26.), **arm('f', -4 + 28 * c * k, 52 + 32 * l * k, 44., 28.)}, nf=0, ff=0)


CURL = dict(tm=1, tl=-34., tx=-14., ty=6., ts=.84, tf=1)
def curl(p): return {**p, **CURL, 'tl': -34. + 4 * S(p['ph'])}
def flail(p, amp=1.):
    """两只手轮流举过头顶乱挥。"""
    s, c = S(p['ph']), C(p['ph']); return up_(p, dict(nx=-88. - 10 * c, ny=-190. - 62 * s * amp, nl=46., nu=50., nb=-s, nf=2, fx=116. + 10 * c, fy=-190. + 62 * s * amp, fl=46., fu=48., fb=-s, ff=2, fup=1), lean=-6., hr=-3 + 3 * s)


GAIT = {  # 名字 -> (步子, 上身)
    'walk_angry': (lambda k: walk(k, amp=27, lift=15, bounce=1.3, lean=6), lambda p, k, n: P(up_(p, {**arm('n', 24 - 16 * S(p['ph']), 2 - 24 * S(p['ph'] - .4)), **arm('f', 20 - 16 * S(p['ph']), 6 - 24 * S(p['ph'] - .4))}, nf=0, ff=0, ey=FIERCE, mo=4, er=10., el=-10.), pop=[(ANGER, 62, -112, .8 + .12 * S(2 * p['ph']), 1., 0.)])),
    'walk_brainfreeze': (walk, lambda p, k, n: up_(p, TEMPLES, hy=2., ey=4, mo=TEETH, lean=1.)),
    'walk_cold': (lambda k: walk(k, amp=19, lift=8, bounce=.7, lean=6), lambda p, k, n: P(shiver(curl(up_(p, HUG, y=5., hy=4., sq=.03, er=-14., el=14., ey=TEARY, mo=TEETH)), k), pop=fxs((PUFF, fall_(k, n, 6, 30, 24, -4, 14, -22, .85))))),
    'walk_determined': (lambda k: walk(k, amp=28, lift=12, lean=3), lambda p, k, n: up_(p, {**arm('n', 16 - 26 * S(p['ph']), -4 - 32 * S(p['ph'] - .4)), **arm('f', 8 - 26 * S(p['ph']), 28 - 32 * S(p['ph'] - .4))}, nf=0, ff=0, ey=FIERCE, mo=5, hr=2.)),
    'walk_hot': (lambda k: walk(k, amp=20, lift=6, bounce=.8, lean=2), lambda p, k, n: drops(droop(p, 8., ey=6, mo=6, y=3.), k, n, 2, False)),
    'walk_insane': (lambda k: walk(k, amp=27, lift=14, bounce=1.3, sway=2.), lambda p, k, n: flail(P(p, ey=DIZZY, mo=SCREAM), .8)),
    'walk_productive': (lambda k: walk(k, amp=27, lift=12, lean=2), lambda p, k, n: up_(p, {**arm('n', 16 - 26 * S(p['ph']), -4 - 32 * S(p['ph'] - .4)), **arm('f', 8 - 26 * S(p['ph']), 28 - 32 * S(p['ph'] - .4))}, nf=0, ff=0, ey=2, mo=8, hr=-3., er=6., el=-6.)),
    'walk_slouch': (lambda k: walk(k, amp=17, lift=4, bounce=.8, lean=2), lambda p, k, n: droop(p, 10., 7., ey=6, mo=5, y=4., tl=-14.)),
    'walk_suffocate': (run, lambda p, k, n: drops(up_(pump(p, .7), {}, ey=4, mo=7), k, n)),
    'run_angry': (lambda k: run(k, lean=11), lambda p, k, n: P(up_(pump(p), {}, ey=FIERCE, mo=TEETH, er=10., el=-10.), pop=[(ANGER, 62, -112, .8 + .12 * S(2 * p['ph']), 1., 0.)])),
    'run_brainfreeze': (run, lambda p, k, n: up_(p, TEMPLES, hy=2., ey=4, mo=TEETH, lean=-2.)),
    'run_cold': (lambda k: run(k, amp=42, hop=.8, lean=9), lambda p, k, n: shiver(curl(up_(p, HUG, y=4., hy=3., er=-6., el=14., ey=TEARY, mo=TEETH)), k)),
    'run_hot': (lambda k: run(k, amp=44, hop=.8, lean=8), lambda p, k, n: drops(droop(p, 5., 14., ey=6, mo=6, y=2.), k, n)),
    'run_insane': (run, lambda p, k, n: flail(P(p, ey=DIZZY, mo=SCREAM))),
    'run_slouch': (lambda k: run(k, amp=40, hop=.7, lean=8), lambda p, k, n: droop(p, 6., 14., ey=6, mo=5, y=3.)),
    'run_suffocate': (run, lambda p, k, n: drops(up_(p, CHEST, ey=4, mo=7), k, n)),
    'banshee': (run, lambda p, k, n: up_(pump(p, .8), {}, lean=-9., hr=-8., ey=4, mo=SCREAM, er=24., el=-8., x=.8 * S(k * 3.))),
    'binge_eat': (bound, lambda p, k, n: P(p, pop=fxs((TEAR, fall_(k, n, 0, 14, 8, 2, -30, 18, .8, 50))))),
    'cry': (lambda k: run(k, 24, 42, .7, 10), lambda p, k, n: tears(up_(p, {**TEMPLES, 'nx': -76. + 4 * S(2 * p['ph']), 'ny': -186., 'fx': 104. - 4 * S(2 * p['ph']), 'fy': -184.}, nf=0, ff=0, hy=3., hr=6., er=-12., el=18., ey=4, mo=SCREAM), k, n)),
    'destructive': (lambda k: run(k, 20, 44, 1., 13), lambda p, k, n: P(up_(pump(p, .7), {}, y=4., sq=.03, ey=FIERCE, mo=TEETH, er=12., el=-10.), pop=[(ANGER, 62, -112, .8 + .12 * S(2 * p['ph']), 1., 0.)])),
    'determined': (lambda k: run(k, lean=10), lambda p, k, n: up_(pump(p), {}, ey=FIERCE, mo=5, hr=2.)),
    'productive': (run, lambda p, k, n: up_(pump(p), {}, ey=2, mo=8, hr=-2.)),
    'happy': (skip, lambda p, k, n: P(p, ey=5, mo=6 if p['y'] < -14 else 1)),
    'happy_balloon': (skip, lambda p, k, n: P(p, ey=STAR, mo=6 if p['y'] < -14 else 1)),
    'sparkle': (skip, lambda p, k, n: P(p, ey=STAR, mo=1)),
    'stickers': (skip, lambda p, k, n: P(p, ey=5, mo=1)),
    'singer': (run, lambda p, k, n: P(up_(p, dict(nx=2., ny=-128., nl=36., nu=36., nb=1., nf=1, fx=112. + 5 * C(p['ph']), fy=-178. - 8 * C(p['ph']), fl=44., fu=44., fb=1., ff=2, fup=1), lean=-6., hr=-3., ey=2, mo=SCREAM if k < 8 else 6), pop=fxs((NOTE, fall_(k, n, 0, 15.9, 78, -60, -8, -72, 1.05, -8))))),
    'spore': (lambda k: run(k, 24, 40, .7, 9), lambda p, k, n: drops(up_(droop(p, 3., 12.), dict(fx=108., fy=-216., fl=48., fu=48., fb=1.), ff=1, fup=1, ey=6, mo=6), k, n)),
    'vomiter': (lambda k: run(k, 24, 42, .7, 9), lambda p, k, n: drops(up_(p, {**BELLY, 'fx': 52., 'fy': -152., 'fl': 40., 'fu': 34.}, hy=3., hr=4., er=-10., el=16., ey=4, mo=7), k, n))}
SHARE = {'banshee_60': 'banshee'}


def limp(k, n=38):
    """受伤：抱着一边胳膊，一瘸一拐，伤的那条腿拖着走。"""
    p = walk(k, n, 17, 6, .8, 7); s = S(p['ph']); hurt = max(0., C(p['ph'] + np.pi)); p = up_(p, dict(nx=44., ny=-112., nl=40., nu=42., nb=1., nf=1, **{a: v for a, v in hang(p['lean'], 0, 5 * s).items() if a[0] == 'f'}), y=4 + 5 * hurt, hy=5., hr=4 + 3 * hurt, er=-16., el=16., sq=.03 + .02 * hurt, tl=-14., ey=4 if hurt > .35 else TEARY, mo=TEETH if hurt > .35 else WAVY); return p


def hurt_idle(k, n=55):
    """受伤站着：弓着身子喘气。"""
    w = TAU * k / n; b = S(3 * w); p = P(S0, nx=44., ny=-112., nl=40., nu=42., nb=1., nf=1, y=7., sq=.05, lean=11., hr=4., hy=6., er=-16., el=16., tl=-12., ey=TEARY, mo=6, t1=22., t2=-4., f1=1, f2=0, **{a: v for a, v in hang(11.).items() if a[0] == 'f'}); p = add(p, sq=.02 * b, hy=2.4 * b, y=1.2 * b, ny=1.4 * b, hr=1.6 * S(w), tl=4 * S(w), er=3 * b, el=-3 * b); p['mo'] = 6 if b > 0 else WAVY; p['ey'] = 4 if 34 <= k < 46 else TEARY; return p


ZOMBIE = P(S0, nx=80., ny=-136., nl=46., nu=48., nb=1., nf=3, na=38., fx=110., fy=-150., fl=42., fu=44., fb=-1., ff=3, fa=-38., fup=1, ey=DIZZY, mo=6, lean=-2., er=-14., el=14., t1=4., t2=-2.)


def zombie(k, n=56):
    """孢子控制：两手往前伸着、手腕耷拉，歪着头慢慢晃。"""
    w = TAU * k / n; return wag(add(ZOMBIE, hr=-5 + 9 * S(w), lean=2.5 * S(w), x=3 * S(w), ny=3 * S(2 * w), fy=3 * S(2 * w + 1.5), sq=.01 * S(2 * w)), w, 9., 4.)


def zombie_walk(k, n=24):
    p = walk(k, n, 23, 13, .9, -1); s = S(p['ph']); return up_(p, {a: ZOMBIE[a] for a in (*HANDS, 'nf', 'ff', 'fup', 'ey', 'mo')}, hr=-5 + 6 * s, ny=0., er=-12., el=12.) | dict(ny=-136. + 4 * S(2 * p['ph']), fy=-150. + 4 * S(2 * p['ph'] + 1.5))


def blend_in(ps, a, n): return [mix(a, p, ease(0, n, k), False) if k < n else p for k, p in enumerate(ps)]


def zombify(n, back):
    """被孢子控制的一瞬间打个激灵，慢慢举起手；恢复时使劲甩甩头。"""
    z = zombie(0)
    if back:
        w = lambda k: pulse(k, 16, 62); q = [mix(z, P(S0, **TEMPLES, y=9., sq=.07, hy=5., ey=4, mo=TEETH, f1=1, f2=1, t1=4., t2=6.), ease(6, 18, k), k < 10) if k < 58 else None for k in range(n)]
        q = [add(p, hr=11 * S(k * .8) * w(k), ah=12 * S(k * .8 - 1) * w(k), er=9 * S(k * .8) * w(k), el=9 * S(k * .8) * w(k), ha=4 * S(k * .8 - .6) * w(k), tl=9 * S(k * .4) * w(k)) if p else None for k, p in enumerate(q)]; e = q[57]; return q[:58] + leave(n - 58, e, 5)
    a = P(S0, ey=TEARY, mo=4); j = P(a, y=12., sq=.1, hr=6., hy=6., er=-16., el=16., f1=1, f2=1, **{x: FISTS[x] for x in HANDS if x in FISTS}, fup=1, nf=0, ff=0); s = P(S0, ey=DIZZY, mo=WAVY, **{x: v for x, v in hang(0.).items()}, hr=-6., er=-14., el=14.)
    o = []
    for k in range(n): p = mix(a, j, ease(0, 7, k), k < 3) if k < 9 else mix(j, s, ease(9, 17, k), k < 11) if k < 24 else mix(s, z, ease(24, n - 1, k), k < 34); o.append(add(p, x=1.4 * S(k * 2.4) * pulse(k, 2, 18), hr=3 * S(k * .3) * pulse(k, 18, 50)))
    return [P(p, ey=1, mo=0) if k < 2 else p for k, p in enumerate(o)]


IDLES = {  # 文件 -> (动作, 每圈几帧, 开始, 结束)。没有特意做长的，长度和原版一样
    'healthy': (healthy, 92), 'happy': (happy, 31), 'cold': (cold, 48, 9, 9), 'hot': (hot, 66, 6, 12), 'slouch': (slouch, 64, 5, 7), 'sick': (sick, 68, 9, 14), 'spores': (spores, 68, 9, 14), 'allergies': (lambda k, n: ache(k, n, True), 32, 5, 7), 'brainfreeze': (ache, 32, 5, 7), 'breatherdeep': (deep, 98, 5, 6),
    'breathershallow': (shallow, 113, 5, 4), 'bladder': (bladder, 112, 12, 11), 'fiery': (lambda k, n: hot(k, n, True), 66, 20, 13), 'fastfeet': (fastfeet, 104, 3, 5), 'animal_lover': (animal, 116), 'banshee': (banshee, 45), 'banshee_60': (banshee, 45), 'binge_eat': (binge, 49), 'buff': (buff, 118), 'coaster': (coaster, 90),
    'distracted': (distracted, 120), 'food': (foodie, 65), 'keener': (keener, 115), 'loner': (loner, 160), 'mole_hands': (mole, 53), 'singer': (singer, 71), 'susceptible': (frail, 60)}


def poses():
    """{(文件, 动作名): [每帧参数]}"""
    o = {}
    for nm, (fn, n, *ends) in IDLES.items():
        f = 'anim_idle_' + nm; o[f, 'idle' if nm == 'binge_eat' else 'idle_default'] = [fn(k, n) for k in range(n)]
        if ends: o[f, 'idle_pre'] = enter(ends[0], fn(0, n)); o[f, 'idle_pst'] = leave(ends[1], fn(0, n))
    o['anim_idle_sick', 'idle_emote'] = [queasy(k, 63) for k in range(63)]
    D = 'anim_idles_default'; o[D, 'idle_pst'] = turn_back(33); o[D, 'idle_emote'] = [look_around(k, 41) for k in range(41)]
    for nm, fn, n in (('slouch', slouch, 33), ('freezing', cold, 16), ('suffocation', hold_breath, 23), ('angry', angry, 16), ('insanity_loop', insane, 48)): o[D, 'idle_' + nm] = [fn(k, n) for k in range(n)]
    for nm, (step, top) in GAIT.items():
        for f in (nm, *(a for a, b in SHARE.items() if b == nm)):
            v = kanim.load_anim(L1 + f); a, n, b = (len(v[L2 + e][1]) for e in ('pre', 'loop', 'pst')); fn = lambda k: top(step(k), k % n, n); o[L1 + f, L2 + 'loop'] = [fn(k) for k in range(n)]
            o[L1 + f, L2 + 'pre'] = [mix(S0, fn(k - a), ease(0, a, k + 1), k < 1) for k in range(a)]; o[L1 + f, L2 + 'pst'] = [mix(fn(k), S0, ease(0, b, k + 1), k < b // 2) for k in range(b)]
            if 'misc' in v and f.startswith('banshee'): o[L1 + f, 'misc'] = [banshee(k, 40, True) for k in range(40)]
    W = L1 + 'wounded'; h = hurt_idle(0); lo = [limp(k) for k in range(76)]; o[W, 'idle_default'] = [hurt_idle(k) for k in range(55)]; o[W, L2 + 'loop'] = lo; o[W, L2 + 'pre'] = [mix(h, limp(k - 10), ease(0, 11, k + 1), k < 2) for k in range(10)]; o[W, L2 + 'pst'] = [mix(limp(k), h, ease(0, 7, k + 1), k < 3) for k in range(7)]
    Z = L1 + 'walk_spores'; z = zombie(0); o[Z, 'trans_idle_zombidle'] = zombify(58, False); o[Z, 'zombidle'] = [zombie(k) for k in range(56)]; o[Z, 'walk_loop'] = [zombie_walk(k) for k in range(24)]; o[Z, 'walk_pre'] = [mix(z, zombie_walk(k - 5), ease(0, 6, k + 1), k < 1) for k in range(5)]; o[Z, 'walk_pst'] = [mix(zombie_walk(k), z, ease(0, 13, k + 1), k < 6) for k in range(13)]; o[Z, 'trans_zombidle_idle'] = zombify(71, True)
    return o


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    o = {}
    for (f, a), ps in poses().items():
        r = []
        for i, p in enumerate(ps): p.pop('ph', None); e = body(p); e += [x for x in extras(f, a, i, len(ps), e) if x['sym'] != 'notes' and not any(x['sym'] == y['sym'] for y in e)]; r.append(e)
        o[f, a] = r
    return o
