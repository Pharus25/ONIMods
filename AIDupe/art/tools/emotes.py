"""单独设计的动作：表情和反应（聊天、欢呼、鼓掌、挥手、点赞、伸懒腰、哀悼、憋死冻死……，连同水里的版本）。

只做游戏真的会播放的。gallery_names.txt 里同一类还有 26 组是游戏留着没用的，代码里没有它们的名字，不占动作文件的地方。其中拥抱、击掌、碰拳在 pair.py。
做法和 operate.py 一样：身体和脚跟着原版走，表演写在 ACTS 里。不同的是：
- 手大多用 moods.py 定稿的手势，由 hold() 在第几帧到第几帧换上；没换的时候跟着原版。
- 她的腿比原版短，原版踮脚、伸腿时用 plant() 把身体放低，脚不离地；手臂伸得太长时用 clamp() 收回来。
- 水里的版本从踩水的姿势开始和结束，头发、尾巴、腿用 swim.py 的规则。"""
import fnmatch, functools
import jump, kanim, moods, swim
from operate import *
from moods import SWEAT, TEAR, PUFF, NOTE, ANGER, HEART, FIERCE, STAR, TEARY, DIZZY, SCREAM, TEETH, WAVY, YUM, WHISTLE, CLASP, HIPS, HUG, BELLY, CHEST, FISTS, TEMPLES, CURL
from life import fx, notes, hearts, sweat, look, gulp, shake, sway, hop

# ---------- 手势 ----------
UP = dict(nx=-100., ny=-214., nl=50., nu=50., nb=1., nf=2, fx=128., fy=-212., fl=50., fu=50., fb=-1., ff=2)  # 两手举高
WIDE = dict(nx=-108., ny=-168., nl=48., nu=50., nb=-.6, nf=2, fx=134., fy=-164., fl=48., fu=46., fb=.6, ff=2)  # 张开双臂
CHEEKS = dict(nx=-70., ny=-178., nl=42., nu=40., nb=-1., nf=1, fx=96., fy=-177., fl=42., fu=40., fb=1., ff=1)  # 捧着脸
KNEES = dict(nx=-30., ny=-72., nl=40., nu=48., nb=1., nf=1, fx=46., fy=-70., fl=40., fu=46., fb=-1., ff=1)  # 撑着膝盖
CROSS = P(HUG, na=10., fa=10.); LOW = dict(CLASP)
A = 10 ** 6


def pick(d, sides): return {k: v for k, v in d.items() if k[0] in sides}


def hold(d, a=0, b=0, c=A, e=A, sides='nf', wob=None):
    """换上手势 d：第 a 到 b 帧抬手，c 到 e 帧放下。d 用站姿的坐标；wob(k) 返回叠在上面的小动作 {'nx': …}。"""
    def f(q, n):
        for k, p in enumerate(q):
            u = (ease(a, b, k) if b > a else float(k >= a)) * (1 - ease(c, e, k) if e > c else float(k < c)); w = wob(k) if wob else {}
            if u <= 0: continue
            U = upper(p)
            for s in sides:
                g = at(U, (d[s + 'x'] + w.get(s + 'x', 0.), d[s + 'y'] + w.get(s + 'y', 0.))); m = p['mv' + s]; p['w' + s] = tuple(np.add(p['w' + s], m) * (1 - u) + np.multiply(g, u)); p['mv' + s] = (0., 0.)
                for x in 'lub': p[s + x] += (d[s + x] - p[s + x]) * u
                p['free' + s] = max(p['free' + s], u); p[s + 'a'] = (d.get(s + 'a', 0.) + w.get(s + 'a', 0.)) * u; p['gone' + s] = 0
                if u > .5: p[s + 'f'] = d[s + 'f']; p[s + 'z'] = 2; p[s + 'dir'] = None
    return f


def add_(a=0, b=0, c=A, e=A, wob=None, **d):
    """身体、头、耳朵在第 a 到 b 帧加上 d，c 到 e 帧去掉。wob(k) 是一直在动的部分。"""
    def f(q, n):
        for k, p in enumerate(q):
            u = (ease(a, b, k) if b > a else float(k >= a)) * (1 - ease(c, e, k) if e > c else float(k < c))
            if u > 0: bump(p, **{x: v * u for x, v in d.items()}, ); wob and bump(p, **{x: v * u for x, v in wob(k).items()})
    return f


def bounce(a, b, beats, high=8., both=True):
    """a 到 b 帧之间原地蹦几下，手也跟着起落。"""
    def f(q, n):
        for k in range(a, min(b, n)):
            v = np.pi * (k - a) / (b - a) * beats; u = abs(S(v)); d = max(0., C(2 * v)) ** 3 * pulse(k, a - 4, b + 4); p = q[k]; bump(p, y=-high * u, ky=-high * u, sq=.05 * d - .02 * u, er=9 * u, el=-9 * u, skw=.03 * d, tl=9 * S(2 * v))
            for s in 'nf': p['w' + s] = (p['w' + s][0], p['w' + s][1] - high * u)
    return f


def shape(s, a, b, fr):
    def f(q, n):
        for p in q[a:b]: p[s + 'f'] = fr
    return f


def calm(k_=.6, *keys):
    """原版歪得太厉害的地方收一点：身体和头的角度乘上 k_。"""
    def f(q, n):
        for k, p in enumerate(q):
            u = 1.
            if keys: a, b, c, e = keys; u = ease(a, b, k) * (1 - ease(c, e, k))
            m = 1 - (1 - k_) * u; U = upper(p)
            for x in ('lean', 'rot', 'hr'): p[x] *= m
            V = mul(upper(p), inv(U))
            for s in 'nf': p['w' + s] = at(V, p['w' + s])
    return f


def clap(w=.42, y=-124., a=0, b=0, c=A, e=A):
    """拍手：什么时候合上跟着原版，声音才对得上；手放低到胸前，不挡脸。每拍一下点一下头。"""
    def f(q, n):
        D = np.array([np.hypot(*np.subtract(p['src']['n'][0], p['src']['f'][0])) if p['src']['n'] and p['src']['f'] else 60. for p in q]); lo = D[a:min(c, n)].min(); gap_ = np.clip(D - lo, 0, 70)
        hold(dict(nx=0., ny=y, nl=36., nu=42., nb=1., nf=3, fx=26., fy=y, fl=36., fu=40., fb=-1., ff=3), a, b, c, e, wob=lambda k: dict(nx=-gap_[k] * w, fx=gap_[k] * w, ny=gap_[k] * .1, fy=gap_[k] * .1))(q, n)
        for k, p in enumerate(q): u = (ease(a, b, k) if b > a else 1.) * (1 - ease(c, e, k) if e > c else 1.) * np.exp(-gap_[k] / 14); bump(p, hy=2.5 * u, sq=.02 * u, er=5 * u, el=-5 * u)
    return f


def flap(a, b, c, e, rate=.75, amp=34.):
    """两只手轮流乱挥，找平衡。"""
    return hold(dict(nx=-98., ny=-176., nl=46., nu=50., nb=-.5, nf=2, fx=126., fy=-174., fl=46., fu=48., fb=.5, ff=2), a, b, c, e, wob=lambda k: dict(ny=-amp * S(k * rate), nx=8 * C(k * rate), fy=amp * S(k * rate), fx=8 * C(k * rate)))


def anger(a, b, x=62): return lambda q, n: [p.__setitem__('pop', [*p.get('pop', []), (ANGER, x, -112, (.8 + .14 * S(k * .5)) * ease(a, a + 4, k), 1 - ease(b - 4, b, k), 6 * S(k * .5))]) for k, p in enumerate(q) if a <= k < b]
def sigh(t, s=.9): return fx((PUFF, t, t + 26, 26, -2, 42, 10, s, 0))
def droop(a, b, c, e): return add_(a, b, c, e, er=-16., el=16., ah=-12., hy=3., tl=-12.)
def perk(a, b, c, e): return add_(a, b, c, e, er=11., el=-11., ah=8.)
def tears(*starts): return fx(*[(TEAR, a, a + 20, (-40, 46)[i % 2], -12, (-7, 7)[i % 2], 34, .95, 0) for i, a in enumerate(starts)])


def tail_in(a=0, b=0, c=A, e=A):
    """把尾巴卷到身前抱着。换到身前的那一刻尾巴正好缩在裙子后面。"""
    def f(q, n):
        for k, p in enumerate(q):
            on = (k >= (a + b) // 2) and k < (c + e) // 2
            if on: u = (ease((a + b) // 2, b, k) if b > a else 1.) * (1 - ease(c, (c + e) // 2, k) if e > c else 1.); p.update(tm=1, tf=1); p['tl'] = p['tl'] * .3 + CURL['tl'] - 30 * (1 - u); bump(p, tx=CURL['tx'], ty=CURL['ty']); p['ts'] = .84 * (.55 + .45 * u)
            else: u = (1 - ease(a, (a + b) // 2, k)) if k < (a + b) // 2 or c >= A else ease((c + e) // 2, e, k); p['ts'] *= .5 + .5 * u
    return f


def dead(**d): return P(jump.FLAT, **{**dict(ey=3, mo=6, tl=-52., ts=.92, er=6., el=-6., nx=-22., ny=-108., nl=36., nu=46., nb=1., nf=1, fx=44., fy=-104., fl=36., fu=44., fb=-1., ff=1), **d})
def body(p): return [e for e in fig(p) if e['sym'].startswith('aidupe')]  # 挂点由 props() 补
def lay(p, t=27.): return [dict(e, m=mul((-1, 0, 0, 1, t, 0), e['m'])) for e in body(p)]  # 头朝左躺着，和原版一样


def drop_dead(a=47, up_=56, hit=62):
    """憋死的最后一段：晃两下，向后一仰，啪地躺倒，头发和尾巴跟着弹一下。"""
    def f(q, n):
        p0 = {k: v for k, v in q[a].items() if k in STAND}; F_ = dead(); x1 = 27. - HIP[0] - F_['x'] - HIP[0]
        for k in range(a + 1, n):
            u, v = ease(a, up_, k), ease(up_ - 3, hit, k); w = 1 - ease(a, a + 6, k)
            if k < hit: q[k]['done'] = body(P(p0, x=p0['x'] + (x1 - p0['x']) * ease(a + 2, hit, k), y=p0['y'] + 26 * pulse(k, a, a + 7) - 58 * pulse(k, a + 5, hit + 1) + (F_['y'] - p0['y']) * v, sq=.1 * pulse(k, a, a + 7) - .04 * u, lean=p0['lean'] * w - 10 * u, rot=p0['rot'] * w - 66 * v - 6 * u, hr=p0['hr'] * w - 6 * u, gnd=0, f1=1, f2=1, a1=-14 * u, a2=-34 * u, l1=0., l2=0., er=22 * u, el=-22 * u, ah=20 * u, tl=30 * u, hs=.12 * u, nx=p0['nx'] + (-92. - p0['nx']) * u + 40 * v, ny=p0['ny'] + (-176. - p0['ny']) * u + 30 * v, nl=46., nu=50., nf=2, fx=p0['fx'] + (122. - p0['fx']) * u, fy=p0['fy'] + (-178. - p0['fy']) * u, fl=46., fu=48., ff=2, ey=DIZZY, mo=6))
            else: t = (k - hit) / max(1, n - 1 - hit); d = (1 - t) ** 2; z = 1 - ease(hit, hit + 6, k); q[k]['done'] = lay(dead(nx=-22. - 70 * z, ny=-108. - 68 * z, nl=36. + 10 * z, nf=2 if z > .5 else 1, fx=44. + 14 * z, fy=-104. - 40 * z, fl=36. + 10 * z, ff=2 if z > .5 else 1, sq=.15 * d * C(t * 9), y=F_['y'] - 9 * pulse(t, .15, .6), tl=-52. - 26 * d * C(t * 8), er=6. + 14 * d, el=-6. - 14 * d, ah=18 * d * C(t * 9), ey=DIZZY if k < hit + 3 else 3))
    return f


def lie_dead(q, n):
    for p in q: p['done'] = lay(dead())


# ---------- 第一步之后的修正 ----------
def sole(leg_): fr, m = leg_; ex, ey = SOLE[fr]; return max(m[1] * (ex + u) + m[3] * (ey + 14) + m[5] for u in (-10, 20))


def plant(q):
    """原版踮脚、把腿拉长时，她的腿不够长：整个人放低，脚还踩在地上。原版自己跳起来的地方不管。"""
    G = []
    for p in q: g = [sole(r) - sole(m) for r, m in zip(p['src'].get('legs', ()), p['legs']) if sole(r) > -14]; G.append(max(0., min(g)) if g else 0.)
    for p, g in zip(q, smooth(G, 2) if len(q) > 4 else G):
        p['y'] += g; p['ky'] += g
        for s in 'nf': p['w' + s] = (p['w' + s][0], p['w' + s][1] + g)


def clamp(q, far=1.12):
    """手臂最多拉长这么多。"""
    for p in q:
        if not p['shown']: continue
        for s in 'nf':
            o = at(upper(p), SIDE[s][0]); d = np.subtract(p['w' + s], o); L = float(np.hypot(*d)); top = (p[s + 'u'] + p[s + 'l']) * far
            if L > top: p[s + 'l'] = min(50., p[s + 'l'] + (L - top)); top = (p[s + 'u'] + p[s + 'l']) * far; p['w' + s] = tuple(o + d * min(1., top / L))


def wet(q, n, cyc):
    """在水里：腿一前一后地踩水，头发和尾巴漂着。开头和结尾正好是踩水的第 0 帧。"""
    beats = max(1, round(n / 37))
    for k, p in enumerate(q):
        w = TAU * k / (n if cyc else max(1, n - 1)) * beats; p.update(f1=1, f2=1); bump(p, skw=.05 + .04 * S(w) + .01, skh=.03 * S(w - .7), hs=.04 * S(w - .8)); p['hl'] += -.1 + .03 * S(w - .4); p['ha'] += 5 + 3 * S(w - .7) - damp(p['rot'] + p['lean']); p['tl'] += -10 + 15 * S(w - .5) - p['rot']; B = mul((1, 0, 0, 1, p['x'], p['y']), about(HIP, p['rot'])); p['legs'] = []
        for m0, a, l in zip(LEGS, (17 * S(w + .5), -17 * S(w + .5)), (5 * S(w), -5 * S(w))): p['legs'].append((1, mul(B, mul((1, 0, 0, 1, m0[4], m0[5] - l), mul(rot(a), (*m0[:4], 0, 0))))))


def bubble_up(*starts, life=24):
    """水里：头两边冒出一串气泡，往上漂。"""
    def f(q, n):
        for i, a in enumerate(starts):
            x0, y0 = at(head_m(q[min(a, n - 1)]), ((80., -40.), (-82., -46.), (70., -10.))[i % 3])
            for k in range(a, min(n, a + life)): u = (k - a) / life; p = q[k]; p['bb'] = p.get('bb', []) + [(x0 + 5 * S(k * .5 + i), y0 - 78 * u, .75 * (1., .7, .85)[i % 3] * (.5 + .5 * ease(0, .3, u)), ease(0, .12, u) * (1 - ease(.75, 1, u)))]
    return f


# ---------- 第二步：每一段的表演 ----------
def waving(a, b, c, e, x=116., y=-186., amp=15., rate=.62, wrist=22.):
    """远侧的手举起来挥。"""
    return hold(dict(fx=x, fy=y, fl=42., fu=46., fb=.7, ff=2), a, b, c, e, 'f', lambda k: dict(fx=amp * S((k - b) * rate), fa=wrist * S((k - b) * rate), fy=-3 * abs(S((k - b) * rate))))


def side_bend(q, n):
    """早操：往右弯、往左弯，举起一只手，另一只叉着腰。"""
    hold(pick({**UP, 'nx': -84., 'ny': -224.}, 'n'), 104, 114, 134, 144, 'n')(q, n); hold(pick(HIPS, 'f'), 104, 114, 134, 144, 'f')(q, n)
    hold(pick({**UP, 'fx': 112., 'fy': -222.}, 'f'), 142, 152, 178, 187, 'f')(q, n); hold(pick(HIPS, 'n'), 142, 152, 178, 187, 'n')(q, n)


STRETCH = chain_(calm(.55, 104, 114, 178, 187), hold({**FISTS, 'nf': 0, 'ff': 0}, 5, 12, 17, 24), hold({**UP, 'nf': 0, 'ff': 0, 'nx': -76., 'ny': -236., 'fx': 138., 'fy': -226.}, 16, 26, 48, 60, wob=lambda k: dict(ny=2 * S(k * 1.4), fy=2 * S(k * 1.4 + 1))), side_bend, add_(18, 28, 46, 58, hr=-5., er=14., el=-14., ah=10., tl=16.),
                 look((4, 18, 6, 5), (18, 26, 4, 6), (26, 50, 4, SCREAM), (50, 62, TEARY, 6), (62, 104, 6, 8), (72, 76, 2, 8), (92, 96, 2, 8), (104, 146, 4, 7), (146, 180, 4, 7), (180, 186, 5, 1)), droop(62, 72, 96, 106), fx((TEAR, 40, 62, -42, -14, -4, 26, .9, 0), (TEAR, 44, 66, 48, -14, 4, 26, .8, 0)))
RETCH = chain_(calm(.6, 44, 58, 86, 98), calm(.62, 90, 100, 146, 158), add_(92, 100, 140, 150, y=-8.), hold(BELLY, 6, 14, 42, 52), hold(CHEST, 46, 56, 86, 94), hold(BELLY, 90, 98, 140, 150), look((6, 32, DIZZY, WAVY), (32, 46, 4, 7), (46, 92, 4, SCREAM), (92, 116, TEARY, YUM), (116, 128, 4, WAVY), (128, 142, 4, YUM), (142, 158, TEARY, WAVY), (158, 171, 4, WAVY), (171, 175, 6, 5), (175, 177, 0, 0)),
               droop(8, 16, 158, 172), shake(34, 46, 1.6), shake(54, 90, 2.), shake(100, 140, 1.2))
DUSTING = chain_(look((4, 11, 2, 8), (11, 40, STAR, 6), (40, 82, 5, 1), (56, 68, 5, 6)), perk(10, 16, 38, 46))
SORE = chain_(calm(.7, 12, 18, 34, 42), hold(pick({**UP, 'fx': 116., 'fy': -210.}, 'f'), 12, 20, 32, 40, 'f'), hold(pick({**HIPS, 'nx': -38., 'ny': -96., 'nf': 1}, 'n'), 10, 18, 70, 77, 'n'), look((7, 12, 1, WAVY), (12, 40, 4, WAVY), (40, 46, 4, SCREAM), (46, 70, 4, TEETH), (70, 76, TEARY, 5)), startle(14, 42), shake(44, 70, 1.3), droop(42, 50, 68, 76))
THUMB = chain_(look((5, 14, 1, 1), (14, 54, 5, 6), (54, 62, 5, 1)), hold(dict(fx=112., fy=-168., fl=42., fu=44., fb=.8, ff=6), 6, 16, 52, 60, 'f', lambda k: dict(fy=-5 * pulse(k, 16, 24) - 5 * pulse(k, 32, 40))), hold(pick(HIPS, 'n'), 6, 14, 52, 60, 'n'), perk(12, 18, 50, 58), add_(12, 18, 50, 58, hr=5., wob=lambda k: dict(tl=10 * S(k * .4))))
PUMP = chain_(look((0, 9, 2, 8), (9, 14, 4, 5), (14, 31, 5, SCREAM), (31, 40, 5, 6), (40, 44, 5, 1), (44, 46, 0, 0)), hold(dict(nx=-88., ny=-222., nl=50., nu=50., nb=-1., nf=0), 8, 14, 30, 38, 'n', lambda k: dict(ny=-5 * S((k - 14) * .8) * pulse(k, 12, 32))), hold(dict(fx=66., fy=-134., fl=32., fu=36., fb=1., ff=0), 6, 13, 30, 38, 'f'), perk(11, 15, 30, 38), startle(13), add_(12, 15, 30, 37, tl=14.))

ACTS = {
    'cheer': {'cheer_pre': chain_(hold(FISTS, 3, 9), look((0, 5, 1, 1), (5, 19, 5, 6)), perk(4, 12, A, A)),
              'cheer_loop': chain_(calm(.45), hold(FISTS), hold(UP, 0, 7, 35, 42, wob=lambda k: dict(nx=7 * S(k * .7), fx=7 * S(k * .7), na=14 * S(k * .7), fa=-14 * S(k * .7))), bounce(6, 38, 3, 13.), look((0, 4, 5, 6), (4, 40, 5, SCREAM), (40, 55, 5, 6)), perk(0, 0, A, A)),
              'cheer_pst': chain_(hold(FISTS, 0, 0, 1, 6), look((0, 6, 5, 1), (6, 8, 1, 1)), perk(0, 0, 0, 6))},
    'clapcheer': {'clapcheer_pre': chain_(calm(.6), clap(a=3, b=10), look((0, 12, 5, 6))), 'clapcheer_loop': chain_(calm(.6), clap(), look((0, 41, 5, 6)), add_(wob=lambda k: dict(tl=11 * S(TAU * k / 41 * 2))), hearts(4, 14)), 'clapcheer_pst': chain_(calm(.6), clap(c=1, e=6), look((0, 7, 5, 1)))},
    'cringe': {'cringe_pre': chain_(hold(TEMPLES, 5, 11), look((0, 6, 1, 5), (6, 15, 4, TEETH)), startle(7)), 'cringe_loop': chain_(hold(TEMPLES), look((0, 20, 4, TEETH)), shake(0, 20, 1.3, TAU / 5), droop(0, 0, A, A)),
               'cringe_pst': chain_(hold(TEMPLES, 0, 0, 6, 15), look((0, 7, 4, TEETH), (7, 13, 6, WAVY), (13, 19, 6, 5)), droop(0, 0, 8, 18))},
    'disappointed': {'disappointed_pre': chain_(hold(HIPS, 10, 18), look((3, 14, 1, 5), (14, 24, 6, 4)), droop(12, 22, A, A)), 'disappointed_loop': chain_(hold(HIPS), look((0, 30, 6, 4)), droop(0, 0, A, A), add_(wob=lambda k: dict(hr=3.5 * S(TAU * k / 30 * 2), tl=7 * S(TAU * k / 30)))),
                     'disappointed_pst': chain_(hold(HIPS, 0, 0, 4, 12), look((0, 10, 2, 5), (10, 30, 6, 4), (30, 35, 0, 5)), droop(0, 0, 26, 36), sigh(9))},
    'productive': {'productive': PUMP},
    'react_concern': {'react': chain_(hold(CHEST, 5, 14, 60, 70, wob=lambda k: dict(ny=1.5 * S(k * .5), fy=-1.5 * S(k * .5))), look((5, 66, TEARY, WAVY), (30, 33, 2, WAVY), (66, 112, TEARY, 5), (86, 98, TEARY, 4)), droop(6, 16, 104, 114), sweat(16, 40), add_(8, 16, 60, 70, wob=lambda k: dict(hr=3 * S(k * .18), tl=4 * S(k * .3))))},
    'react_contaminated_food': {'react': chain_(RETCH, sweat(12, 26, 148))},
    'react_fingerguns': {'react': chain_(look((4, 12, 1, 1), (12, 50, 5, 1), (18, 23, 5, 6), (38, 44, 5, 6), (50, 56, 1, 1)), perk(10, 15, 48, 55), add_(10, 15, 48, 55, hr=-3., wob=lambda k: dict(tl=11 * S(k * .45))))},
    'react_floor_missing': {'react': chain_(flap(6, 11, 32, 40), calm(.8), look((3, 7, 1, 5), (7, 32, 1, SCREAM), (24, 32, 4, SCREAM), (32, 40, TEARY, 6), (40, 46, 6, 5)), startle(7), sweat(10, 24), shake(9, 34, 2.4, 1.1), sigh(36, .8))},
    'react_morning_stretch': {'react': chain_(STRETCH)},
    'react_mourning': {'working_pre': chain_(calm(.7), hold(LOW, 5, 14, 42, 50), look((3, 54, TEARY, 4), (24, 28, 2, 4), (40, 54, TEARY, WAVY)), hold(CHEEKS, 44, 53, wob=lambda k: dict(nf=0)), droop(5, 16, A, A), tears(30)),
                       'working_loop': chain_(calm(.7), hold({**CHEEKS, 'nf': 0, 'ff': 0}, wob=lambda k: dict(nx=4 * S(TAU * k / 67 * 4), ny=4 * C(TAU * k / 67 * 4) - 4, fx=-4 * S(TAU * k / 67 * 4), fy=4 * C(TAU * k / 67 * 4) - 4)), look((0, 67, 4, WAVY), (18, 34, TEARY, WAVY), (50, 62, TEARY, 4)), droop(0, 0, A, A), add_(wob=lambda k: dict(sq=.018 * S(TAU * k / 67 * 8), hy=1.5 * S(TAU * k / 67 * 8))), tears(2, 14, 26, 38, 46)),
                       'working_pst': chain_(calm(.7), hold({**CHEEKS, 'nf': 0, 'ff': 0}, 0, 0, 22, 33, wob=lambda k: dict(nx=6 * S(k * .5) * ease(0, 6, k), fx=-6 * S(k * .5) * ease(0, 6, k))), look((0, 8, 4, WAVY), (8, 26, 4, 5), (26, 38, TEARY, 8), (38, 42, 1, 8)), droop(0, 0, 28, 42))},
    'react_pip': {'hug_dupe_pre': chain_(hold(WIDE, 2, 8, 21, 25, wob=lambda k: dict(ny=4 * S(k * .8), fy=4 * S(k * .8))), look((2, 26, STAR, 6)), perk(3, 8, 22, 27), hearts(5, 11)), 'hug_dupe_loop': chain_(groove(4, 1., 2.5, 13.), hearts(4, 20, 26)), 'hug_dupe_pst': chain_(look((13, 28, 5, 6), (28, 34, 5, 1)), add_(14, 18, 28, 34, wob=lambda k: dict(tl=10 * S(k * .5))))},
    'react_research_complete': {'react': chain_(DUSTING, hold(UP, 10, 14, 38, 44, wob=lambda k: dict(nx=6 * S(k * .6), fx=6 * S(k * .6))), bounce(14, 38, 2, 11.), clap(a=40, b=46, c=76, e=84), hearts(16, 24))},
    'react_shock': {'react': chain_(startle(3), look((2, 11, 4, TEETH), (11, 18, 1, SCREAM), (18, 20, TEARY, 5)), shake(2, 14, 2.6, 2.3), perk(2, 5, 14, 20), add_(2, 5, 14, 20, skw=.06, hl=-.08, tl=20.))},
    'react_singer': {'react': chain_(calm(.7), hold(CHEST, 4, 12, 20, 28), hold({**WIDE, 'ny': -152., 'fy': -150.}, 20, 29, 56, 64, wob=lambda k: dict(ny=5 * S(k * .4), fy=-5 * S(k * .4))), look((2, 14, 2, 8), (14, 24, 5, 6), (24, 58, 5, SCREAM), (58, 66, 5, 1)), notes(14, 30, 34), notes(24, 40, side=-1, x=80), perk(18, 26, 54, 62), add_(30, 38, 54, 62, wob=lambda k: dict(hr=4 * S(k * .4), tl=10 * S(k * .4))))},
    'react_sore_back': {'react': chain_(SORE, sweat(18, 46), sigh(68, .8))},
    'react_thumbsup': {'react': THUMB},
    'react_wave': {'react': chain_(waving(5, 13, 46, 57), look((4, 12, 1, 1), (12, 50, 5, 6), (50, 58, 5, 1)), perk(8, 14, 46, 56), bounce(12, 44, 3, 6.), add_(8, 14, 46, 56, hr=4.))},
    'react_wave_shy': {'react': chain_(waving(6, 14, 42, 51, 88., -146., 8., .8, 16.), hold({**pick(CLASP, 'n'), 'nx': 14., 'ny': -96.}, 4, 12, 44, 52, 'n'), look((4, 50, 5, 8), (22, 30, 1, 8)), add_(6, 14, 42, 52, hr=7., hy=3., lean=-2., er=-9., el=9., wob=lambda k: dict(tl=6 * S(k * .4))), hearts(16))},
    'emotes_default': {'emote_depressed': chain_(hold({**KNEES, 'nx': -46., 'ny': -96., 'fx': 56., 'fy': -92.}, 10, 20, 40, 50), look((6, 14, 0, 5), (14, 46, 6, 4), (28, 34, 2, 5), (46, 53, 6, 5)), droop(10, 22, 42, 54), add_(12, 22, 40, 50, hr=4., hy=3., sq=.03), sigh(27, 1.)),
                       'death_freeze_trans': chain_(hold(HUG), tail_in(), look((0, 34, TEARY, TEETH), (14, 34, 4, TEETH)), droop(0, 0, A, A), shake(0, 40, 1.8, 2.4), fx((PUFF, 2, 24, 26, -4, 44, -16, .95, 0))),
                       'death_suffocation': chain_(hold(CHEST, 3, 9, 14, 20), hold(CHEST, 34, 41, 46, 50), look((3, 14, 4, 7), (14, 36, TEARY, SCREAM), (24, 30, 4, 7), (36, 47, DIZZY, 7), (47, 70, DIZZY, 6)), shake(4, 46, 1.4), sweat(6, 20), droop(30, 44, A, A), drop_dead()),
                       'dead_on_back': lie_dead,
                       'breathe_pre': chain_(hold(KNEES, 1, 8), look((0, 2, 4, 7), (2, 10, 4, SCREAM))), 'breathe_loop': chain_(hold(KNEES), look((0, 13, TEARY, SCREAM), (13, 26, 4, 6)), add_(wob=lambda k: dict(sq=.035 * S(TAU * k / 13), hy=3 * S(TAU * k / 13), y=1.5 * S(TAU * k / 13))), droop(0, 0, A, A), fx((PUFF, 3, 24, 26, -2, 40, 0, .85, 0))),
                       'breathe_pst': chain_(hold(KNEES, 0, 0, 2, 9), look((0, 5, TEARY, 6), (5, 12, 6, 5)), droop(0, 0, 4, 13)),
                       'entombed_floor': chain_(flap(0, 0, A, A, TAU / 16, 20.), look((0, 8, 4, TEETH), (8, 16, 1, 5)), add_(wob=lambda k: dict(hr=4 * S(TAU * k / 16), sq=.02 * S(TAU * k / 8)))),
                       'entombed_ceiling': chain_(flap(0, 0, A, A, TAU / 16, 16.), look((0, 16, 4, TEETH)), add_(hy=4., wob=lambda k: dict(tl=14 * S(TAU * k / 16), hr=2 * S(TAU * k / 8))))}}
# 聊天：嘴交给游戏，它会跟着说话动。这里只换眼睛和手势
ACTS['generic_convo'] = {
    'idle': add_(wob=lambda k: dict(tl=7 * S(TAU * k / 35), er=2 * S(TAU * k / 35), el=-2 * S(TAU * k / 35))),
    'happy1': chain_(look((26, 42, 5, None)), add_(4, 10, 36, 44, wob=lambda k: dict(hr=3 * S(k * .45), tl=10 * S(k * .45)))),
    'happy2': chain_(hold({**WIDE, 'nx': -84., 'ny': -142., 'fx': 110., 'fy': -140.}, 6, 13, 36, 44, wob=lambda k: dict(ny=-5 * abs(S(k * .35)), fy=-5 * abs(S(k * .35)))), look((12, 24, 5, None)), add_(8, 14, 34, 42, wob=lambda k: dict(hr=5 * S(k * .3)))),
    'happy3': chain_(calm(.7), hold(HIPS, 2, 8, 28, 37), look((6, 34, 5, None)), add_(6, 10, 26, 34, wob=lambda k: dict(sq=.02 * S(k * .95), hy=2 * S(k * .95), tl=10 * S(k * .5))), perk(6, 10, 28, 36)),
    'happy4': chain_(waving(4, 11, 26, 35, 112., -168., 12., .7), look((8, 30, 5, None)), perk(6, 11, 26, 34)),
    'happy5': chain_(hold({**CHEST, 'nx': 2., 'fx': 24., 'na': -30., 'fa': -30., 'nf': 3, 'ff': 3}, 4, 12, 38, 46), look((10, 40, STAR, None)), bounce(12, 40, 3, 6.), hearts(12, 22), add_(10, 14, 38, 44, wob=lambda k: dict(hr=5 * S(k * .33)))),
    'happy6': chain_(hold(FISTS, 3, 9, 34, 42), look((4, 40, 5, None)), bounce(6, 38, 4, 12.), perk(4, 9, 34, 42)),
    'happy7': chain_(look((6, 26, 5, None)), hold(dict(fx=104., fy=-182., fl=42., fu=44., fb=.8, ff=5), 3, 9, 23, 29, 'f', lambda k: dict(fy=-5 * abs(S(k * .4)))), hold(pick(HIPS, 'n'), 3, 9, 22, 28, 'n'), add_(5, 10, 22, 28, hr=-4., wob=lambda k: dict(tl=9 * S(k * .5)))),
    'happy8': chain_(hold(CHEEKS, 3, 10, 29, 36), look((6, 33, 5, None)), add_(6, 11, 28, 35, wob=lambda k: dict(hr=7 * S((k - 6) * .42), x=2.5 * S((k - 6) * .42), tl=11 * S(k * .42))), hearts(9, 5)),
    'unhappy1': chain_(calm(.8), look((3, 26, TEARY, None), (26, 44, FIERCE, None)), droop(4, 10, 24, 32), add_(28, 32, 40, 46, wob=lambda k: dict(hr=4 * S(k * .8)))),
    'unhappy2': chain_(hold(FISTS, 3, 9, 28, 36, wob=lambda k: dict(ny=5 * S(k * .9), fy=5 * S(k * .9))), look((3, 34, FIERCE, None)), anger(8, 32), perk(4, 8, 28, 36), add_(6, 9, 28, 34, hy=2., wob=lambda k: dict(tl=14 * S(k * .7)))),
    'unhappy3': chain_(calm(.7), hold({**KNEES, 'nx': -46., 'ny': -96., 'fx': 56., 'fy': -92.}, 5, 12, 32, 41), look((3, 42, 6, None)), droop(4, 12, 34, 43), sigh(14)),
    'unhappy4': chain_(calm(.8), hold(CROSS, 2, 8, 25, 33), look((3, 30, 2, None)), add_(4, 9, 26, 33, wob=lambda k: dict(tl=12 * S(k * .8)))),
    'unhappy5': chain_(calm(.8), hold(dict(fx=52., fy=-146., fl=38., fu=36., fb=1., ff=5), 3, 10, 14, 24, 'f'), hold({**WIDE, 'ny': -146., 'fy': -142.}, 16, 25, 38, 46), look((3, 18, TEARY, None), (18, 44, FIERCE, None)), startle(20), anger(21, 42)),
    'unhappy6': chain_(calm(.8), hold(HIPS, 4, 10, 34, 43), look((5, 40, 2, None)), add_(8, 12, 32, 40, wob=lambda k: dict(hr=6 * S(k * .5)))),
    'unhappy7': chain_(hold({**CHEEKS, 'nf': 0, 'ff': 0, 'nx': -56., 'ny': -160., 'fx': 82., 'fy': -159.}, 3, 10, 32, 41), look((3, 38, TEARY, None)), droop(4, 10, 32, 41), tears(12, 18), add_(6, 11, 32, 40, wob=lambda k: dict(hr=2.5 * S(k * .5)))),
    'unhappy8': chain_(hold({**UP, 'ny': -196., 'fy': -194., 'nf': 0, 'ff': 0}, 3, 9, 29, 37, wob=lambda k: dict(ny=8 * S(k * .9), fy=-8 * S(k * .9))), look((3, 35, FIERCE, None)), anger(7, 33), add_(5, 9, 28, 35, wob=lambda k: dict(hr=3 * S(k * .9), tl=14 * S(k * .7))))}
ACTS.update({  # 水里：汗和眼泪换成气泡
    'clapcheer_swim': {'clapcheer_pre': chain_(calm(.6), clap(a=8, b=14), look((1, 16, 5, 6))), 'clapcheer_loop': chain_(calm(.6), clap(), look((0, 41, 5, 6)), bubble_up(4, 14, life=22)), 'clapcheer_pst': chain_(calm(.6), clap(c=1, e=6), look((0, 7, 5, 1)))},
    'productive_swim': {'productive': chain_(PUMP, bubble_up(13, 16, 20))},
    'react_contaminated_food_swim': {'react': chain_(RETCH, bubble_up(34, 47, 52, 60, 100, 104, 130))},
    'react_morning_stretch_swim': {'react': chain_(STRETCH, bubble_up(28, 33, 38, 150))},
    'react_research_complete_swim': {'react': chain_(look((10, 23, 4, 7), (23, 48, STAR, 6), (48, 88, 5, 1), (62, 74, 5, 6)), hold(FISTS, 12, 18, 20, 26), hold(UP, 21, 27, 44, 52, wob=lambda k: dict(nx=6 * S(k * .6), fx=6 * S(k * .6))), clap(a=48, b=54, c=82, e=90), perk(20, 26, 44, 52), bubble_up(23, 26, 31))},
    'react_sore_back_swim': {'react': chain_(SORE, bubble_up(42, 46))},
    'react_thumbsup_swim': {'react': chain_(THUMB, bubble_up(16, 30))},
    'react_wave_swim': {'react': chain_(waving(6, 14, 54, 65), look((4, 12, 1, 1), (12, 58, 5, 6), (58, 66, 5, 1)), perk(8, 14, 54, 64), add_(8, 14, 54, 64, hr=4.), bubble_up(16, 36))}})
NAMES = list(ACTS); D = 'anim_emotes_default'
CYC = ('cyc', 'cyc')
LINKS = {'emotes_default': {'emote_depressed': ('stand', 'stand'), 'death_freeze_trans': ('own', 'own'), 'death_suffocation': ('stand', 'own'), 'dead_on_back': CYC, 'breathe_pre': ('stand', 'breathe_loop'), 'breathe_loop': CYC, 'breathe_pst': ('breathe_loop', 'stand'), 'entombed_floor': CYC, 'entombed_ceiling': CYC}}


def settle(q, goal, w, end):
    """meet() 之前先把整个人连手一起挪到 goal 的位置，这样站好时手正好垂在身边。"""
    e = len(q) - 1 if end else 0; w = min(w, len(q) - 1); d = goal['x'] - q[e]['x'], goal['y'] - q[e]['y']
    if q[e]['mir'] == goal['mir'] and max(map(abs, d)) < 25:
        for i, p in enumerate(q):
            t = abs(i - e)
            if t > w or p['mir'] != goal['mir']: continue
            u = 1 - ease(0, w, t); p['x'] += d[0] * u; p['y'] += d[1] * u
            for s in 'nf': p['w' + s] = (p['w' + s][0] + d[0] * u, p['w' + s][1] + d[1] * u)
    meet(q, goal, w, end)


def build(name):
    """一个文件的全部动作：{动作名: [每帧元素]}。和 operate.machine() 的步骤一样，多了 plant、clamp 和水里的处理。"""
    van = {k: v[1] for k, v in kanim.load_anim('anim_' + name).items() if any(e['sym'] == 'torso' for f in v[1] for e in f)}; link = LINKS.get(name) or ({k: ('stand', 'stand') for k in van} if name == 'generic_convo' else links(van)); swims = name.endswith('_swim'); home = P(swim.T0, done=1) if swims else STAND
    ps = {k: to_params(trace(van[k])) for k in link}; acts = ACTS[name]
    for k, q in ps.items():
        n = len(q); cyc = link[k] == CYC; faces(q)
        if not swims: plant(q)
        for pat, fn in acts.items():
            if fnmatch.fnmatch(k, pat): fn(q, n)
        if name == 'generic_convo':
            for p in q: p['ey'] = 0 if p['ey'] == 4 else p['ey']  # 原版开头结尾眨的那一下，她画成用力闭眼太重了，交给游戏
        reveal(q, cyc); clamp(q); soften(q, cyc)
        if swims: wet(q, n, cyc)
        ground(q)
    for k, q in ps.items():
        a, b = link[k]
        if a == 'cyc': continue
        g = lambda t, i: home if t == 'stand' else ps[t][i]
        if a != 'own': settle(q, g(a, -1 if 'pst' in k else 0), 7, False)
        if b != 'own': settle(q, g(b, 0), 7, True)
    o = {}
    for k, q in ps.items():
        o[k] = []
        if k == 'death_freeze_trans': o.update(frozen(q)); continue
        for p in q: e = compose(p); o[k].append(e + [E('bubble', 0, (s, 0, 0, s, x - 16 * s, y + 16 * s), al) for x, y, s, al in p.get('bb', ())])
    return o


def frozen(q):
    """冻死：抱着尾巴发抖，白光一闪，冻在一块冰里。原版这里换成一块画着原版小人脸的冰，她要用自己的。"""
    at_ = next(k for k, p in enumerate(q) if not p['shown']); p = q[at_ - 1]; stiff = [e for e in compose(p) if e['sym'].startswith('aidupe') and e['sym'] != 'aidupe_fx']; at0 = (1.06, 0, 0, 1, p['x'] + 27, 3); ice = [E('ice', 0, at0)]
    return {'death_freeze_trans': [compose(x) if k < at_ else [E('ice', 1, at0, .92 * (1 - (k - at_) / 5))] * (k < at_ + 5) + ice + stiff for k, x in enumerate(q)], 'death_freeze_solid': [ice + stiff] * 10}


def buried(n=36):
    """整个人被埋住，只露出头：左右看看，使劲往外拱两下。"""
    o = []
    for k in range(n):
        w = TAU * k / n; a = ease(3, 7, k) - ease(13, 18, k); b = pulse(k, 18, 26) + pulse(k, 26, 34); p = P(STAND, hr=-7 * a + 4 * S(k * 1.3) * b, hx=-4 * a, hy=-3 * b, er=9 * b - 6, el=-9 * b + 6, ah=10 * S(k * 1.3 - 1) * b, ha=2 * S(w), ey=4 if b > .2 else 2 if k in (10, 11, 12) else 1, mo=7 if b > .2 else 5, sq=0.)
        o.append([e for e in fig(p) if e['sym'] in ('aidupe_head', 'aidupe_ahoge', 'aidupe_ear', 'aidupe_eyes', 'aidupe_mouth', 'aidupe_hair') or e['sym'].startswith('snapto')])
    return o


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    o = {('anim_' + n, k): v for n in NAMES for k, v in build(n).items()}; b = buried(); o[D, 'entombed_total'] = [e + motion.extras(D, 'entombed_total', i, len(b), e) for i, e in enumerate(b)]; return o
