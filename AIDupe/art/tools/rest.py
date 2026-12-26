"""单独设计的动作：剩下的那些游戏真会播放的（在梯子和滑杆上睡觉、在梯子上和水里喘气、滑倒、检修机器、遥控机器、沙滩椅、挖化石、暴食）。

两种做法：
- 梯子、滑杆、滑倒、喘气是从头摆的，写成 POSES 里的一段段参数，手抓住的地方不动（grip()）。
- 其余的手脚跟着原版落在机器上，用 play.make() 拼，表演写在 ACTS 里。墨镜、饮料、零食这些道具按她的脸重新对位置。
在梯子和滑杆上捡东西、放东西（ladder_pickup、pole_place……）游戏从不播放：代码里拿取一律用工具枪的 dig 那套，所以没做。"""
import functools
import climb, jump, swim
from play import *
from climb import LADDER, POLE
from medic import MOUTH
from swim import show

# ---------- 从头摆的 ----------
HOLDN = ('nx', 'ny')
GRIPS = {'ladder': at(swim.upper(LADDER), (LADDER['nx'], LADDER['ny'])), 'pole': at(swim.upper(POLE), (POLE['nx'], POLE['ny']))}
FARS = at(swim.upper(POLE), (POLE['fx'], POLE['fy']))


def grip(kind, p, far=0., low=0.):
    """身体怎么晃，抓着梯子（滑杆）的那只手都不动。far 是抱着杆的另一只手有几成留在杆上，low 是两只手顺着杆往下滑一点，睡着时不挡嘴。"""
    d = 18. * low * (kind == 'pole'); p = swim.hands(p, near=(GRIPS[kind][0], GRIPS[kind][1] + d))
    if kind == 'pole' and far > 0: q = swim.hands(p, far=(FARS[0] + d * .2, FARS[1] + d)); p = P(p, fx=p['fx'] + (q['fx'] - p['fx']) * far, fy=p['fy'] + (q['fy'] - p['fy']) * far)
    return p


BASE = {'ladder': LADDER, 'pole': POLE}
# 睡着的样子：身子往下坠，头歪着，耳朵耷拉下来
NAP = {'ladder': P(LADDER, y=-2., sq=.05, lean=5., hr=13., hy=6., hx=3., er=-13., el=13., ah=-14., a1=8., a2=-12., l1=4., tl=-14., fx=70., fy=-76., ey=2, mo=3),
       'pole': P(POLE, y=0., sq=.05, lean=3., hr=13., hy=6., hx=4., er=-12., el=12., ah=-14., l1=2., tl=22., ey=2, mo=3)}
YAWN_ = dict(fx=48., fy=-160., fl=38., fu=36., fb=1., fa=0., hr=-7., hy=-2., sq=-.03, er=8., el=-8.)  # 一只手捂着嘴打哈欠
RUBEYE = dict(fx=68., fy=-178., fl=42., fu=34., fb=1., fa=0., hr=6., hy=2.)
soft = lambda p: {k: v for k, v in p.items() if k in STAND and k not in DISCRETE and k not in HOLDN}
FAR = lambda p: {k: p[k] for k in ('fx', 'fy', 'fl', 'fu', 'fb', 'fa')}


def nap(k, kind, n=46):
    """挂着睡：一呼一吸，头慢慢往下点，鼻涕泡一大一小，身子轻轻晃。"""
    w = TAU * k / n; out = ease(18, 36, k) - ease(40, 46, k); brt = ease(2, 16, k) * (1 - ease(20, 38, k)); tw = pulse(k, 25, 30) - .6 * pulse(k, 29, 34); b = NAP[kind]
    p = add(b, sq=-.03 * brt, hy=-3. * brt, hr=2.2 * S(w) - 1.5 * brt, x=1.5 * S(w), tl=4 * S(w - .5), ah=3 * S(w - .6), er=8 * tw, a2=3 * S(w), a1=-2 * S(w), ha=1.5 * S(w - .7)); p['bub'] = .25 + .75 * out; p['mo'] = 3 if k >= 18 else 8
    return grip(kind, p, 1., 1.)


def on_far(k, *spans):
    """抱着滑杆的手什么时候松开去做别的：每一段 (开始松, 松开, 开始回去, 放回)。返回还有几成在杆上。"""
    return 1. - max(ease(a, b, k) * (1 - ease(c, e, k)) for a, b, c, e in spans)


def doze_off(kind, n=42):
    """打个大哈欠，眼皮打架，头一点惊醒一下，还是睡着了。"""
    b, z = BASE[kind], NAP[kind]; keys = [(3, dict(ey=6, mo=5, hold='hr hy sq er el fx fy fl fu fb fa')), (6, dict(ff=3, fup=1)), (10, YAWN_), (10.5, dict(ey=2, mo=6)), (17, dict(hold='hr hy sq er el fx fy fl fu fb fa', ey=6, mo=5)), (23, {**FAR(b), 'hr': b['hr'] + 3, 'hy': 1., 'sq': 0., 'er': 0., 'el': 0.}), (23.5, dict(ff=b['ff'], fup=b['fup'])),
        (24, dict(ey=2)), (28, dict(hr=11., hy=6., er=-10., el=10., ah=-10.)), (29, dict(ey=1)), (31, dict(hr=-4., hy=-1., er=12., el=-12., ah=12., sq=-.03)), (33, dict(ey=6)), (n - 5, dict(ey=2, mo=8)), (n - 2, {**soft(z), 'bub': .25}), (n - 1, {})]
    return [grip(kind, p, on_far(k, (3, 9, 18, 24)), ease(31, n - 2, k)) for k, p in enumerate(play(n, keys, b))][:-1] + [nap(0, kind)]


def wake(kind, n=41):
    """睁开眼，揉揉眼睛，甩甩头，眯眼一笑。"""
    b = BASE[kind]; s = nap(0, kind); keys = [(2, dict(ey=6, mo=5, bub=0., hold='hr hy')), (8, dict(hr=4., hy=2., sq=0., er=-4., el=4., hold='fx fy fl fu fb fa')), (9, dict(ff=0, fup=1)), (13, {**RUBEYE, 'lean': b['lean']}), (13.5, dict(ey=4)), (24, dict(hold='fx fy fl fu fb fa hr hy')), (25, dict(ey=6)), (30, {**soft(b), 'er': 9., 'el': -9., 'ah': 9., 'sq': -.02}), (30.5, dict(ff=b['ff'], fup=b['fup'], ey=5, mo=1)), (n - 3, dict(ey=b['ey'], mo=b['mo'])), (n - 2, soft(b)), (n - 1, {})]
    o = []
    for k, p in enumerate(play(n, keys, s)): u = pulse(k, 12, 26); o.append(grip(kind, add(p, fx=4 * u * S(k * .9), fy=4 * u * C(k * .9), hr=2 * u * S(k * .45)), on_far(k, (6, 12, 24, 31)), 1 - ease(0, 10, k)))
    return o[:-1] + [b]


def alarm(kind, n=181):
    """睡得正香被吵醒：吓得脚一滑差点掉下去，左看看右看看，松口气，揉揉眼又睡着了。"""
    b, z = BASE[kind], NAP[kind]; s = nap(0, kind); f = 'fx fy fl fu fb fa'
    out = dict(fx=112., fy=-172., fl=44., fu=46., fb=.6, fa=0.); clutch = dict(fx=52., fy=-120., fl=34., fu=40., fb=-1., fa=0.)  # 手一甩，再捂住胸口
    keys = [(1, dict(ey=1, mo=6, bub=0., hold='hr hy er el ' + f)), (3, {'hr': -8., 'hy': -4., 'sq': -.07, 'er': 26., 'el': -26., 'ah': 22., 'tl': z['tl'] + 26, 'skw': .06}), (4, dict(ff=2, fup=1)), (6, dict(ey=4, mo=SCREAM)), (8, {**out, 'y': 14., 'sq': .02, 'hr': 6.}), (24, {**out, 'fy': -160., 'y': 10., 'hr': 3.}),
            (32, {'y': b['y'], 'sq': 0., 'hr': 0., 'hy': 0., 'er': 10., 'el': -10., 'ah': 6., 'tl': b['tl'], **clutch, 'skw': 0.}), (30, dict(ey=1, mo=WAVY, ff=1)), (40, dict(hold='hr hx er el')), (47, dict(hr=-10., hx=-5., er=16., el=-4.)), (64, dict(hold='hr hx er el')), (72, dict(hr=10., hx=5., er=4., el=-16.)), (90, dict(hold='hr hx hy er el ' + f)),
            (97, dict(hr=2., hx=0., hy=4., er=-10., el=10., ah=-8.)), (97.5, dict(ey=6, mo=8)), (106, dict(hold='hr hy ' + f)), (108, dict(ff=0)), (114, RUBEYE), (114.5, dict(ey=4, mo=5)), (132, dict(hold='hr hy ' + f, ey=6)), (134, dict(ff=3)), (140, YAWN_), (140.5, dict(ey=2, mo=6)), (150, dict(hold='hr hy sq er el ' + f, ey=6, mo=5)), (158, {**FAR(b), 'hr': 4., 'hy': 2., 'sq': 0., 'er': -4., 'el': 4.}), (158.5, dict(ff=b['ff'], fup=b['fup'], ey=2)), (n - 9, dict(mo=8)), (n - 4, {**soft(z), 'bub': .25}), (n - 1, {})]
    o = []
    for k, p in enumerate(play(n, keys, s)):
        kick = pulse(k, 4, 30); r = pulse(k, 113, 133); tr = ease(28, 34, k) * (1 - ease(84, 92, k))
        p = add(p, a1=26 * S(k * .95) * kick, a2=-26 * S(k * .95) * kick, l1=8 * kick, fy=12 * S(k * .9) * kick, tl=14 * S(k * .8) * kick, x=.8 * S(k * 2.3) * tr, hr=.7 * S(k * 2.1) * tr, fx=4 * r * S(k * .9))
        p['pop'] = fxs((SWEAT, fall_(k, 400, 5, 28, 70, -80, 14, 30, .9)), (SWEAT, fall_(k, 400, 9, 32, -58, -84, -14, 30, .8)), (SWEAT, fall_(k, 400, 52, 78, -56, -76, -2, 42, .8)), (PUFF, fall_(k, 400, 97, 124, 26, -2, 42, 8, .9)))
        if p['ey'] == 1 and k in (56, 57, 80, 81): p['ey'] = 2
        o.append(grip(kind, p, on_far(k, (1, 6, 150, 158)), 1 - ease(0, 6, k) + ease(158, n - 4, k)))
    return o[:-1] + [nap(0, kind)]


from moods import fall_, fxs
PANT = P(LADDER, lean=6., hr=5., hy=3., er=-15., el=15., ah=-10., tl=-40., fx=38., fy=-114., fl=34., fu=42., fb=-1., ff=1, fup=1, ey=TEARY, mo=SCREAM)


def pant(k, n=22):
    """挂在梯子上大口喘气，一只手按着胸口，两口气一圈。"""
    w = TAU * k / 11; p = add(PANT, sq=.035 * S(w), y=1.5 * S(w), hy=3 * S(w), hr=-3 * S(w - .4), ah=5 * S(w - 1), tl=5 * S(TAU * k / n), fy=-3 * S(w)); p.update(ey=TEARY if k % 22 < 11 else 4, mo=SCREAM if S(w) < .3 else 6)
    p['pop'] = fxs((PUFF, fall_(k, n, 2, 21, 26, -2, 40, 2, .85)), (SWEAT, fall_(k, n, 0, 20, -54, -76, -2, 42, .8))); return grip('ladder', p)


def pant_pre(n=20):
    """憋得脸鼓鼓的，终于张开嘴吸到一大口气。"""
    keys = [(1, dict(ey=4, mo=7, hold='hr hy sq')), (7, dict(sq=.05, hr=6., hy=5., er=-8., el=8.)), (9, dict(ff=2)), (12, dict(sq=-.07, hr=-11., hy=-4., er=14., el=-14., ah=14., fx=84., fy=-120., fl=36., fu=44., fb=-1.)), (10, dict(ey=1, mo=SCREAM)), (16, dict(hold='hr hy')), (12.5, dict(fup=1)), (16.5, dict(ff=1)), (n - 1, soft(pant(0))), (n, {})]
    return [grip('ladder', p) for p in play(n, keys, LADDER)][:-1] + [pant(0)]


def pant_pst(n=15):
    keys = [(3, dict(ey=6, mo=8, hold='hr hy sq er el')), (6, dict(hr=6., hy=5., sq=.03)), (n - 5, dict(ey=5, mo=1)), (n - 2, soft(LADDER)), (n - 1, {})]; o = [grip('ladder', p) for p in play(n, keys, pant(0))]
    for k, p in enumerate(o): p['pop'] = fxs((PUFF, fall_(k, 400, 2, 15, 26, -2, 30, 6, .8)))
    return o[:-1] + [LADDER]


def gasp(k, n=37):
    """水面上仰着头大口换气，踩着水。"""
    w = TAU * k / (n - 1); v = 3 * w; p = add(swim.tread(k, n), hr=-9 + 2 * S(v), hy=2.5 * S(v), sq=.025 * S(v), er=-10., el=10.); p.update(ey=TEARY if k % 24 < 13 else 4, mo=SCREAM if S(v) < .3 else 6)
    p['pop'] = fxs((PUFF, fall_(k, n - 1, 2, 24, 28, -6, 40, -8, .85))); return p


# ---------- 滑倒 ----------
SKID = P(STAND, x=26., y=-8., rot=-15., lean=-7., hr=9., nx=-104., ny=-176., nl=48., nu=48., nb=-.5, nf=2, fx=124., fy=-172., fl=48., fu=46., fb=.5, ff=2, a1=-14., a2=-34., f1=1, f2=1, gnd=0, er=18., el=-18., ah=20., tl=24., skw=.06, ey=4, mo=SCREAM)


def skid(k, n=9):
    """脚底打滑：两只脚飞快地倒腾，手在空中乱画圈。"""
    w = TAU * k / (n - 1); return add(SKID, a1=30 * S(w), a2=-30 * S(w), l1=9 * C(w), l2=-9 * C(w), nx=10 * C(w), ny=22 * S(w), fx=10 * C(w), fy=-22 * S(w), rot=3 * S(w), hr=-3 * S(w), y=-3 * abs(S(w)), tl=12 * S(w - .6), er=6 * S(2 * w), el=-6 * S(2 * w), hs=.05 * S(w))


def wipeout(n=110, up_=30):
    """整个人飞起来翻个身，在半空愣一下，啪地摔下来；后半段和摔得很重时一样：眼冒金星、举手表示没事、坐起来甩头。"""
    air = dict(rot=12., lean=2., hr=-6., x=12., nx=-92., ny=-190., fx=122., fy=-196., a1=22., a2=-26., er=-10., el=10.); t = jump.tumble(0)
    keys = [(3, dict(sq=-.06, rot=-20., y=-110.)), (10, {**air, 'y': -222., 'rot': 20., 'sq': 0., 'hl': 1., 'tl': 10.}), (11, dict(ey=1, mo=7)), (16, {**air, 'y': -236., 'rot': 34., 'hold': 'hl'}), (21, dict(y=-228., rot=38., hold='nx ny fx fy hr a1 a2 er el hl')), (22, dict(ey=4, mo=SCREAM)), (up_, {k: v for k, v in t.items() if k not in DISCRETE})]
    a = play(up_ + 1, keys, skid(0)); o = [add(p, a1=20 * S(k * .9) * pulse(k, 0, 14) + 24 * S(k * 1.2) * pulse(k, 20, 34), a2=-20 * S(k * .9) * pulse(k, 0, 14) - 24 * S(k * 1.2) * pulse(k, 20, 34), ny=18 * S(k) * pulse(k, 20, 34), fy=-18 * S(k) * pulse(k, 20, 34)) for k, p in enumerate(a[:up_])]
    q = jump.splat(n - up_)
    for k, p in enumerate(q):
        if 5 <= k < 26: p['ey'] = DIZZY
    return o + q


def poses():
    """从头摆的：{(文件, 动作名): [每帧参数]}"""
    o = {}
    for kind in ('ladder', 'pole'): f = 'anim_sleep_' + kind; o[f, 'working_pre'] = doze_off(kind); o[f, 'working_loop'] = [nap(k, kind) for k in range(46)]; o[f, 'working_pst'] = wake(kind); o[f, 'interrupt'] = alarm(kind)
    D = 'anim_emotes_default'; o[D, 'ladder_breathe_pre'] = pant_pre(); o[D, 'ladder_breathe_loop'] = [pant(k) for k in range(22)]; o[D, 'ladder_breathe_pst'] = pant_pst(); o[D, 'swim_breathe_loop'] = [gasp(k) for k in range(37)]
    s0 = skid(0); near = {k: STAND[k] + (s0[k] - STAND[k]) * .9 for k in soft(STAND)}  # 和原版一样：第一帧就猛地滑出去，第二帧已经快到循环的姿势
    o['anim_slip', 'slip_pre'] = [P(STAND, ey=1, mo=6, ah=10., er=10., el=-10.), P(s0, **near)]; o['anim_slip', 'slip_loop'] = [skid(k) for k in range(9)]; o['anim_slip', 'slip_pst'] = wipeout(); return o


def dress(f, nm, ps):
    """参数 -> 元素，补上原版的挂点；背着的工具枪和胸前搬的东西跟着自己的身体走。"""
    fs = kanim.load_anim(f)[nm][1]; assert len(fs) == len(ps), (f, nm, len(fs), len(ps)); c = climb.torso(fs); o = []
    for i, p in enumerate(ps):
        e = show(p); m = next(x['m'] for x in e if x['sym'] == 'aidupe_torso')
        for x in extras(f, nm, i, len(ps), e):
            if any(x['sym'] == y['sym'] for y in e): continue
            r = x['m']; e.append(dict(x, m=(*r[:4], r[4] + m[4] - c[i][0], r[5] + m[5] - c[i][1])) if x['sym'] == 'snapto_chest' else x)
        o.append(e)
    return o


# ---------- 跟着原版的 ----------
def center(sym, build, frame=0):
    b = kanim.load_build(build)[sym][frame]; return (b['px'], b['py']), b['w'], b['h']


def shades(fr, van):
    """墨镜：戴着的时候正好架在她的眼睛上，拿在手里的时候照原版，中间慢慢过渡。拼好以后再放，不会被旁边的手带跑。"""
    (cx, cy), w, h = center('sunglasses', 'anim_interacts_beach_chair'); _, ex, ey, ew, eh = part('aidupe_eyes', 0); s = ew * 1.16 / w; o = []
    for els, v in zip(fr, van):
        g = next((e['m'] for e in v if e['sym'] == 'sunglasses'), None)
        if g is None: o.append(els); continue
        L = mul(inv(next(e['m'] for e in v if e['sym'] == 'snapto_headshape')), g); u = 1 - ease(4, 95, float(np.hypot(L[4] - WORN[4], L[5] - WORN[5]))); T = mul(next(e['m'] for e in els if e['sym'] == 'aidupe_head'), mul((1, 0, 0, 1, ex, ey - 3), (s, 0, 0, s, -s * cx, -s * cy)))
        m = T if u > .999 else (*g[:4], g[4] + (T[4] - g[4]) * u, g[5] + (T[5] - g[5]) * u); o.append([dict(e, m=m) if e['sym'] == 'sunglasses' else e for e in els])
    return o


_v = kanim.load_anim('anim_interacts_beach_chair')['working_lit_loop1'][1][0]
WORN = mul(inv(next(e['m'] for e in _v if e['sym'] == 'snapto_headshape')), next(e['m'] for e in _v if e['sym'] == 'sunglasses'))
LAP = dict(nx=6., ny=-104., nl=34., nu=46., nb=1., nf=1)  # 近侧的手搭在身前，不挡墨镜


def lounge(a=0, b=0, c=A, e=A):
    """半躺在椅子上：尾巴朝左平放在椅面上，不管坐直还是躺下都不会穿到另一边去。"""
    def f(q, n):
        for k, p in enumerate(q): u = (ease(a, b, k) if b > a else float(k >= a)) * (1 - ease(c, e, k) if e > c else float(k < c)); p['tl'] += (8. - p['rot'] - p['lean'] * .3 - p['tl']) * u; p['ty'] -= 14 * u
    return f


def edge(a, b):
    """近侧的手捏着反光板的边：前臂在板子后面，只露出手和袖口。"""
    def f(q, n):
        for p in q[a:b]: p.update(nl=20., nu=66.)
    return f


SIPS = ((66, 90), (102, 124), (164, 197), (224, 282))  # 原版在喝的几段
STRAW = (-58., -58.)  # 吸管口在饮料图上的位置
def sip(at_, a, b, c, e):
    """吸管口对准嘴：第 at_ 帧原版在喝，她的嘴和吸管差多少，手和饮料就挪多少。"""
    def f(q, n):
        p = q[at_]; m = next(x['m'] for x in p['src']['orig'] if x['sym'] == 'drink'); d = np.subtract(at(head_m(p), MOUTH), at(m, STRAW))
        for k, p in enumerate(q): u = ease(a, b, k) * (1 - ease(c, e, k)); p['wf'] = tuple(np.add(p['wf'], d * u)); p['freef'] = max(p['freef'], u); p['hold'] = 130.
    return f


def feed(fr, near):
    """食物跟着手走：near(k) 为真时在近侧的手里，否则在远侧的手里。游戏把食物贴在 snapto_chest 上。"""
    o = []
    for k, els in enumerate(fr):
        hs = [e['m'] for e in els if e['sym'] == 'aidupe_hand']; h = next((m for m in hs if (det(m) > 0) == near(k)), None); o.append([dict(e, m=(*e['m'][:4], h[4] + (-6 if near(k) else 4), h[5] - 26)) if e['sym'] == 'snapto_chest' and h else e for e in els])
    return o


def munch(a, b, eyes=5):
    """鼓着腮帮子嚼。"""
    def f(q, n):
        for k in range(a, min(b, n)): v = (k - a) * .9; q[k].update(ey=eyes, mo=(7, 2)[(k - a) // 3 % 2]); bump(q[k], hy=1.8 * S(v), er=4 * S(v), el=-4 * S(v), ah=4 * S(v - .6))
    return f


CRUMBS = on_head('crumbs', dx=-6., dy=16., s=.8)
ACTS = {
    'anim_use_machine': {'working_pre': look((0, 5, 1, 1)), 'working_loop': chain_(groove(4, 1.5, 3., 13.), notes(8)), 'working_pst': look((0, 13, 5, 1))},
    'anim_use_remote': {'working_pre': look((0, 8, 1, 1)), 'working_loop': chain_(groove(4, 1.5, 3., 13.), startle(30)), 'working_pst': look((0, 21, 5, 6), (17, 21, 5, 1))},
    'beach_chair': {
        'working_pre': chain_(look((0, 16, STAR, 6), (16, 34, 5, SCREAM), (34, 48, 5, 1)), perk(0, 6, 26, 36), hearts(4), lounge(24, 40)),
        'working_unlit_pre': chain_(lounge(), look((0, 14, 5, 1), (14, 44, 1, 5), (44, 100, 6, 5), (58, 64, 2, 5)), droop(40, 54, A, A), sigh(66)),
        'working_unlit_loop': chain_(lounge(), look((0, 376, 6, 5), (60, 66, 2, 5), (130, 220, TEARY, WAVY), (172, 176, 2, WAVY), (300, 306, 2, 5)), droop(0, 0, A, A), sway(4, 2.5, 7.), sigh(40), sigh(236), sigh(330)),
        'working_unlit_pst': chain_(lounge(), look((0, 11, 1, 1), (11, 25, 5, 1)), droop(0, 0, 4, 12)),
        'working_lit_pre': chain_(lounge(), look((0, 100, 5, 1), (52, 84, 5, 6)), hearts(56, 66)),
        'working_lit_loop1': chain_(lounge(), look((0, 376, 5, 1), (100, 300, 5, 6), (150, 210, 5, WHISTLE)), sway(4, 2.5, 9.), notes(152, 176), hold(LAP, 62, 70, 92, 100, 'n'), edge(97, 322)),
        'working_lit_loop2': chain_(lounge(), look((0, 376, 5, 1), *[(a, b, 5, WHISTLE) for a, b in SIPS]), add_(wob=lambda k: dict(hy=1.5 * S(k * .5) * max(pulse(k, a, b) for a, b in SIPS))), sway(4, 2., 8.), sip(70, 46, 58, 312, 324), hearts(112, 286)),
        'working_lit_loop3': chain_(lounge(), look((0, 376, 5, 1), (76, 320, 5, WHISTLE)), sway(4, 2.5, 9.), hold(LAP, 38, 46, 64, 74, 'n'), notes(84, 130, 190, 250)),
        'working_lit_pst': chain_(lounge(), look((0, 78, 5, 1))),
        'working_pst': chain_(lounge(0, 0, 14, 30), look((0, 14, 5, 1), (14, 60, 5, 6), (60, 64, 2, 1), (64, 84, 4, SCREAM), (84, 89, 5, 1)), hearts(20), add_(64, 70, 78, 86, er=12., el=-12.))},
    'fossil_dig': {'working_pre': chain_(look((0, 12, 1, 5), (12, 64, STAR, 6), (64, 100, 5, SCREAM), (100, 130, 5, 6)), startle(14), hearts(30, 46)), 'working_loop': chain_(groove(6, 0., 2.5, 12.)), 'working_pst': look((0, 66, 1, 1), (66, 81, 5, 1))},
    'fossils_small': {'working_pre': look((0, 14, 1, 1), (14, 45, 5, 6)), 'working_loop': chain_(groove(6, 0., 2.5, 12.)), 'working_pst': look((0, 71, 5, 1))},
    'anim_eat_overeat': {'working_pre': chain_(look((0, 14, 1, 5), (14, 27, STAR, YUM), (27, 35, 4, SCREAM))), 'working_loop': chain_(look((0, 21, 4, SCREAM), (60, 78, TEARY, 6), (78, 104, 4, SCREAM), (140, 152, TEARY, WAVY), (152, 160, 4, SCREAM)), munch(21, 60), munch(104, 140), CRUMBS),
                         'working_pst': chain_(look((0, 7, 4, SCREAM), (15, 36, TEARY, 5), (28, 36, 6, 5)), munch(7, 17), CRUMBS)}}
V = 'working_loop'
B = 'working_unlit_pre'
LINKS = {'beach_chair': {'working_pre': ('stand', 'own'), 'working_unlit_pre': (('working_pre', -1), 'working_unlit_loop'), 'working_unlit_loop': CYC, 'working_unlit_pst': ('working_unlit_loop', ('working_pre', -1)), 'working_lit_pre': (('working_pre', -1), 'working_lit_loop1'), 'working_lit_loop1': CYC, 'working_lit_loop2': ('working_lit_loop1', 'working_lit_loop1'), 'working_lit_loop3': ('working_lit_loop1', 'working_lit_loop1'),
                         'working_lit_pst': (('working_lit_loop1', 0), ('working_pre', -1)), 'working_pst': (('working_pre', -1), 'stand'), 'little_snooze_pre': None, 'little_snooze_loop': None, 'little_snooze_pst': None}}
FREE = ('anim_eat_overeat',)
NAMES = list(ACTS)


@functools.lru_cache(None)
def build(name):
    o = make(name, ACTS[name], LINKS.get(name), name in FREE)
    if name == 'anim_eat_overeat': o = {k: feed(fr, lambda i, k=k: k == 'working_loop' and 24 <= i < 102) for k, fr in o.items()}
    if name == 'beach_chair': van = kanim.load_anim(file_of(name)); o = {k: shades(fr, van[k][1]) for k, fr in o.items()}
    return o


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    return {**{k: dress(*k, ps) for k, ps in poses().items()}, **{(file_of(n), k): v for n in NAMES for k, v in build(n).items()}}


if __name__ == '__main__': swim.preview(poses(), (225, 228, 232, 255))
