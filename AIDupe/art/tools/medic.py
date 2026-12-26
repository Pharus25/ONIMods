"""单独设计的动作：医疗和受伤（挨打、呕吐、打喷嚏、咳嗽、眼睛难受、取暖、倒地、溺水、急救、背伤员、安葬，以及病床、治疗椅、按摩床、制药）。

只做游戏真的会播放的。做法和 emotes.py、operate.py 一样，表演写在 ACTS 里。不同的是：
- 倒地、被抬着、躺着等人救的这些，姿势从头摆过（down()、carried()），人是左右翻过来躺的，头朝左，和原版一样。
- 呕吐物、喷嚏沫按她的嘴重新对位置（at_mouth()、barf()）。"""
import fnmatch, functools
import jump, kanim, swim
from operate import *
from moods import SWEAT, TEAR, PUFF, FIERCE, STAR, TEARY, DIZZY, SCREAM, TEETH, WAVY, YUM, WHISTLE, HIPS, BELLY, CHEST, FISTS
from life import fx, notes, hearts, sweat, look, gulp, shake, sway, hop, puffs
from emotes import A, UP, WIDE, CHEEKS, pick, hold, add_, bounce, calm, flap, droop, perk, sigh, tears, dead, body, lay, plant, sole, clamp, wet, bubble_up, settle, CYC

MOUTH = (1., -5.)  # 她的嘴在头的坐标里的位置
RUB = {**CHEEKS, 'nf': 0, 'ff': 0, 'ny': -184., 'fy': -183.}  # 两只小拳头揉眼角，不挡住眼睛
COUGH = dict(fx=58., fy=-150., fl=36., fu=36., fb=1., ff=0)  # 拳头挡在嘴边


# ---------- 道具对准她的嘴 ----------
def warp(p, syms, M): p['warp'] = {**p.get('warp', {}), **{s: M for s in syms}}


def at_mouth(i, *syms, dx=0., dy=0., src=None):
    """第 i 帧她的嘴和原版的嘴差多少，这些道具就整段挪多少。src 是道具从哪一点喷出来（世界坐标），没写就按原版的头算。"""
    def f(q, n):
        p = q[i]; d = np.subtract(at(head_m(p), MOUTH), src or at(p['src']['hm'], (22, -18)))
        for p in q: p['hold'] = 0.; warp(p, syms, (1, 0, 0, 1, d[0] + dx, d[1] + dy))
    return f


ENDS = {0: (8, -184), 1: (12, -190), 2: (14, -180), 3: (62, -160)}  # 刚吐出来的几帧：呕吐物和嘴相接的那一点


def barf(a=0, b=A, top=-206., x0=88.):
    """呕吐物：上端对准她的嘴，下端还落在地上；用手擦掉的那几帧跟着她的手。"""
    def f(q, n):
        for p in q[a:b]:
            p['hold'] = 0.; x, y = at(head_m(p), MOUTH); s = (y - 4) / top; warp(p, ('fx_barf', 'fx_drips'), (1, 0, 0, s, x - x0, 0)); warp(p, ('fx_splash',), (1, 0, 0, 1, x - x0, 0))
            for e in p['src']['orig']:
                if e['sym'] != 'fx_barf_ends': continue
                if e['frame'] in ENDS: tx, ty = ENDS[e['frame']]; s = (30 - y) / (30 - ty); warp(p, ('fx_barf_ends',), (1, 0, 0, s, x - tx, 30 * (1 - s)))
                elif e['frame'] < 8: warp(p, ('fx_barf_ends',), (1, 0, 0, s, x - x0, 0))
                else: p['hold'] = 90.
    return f


def grounded(a, b, c, e, hop_=.2):
    """原版咳得四脚腾空；她的腿短，把她放回地上，只留一点点跳起来的感觉。"""
    def f(q, n):
        G = [max(0., -4 - max(map(sole, p['legs']))) * (1 - hop_) if p['legs'] else 0. for p in q]
        for k, (p, g) in enumerate(zip(q, smooth(G, 1))):
            g = float(g) * ease(a, b, k) * (1 - ease(c, e, k)); p['y'] += g; p['ky'] += g
            for s in 'nf': p['w' + s] = (p['w' + s][0], p['w' + s][1] + g)
    return f


def without(*syms): return lambda q, n: [p.__setitem__('drop', syms) for p in q]


def jolts(*at_, amp=1.):
    """咳一下、按一下：整个人猛地一缩。"""
    def f(q, n):
        for t in at_:
            for k in range(max(0, t - 1), min(n, t + 9)): u = np.exp(-max(0, k - t) / 2.6) * (1. if k >= t else .4) * amp; bump(q[k], hr=5 * u, hy=4 * u, sq=.05 * u, er=-9 * u, el=9 * u, ah=-10 * u, tl=13 * u)
    return f


# ---------- 躺倒、被抬着 ----------
FAINT = dict(ey=DIZZY, mo=WAVY, nx=-34., ny=-92., nl=34., nu=48., nb=1., nf=1, fx=66., fy=-126., fl=34., fu=44., fb=-1., ff=2)  # 晕过去：一只手搭在肚子上，一只手摊开
WAIL = dict(nx=-104., ny=-150., nl=46., nu=48., nb=.5, fx=-66., fy=-118., fl=48., fu=46., fb=-.5)  # 躺着往上伸手求救
SOFT_ = [k for k in STAND if k not in DISCRETE]
def blend(a, b, u, first=None): return {**(a if (u < .5 if first is None else first) else b), **{k: a[k] + (b[k] - a[k]) * u for k in SOFT_}}


def lying(k, n, dead_=False, breath=2, up_=None, wet_=False, **d):
    """躺在地上的第 k 帧。up_ 是伸手求救的四个帧号。"""
    w = TAU * k / n * breath; p = dead(**{**({} if dead_ else FAINT), **d})
    if dead_: return p
    p = add(p, sq=.02 * S(w), hr=1.6 * S(w - .5), tl=3.5 * S(w - 1), ah=3 * S(w - 1.2), er=2.5 * S(w - .8), el=-2.5 * S(w - .8))
    if up_:
        a, b, c, e = up_; u = ease(a, b, k) * (1 - ease(c, e, k)); r = S((k - a) * .42) * u
        for x, v in WAIL.items(): p[x] += (v - p[x]) * u
        p = add(p, ny=13 * r, nx=-6 * u * abs(S((k - a) * .42)), fy=-13 * r, hr=-5 * u + 2 * r, y=-3 * u, a1=-9 * r, a2=9 * r, er=9 * u, el=-9 * u, tl=10 * r)
        if u > .35: p.update(ey=4 if (k // 11) % 3 else TEARY, mo=SCREAM, nf=2, ff=2)
    return p


def laid(p): return dict(done=lay(p), hold=0.)


def down(**d):
    def f(q, n):
        for k, p in enumerate(q): p.update(laid(lying(k, n, **d)))
    return f


def collapse(a, up_, hit, end, p0=None):
    """晃一下，向后一仰，啪地躺倒，弹一下，头发和尾巴跟着晃。end 是最后躺着的姿势。"""
    def f(q, n):
        s = {**(p0(q) if callable(p0) else p0 or {k: v for k, v in q[a].items() if k in STAND})}; x1 = 27. - HIP[0] - end['x'] - HIP[0]
        for k in range(a, n):
            u, v = ease(a, up_, k) if up_ > a else 1., ease(up_ - 2, hit, k); w = 1 - ease(a, a + 5, k)
            if k < hit: q[k].update(done=body(P(s, x=s['x'] + (x1 - s['x']) * ease(a, hit, k), y=s['y'] - 46 * pulse(k, a, hit + 1) + (end['y'] - s['y']) * v, lean=s['lean'] * w - 10 * u, rot=s['rot'] * w - 66 * v - 6 * u, hr=s['hr'] * w - 6 * u, gnd=0, f1=1, f2=1, a1=-14 * u, a2=-34 * u, l1=0., l2=0., er=24 * u, el=-24 * u, ah=20 * u, tl=30 * u, hs=.12 * u, nx=s['nx'] + (-92. - s['nx']) * u + 40 * v, ny=s['ny'] + (-176. - s['ny']) * u + 30 * v, nl=46., nu=50., nf=2, fx=s['fx'] + (122. - s['fx']) * u, fy=s['fy'] + (-178. - s['fy']) * u, fl=46., fu=48., ff=2, ey=4, mo=SCREAM)), hold=0.)
            else:
                t = (k - hit) / max(1, n - 1 - hit); d = (1 - t) ** 2; z = 1 - ease(hit + 1, min(hit + 12, n - 1), k); g = P(end, nf=2 if z > .5 else end['nf'], ey=4 if k < min(hit + 6, n - 1) else end['ey'], mo=SCREAM if k < min(hit + 4, n - 1) else end['mo'])
                for x, m in WAIL.items(): g[x] += (m - g[x]) * z * .8
                q[k].update(laid(add(g, sq=.15 * d * C(t * 9), y=-10 * pulse(t, .12, .5), tl=-26 * d * C(t * 8), er=14 * d, el=-14 * d, ah=18 * d * C(t * 9), a1=-16 * pulse(t, .05, .5), a2=16 * pulse(t, .1, .6))))
    return f


def last_breath(end=lambda: dead()):
    """最后一口气：手抬起来想抓住什么，一松，掉下来，嘴里飘出一缕白气。"""
    def f(q, n):
        a, b = lying(0, 1), end()
        for k, p in enumerate(q): u = pulse(k, 1, 15); v = ease(10, 15, k); g = blend(a, b, v, k < 12); g = add(g, nx=(WAIL['nx'] - a['nx']) * u, ny=(WAIL['ny'] - a['ny']) * u, nl=8 * u, hr=-7 * u, sq=.09 * pulse(k, 13, 20), y=-5 * pulse(k, 14, 21), tl=-16 * pulse(k, 13, 22), er=9 * pulse(k, 13, 21), el=-9 * pulse(k, 13, 21)); g['ey'], g['mo'] = (TEARY, WAVY) if k < 9 else (4, 6) if k < 13 else (3, 6); p.update(laid(g)); p['soul'] = (k - 13) / 13
    return f


def carried_pose(hip, w=0., dead_=False):
    """搭在别人肩上：头和手脚都垂下来，头发直直地往下挂。hip 是原版胯的位置（世界坐标），人是翻过来的。"""
    p = P(dead(**{} if dead_ else FAINT), x=27. - hip[0] - HIP[0], y=hip[1] - HIP[1], rot=58., lean=14., hr=40. + 4 * S(w - .7), hd=0, hf=1, skf=0, skw=.03, tf=0, f1=1, f2=1, a1=-34. + 8 * S(w - .9), a2=-46. - 7 * S(w - 1.2), hl=.8, er=-12. + 6 * S(w - 1), el=12. + 6 * S(w - 1), ah=10 * S(w - 1.4), hy=0., nf=1, ff=1)
    p = swim.flow(p, 6. + 7 * S(w - 1.1), 150. + 9 * S(w - 1)); x, y = at(swim.upper(p), SN); X, Y = at(swim.upper(p), SF)
    return P(swim.hands(p, (x + 6 + 6 * S(w - .8), y + 84), (X - 4 + 6 * S(w - 1.3), Y + 78)), nl=36., nu=48., nb=.3, fl=36., fu=44., fb=-.3)


def hips(q): return [(p['src']['hip'][0] * (-1 if p['src']['mir'] else 1), p['src']['hip'][1]) for p in q]


def slung(beats=2, dead_=False):
    def f(q, n):
        for k, (p, h) in enumerate(zip(q, hips(q))): p.update(laid(carried_pose(h, TAU * k / n * beats, dead_)))
    return f


def lifted(a, b, dead_=False, back=False):
    """从地上被抬起来（back 是放下），第 a 到 b 帧。"""
    def f(q, n):
        lie = lying(0, 1, dead_); h = hips(q); c = carried_pose(h[0 if back else -1], 0., dead_)
        for k, p in enumerate(q):
            u = 1 - ease(a, b, k) if back else ease(a, b, k); g = blend(lie, c, u); arc = pulse(k, a, b); g = add(g, y=-14 * arc, tl=16 * arc, ah=-14 * arc)
            if back and k >= b: t = (k - b) / (n - 1 - b); d = (1 - t) ** 2; g = add(g, sq=.13 * d * C(t * 9), y=-8 * pulse(t, .1, .5), tl=-22 * d * C(t * 8) * (t > 0), er=12 * d * S(t * 8), el=-12 * d * S(t * 8)); g['ey'], g['mo'] = (4, TEETH) if k < b + 6 and not dead_ else (lie['ey'], lie['mo'])
            p.update(laid(g))
    return f


def rescued(n_=217):
    """躺着被做急救：跟着按压一颤一颤，被吹气时鼓起腮帮子，最后噗地喷出水来。"""
    def f(q, n):
        for k, p in enumerate(q):
            g = lying(k, n, breath=0); on = 1. if k < 88 or k > 206 else 0.; u = max(0., S(k * TAU / PUMP_EVERY)) ** 2 * on; b = pulse(k, 92, 112) + pulse(k, 136, 158); s = pulse(k, 190, 200); t = pulse(k, 198, 216)
            g = add(g, sq=.05 * u - .05 * b, hr=-3 * u - 8 * s + 3 * t, a1=-5 * u, a2=5 * u, tl=-7 * u, ah=8 * u, er=5 * u + 14 * s, el=-5 * u - 14 * s, y=-5 * s)
            g['ey'], g['mo'] = (4, SCREAM) if 194 <= k < 208 else (4, 7) if b > .2 or 186 <= k < 194 else (DIZZY, 6 if u > .3 else WAVY) if k < 208 else (DIZZY, WAVY); p.update(laid(g))
    return f


PUMP_EVERY = 14.5


def come_to(q, n):
    """醒过来：咳两下，撑着坐起来，揉揉眼睛站好。"""
    sit = P(SIT, tm=0, tf=0, tx=0., ty=-8., ts=1., tl=6., x=0., y=SIT['y'], nx=-58., ny=-86., nl=34., nb=1., nf=1, fx=66., fy=-82., fl=34., fb=-1., ff=1, fup=0, gnd=1, ey=TEARY, mo=WAVY, hr=5.); s = lying(0, 1)
    for k, p in enumerate(q):
        if k < 7: u = ease(0, 6, k); g = add(blend(s, P(s, rot=52., hr=-6.), u, True), hr=5 * pulse(k, 1, 5), sq=.05 * pulse(k, 1, 5)); g.update(ey=4, mo=SCREAM); p.update(laid(g)); continue
        if k < 21: u = ease(7, 11, k); g = P(sit, rot=-26 * (1 - u), x=32 * (1 - ease(7, 19, k)), y=sit['y'] - 8 * (1 - u), sq=.06 * pulse(k, 10, 15), hr=5 + 7 * pulse(k, 12, 17) + 6 * pulse(k, 16, 21), ey=4 if k < 11 else 6 if k < 14 else TEARY, mo=SCREAM if k < 10 else WAVY, tl=6 + 10 * pulse(k, 8, 16)); p.update(done=body(g), hold=0.); continue
        u = ease(21, 28, k); g = blend(sit, STAND, u, k < 24); g = add(g, y=-6 * pulse(k, 23, 30), sq=.05 * (pulse(k, 20, 24) + pulse(k, 27, 32)), hr=9 * S((k - 29) * 1.5) * pulse(k, 28, 38), ah=12 * S((k - 30) * 1.5) * pulse(k, 28, 39), er=8 * S((k - 29) * 1.5) * pulse(k, 28, 38), el=8 * S((k - 29) * 1.5) * pulse(k, 28, 38)); g['ey'], g['mo'] = (6, 5) if k < 28 else (4, 5) if k < 36 else (5, 1) if k < n - 1 else (0, 0); g['gnd'] = 1; p.update(done=body(g), hold=0.)


# ---------- 水里 ----------
def lift(up_, a, b, low=0.):
    """沉下去碰到了地面：第 a 到 b 帧抬高 up_，之后抬高 low。"""
    def f(q, n):
        for k, p in enumerate(q):
            g = low + (up_ - low) * (1 - ease(a, b, k)); p['y'] -= g; p['ky'] -= g
            for s in 'nf': p['w' + s] = (p['w' + s][0], p['w' + s][1] - g)
    return f


def adrift(hair=165., tail=-62., back=None):
    """沉在水里：头发往上漂，尾巴软软地垂着。back(k) 是 0 到 1，向后仰的那几帧头发往左边漂，不然会盖住她的脚。"""
    def f(q, n):
        for k, p in enumerate(q): p['flow'] = (hair - (75 * back(k) if back else 0.) + 9 * S(TAU * k / 45.3), tail + 12 * S(TAU * k / 45.3 - 1))
    return f


# ---------- 床上 ----------
def abed(y, a=0, b=0, c=A, e=A, hair=None, dx=0.):
    """躺在床上：头发铺在床面上，尾巴收在身边。y 是床面的高度。"""
    def f(q, n):
        for k, p in enumerate(q):
            if k >= b and k < c and not p['bk']: p['bed'] = (y, dx)
            u = (ease(a, b, k) if b > a else 1.) * (1 - ease(c, e, k) if e > c else 1.); p['ts'] *= 1 - .22 * u
    return f


def inside(a=0, b=0, c=A, e=A):
    """关在玻璃舱里：往里挪一点，耳朵贴下来，不伸到舱外。"""
    def f(q, n):
        for k, p in enumerate(q):
            u = (ease(a, b, k) if b > a else 1.) * (1 - ease(c, e, k) if e > c else 1.); p['x'] -= 20 * u; p['kx'] -= 20 * u; bump(p, er=-30 * u, el=30 * u)
            for s in 'nf': p['w' + s] = (p['w' + s][0] - 20 * u, p['w' + s][1])
    return f


HIT = chain_(calm(.75), startle(0), look((0, 8, 4, TEETH), (8, 9, TEARY, WAVY)), shake(0, 9, 2.6, 2.4), fx((SWEAT, -2, 12, 74, -78, 26, -14, .8, 60), (SWEAT, -3, 11, -70, -84, -24, -12, .7, -60)))
QUEASY = lambda a, b: chain_(look((a, b, DIZZY, 7), ((a + b) // 2 - 8, (a + b) // 2 + 4, 4, 7)), hold(BELLY, a, a + 8), droop(a, a + 10, A, A))
RETCH_ = chain_(calm(.35), hold(BELLY), look((0, A, 4, SCREAM)), droop(0, 0, A, A), barf())
def wipe(happy): return chain_(calm(.45, 0, 1, 7, 9), hold(BELLY, 0, 0, 4, 9, 'n'), hold(COUGH, 3, 6, 18, 23, 'f', lambda k: dict(fx=-8 + 22 * ease(6, 17, k), fy=3 * S(k * .9))), look((0, 7, 4, SCREAM), (7, 20, 4, 7 if happy else WAVY), (20, 33, *((5, 6) if happy else (6, WAVY))), (33, 38, *((5, 1) if happy else (TEARY, 5)))), barf(), hearts(24) if happy else sigh(22, .9), droop(0, 0, 26, 36))
FLU = chain_(look((0, A, TEARY, WAVY)), puffs(4), droop(0, 0, A, A))
SPRING = chain_(look((0, 5, 6, 5), (5, 17, STAR, 6), (17, 40, 5, SCREAM), (40, 42, 5, 1)), calm(.6, 14, 18, 36, 40), perk(6, 12, 36, 40))
TIDY = lambda q, n: [p.__setitem__('ts', p['ts'] * .8) for p in q]
AHCHOO = lambda n_: chain_(calm(.5), look((0, 14, 6, 6), (14, 24, 4, 6), (24, 55, 4, SCREAM), (55, n_, 4, WHISTLE)), hold({**FISTS, 'nx': -58., 'ny': -168., 'fx': 86., 'fy': -166., 'nf': 2, 'ff': 2}, 14, 26, 52, 56, wob=lambda k: dict(ny=-5 * S(k * 1.3), fy=-5 * S(k * 1.3 + 1))), shake(14, 56, 2.2), add_(10, 50, 54, 57, er=22., el=-22., ah=20., hy=-3., tl=26.))
SPLAT = chain_(calm(.7), look((0, 17, 4, WHISTLE), (17, 25, 4, WAVY), (25, 31, TEARY, 5)), startle(0), hold(dict(fx=52., fy=-150., fl=36., fu=36., fb=1., ff=0), 21, 25, 27, 30, 'f'))
TINY = chain_(calm(.6), look((0, 5, 6, 6), (5, 10, 4, SCREAM), (10, 12, 4, WHISTLE)), add_(2, 9, 10, 12, er=16., el=-16., ah=14.))
SNIFF = chain_(calm(.8), look((0, 10, 4, WHISTLE), (10, 16, TEARY, WAVY), (16, 19, 6, 5)), startle(0), hold(COUGH, 0, 0, 10, 16, 'f'))
SORE_EYES = lambda n: chain_(calm(.5), hold(RUB, 10, 20, n - 22, n - 10, wob=lambda k: dict(nx=6 * S(k * .55), ny=5 * C(k * .55), fx=-6 * S(k * .55), fy=5 * C(k * .55))), look((4, 14, TEARY, WAVY), (14, n - 16, 4, WAVY), (n // 2, n // 2 + 8, TEARY, 6), (n - 16, n - 5, TEARY, 5), (n - 5, n - 1, 2, 5)), droop(8, 18, n - 18, n - 5), add_(14, 22, n - 22, n - 12, wob=lambda k: dict(hr=2.4 * S(k * .275))))
ACTS = {
    'anim_hits': {'hit': chain_(calm(.8), startle(0), look((0, 6, 4, TEETH), (6, 10, TEARY, WAVY)), shake(0, 9, 3., 2.4), fx((SWEAT, -2, 13, 74, -78, 26, -14, .8, 60), (SWEAT, -3, 12, -70, -84, -24, -12, .7, -60))), 'hit_*': HIT, 'ladder_hit*': HIT},
    'anim_vomit': {'vomit_pre': chain_(calm(.6), QUEASY(4, 73), look((73, 81, 4, SCREAM)), sweat(14, 34, 52), shake(56, 74, 1.6), add_(8, 16, 70, 74, wob=lambda k: dict(hr=4 * S(k * .22), x=2 * S(k * .22))), barf(73)), 'vomit_loop': chain_(RETCH_, shake(0, 93, 1.2, TAU / 93 * 20)), 'vomit_pst': wipe(False)},
    'anim_vomit_positive': {'vomit_pre': chain_(calm(.6), look((0, 7, 5, 6)), hold(BELLY, 7, 11), look((7, 20, 1, 7), (20, 28, 4, SCREAM)), barf(20)), 'vomit_loop': chain_(RETCH_, shake(0, 37, 1.2, TAU / 37 * 8)), 'vomit_pst': wipe(True)},
    'anim_sneeze': {'sneeze': chain_(AHCHOO(58), at_mouth(57, 'sneeze_fx', src=(82, -205), dx=10., dy=6.)), 'sneeze_pst': chain_(SPLAT, at_mouth(0, 'sneeze_fx', src=(82, -205), dx=10., dy=6.)), 'sneeze_short': chain_(TINY, at_mouth(11, 'sneeze_fx')), 'sneeze_short_pst': chain_(SNIFF, at_mouth(0, 'sneeze_fx'))},
    'anim_slimelungcough': {'react': chain_(calm(.42), grounded(8, 13, 52, 57), hold(COUGH, 6, 12, 52, 60, 'f'), hold(pick({**BELLY}, 'n'), 6, 12, 52, 60, 'n'), look((3, 12, 4, SCREAM), (12, 33, 4, SCREAM), (18, 21, TEARY, WAVY), (33, 40, TEARY, 6), (40, 54, 4, SCREAM), (46, 49, TEARY, WAVY), (54, 61, 6, WAVY), (61, 63, 0, 5)), jolts(12, 17, 23, 29, 40, 45, 50), tears(20, 44), at_mouth(20, 'sneeze_fx')),
                            'react_small': chain_(calm(.6), hold(COUGH, 4, 9, 32, 38, 'f'), look((3, 9, 4, 6), (9, 34, 4, WAVY), (14, 17, 6, WAVY), (25, 28, 6, WAVY), (34, 38, 6, 5)), jolts(9, 13, 20, 24, 31), at_mouth(12, 'sneeze_fx'))},
    'anim_irritated_eyes': {'irritated_eyes': chain_(SORE_EYES(104), tears(22, 38, 54, 70))},
    'anim_warmup': {'warmup_pre': chain_(look((9, 20, 5, 1)), perk(9, 15, A, A)), 'warmup_loop': chain_(look((0, 76, 5, 1), (24, 38, 5, WHISTLE), (52, 60, 5, 6)), perk(0, 0, A, A), add_(wob=lambda k: dict(tl=12 * S(TAU * k / 76 * 3), hr=2.5 * S(TAU * k / 76 * 2))), fx((PUFF, 26, 48, 30, -6, 34, -10, .75, 0)), hearts(50)), 'warmup_pst': chain_(look((0, 13, 5, 1)), perk(0, 0, 6, 14))},
    'anim_incapacitated': {'incapacitate_pre': chain_(look((0, 5, 1, SCREAM)), collapse(4, 9, 14, lying(0, 1))), 'incapacitate_loop': down(up_=(12, 24, 62, 78), breath=3), 'idle_default': down(up_=(12, 24, 62, 78), breath=3), 'incapacitate_death': last_breath(), 'fall_incapacitate_pre': collapse(0, 0, 4, lying(0, 1), P(jump.TUMBLE, y=-20., x=0.)),
                           'pickup': lifted(6, 14), 'carry_loop': slung(), 'place': lifted(0, 5, back=True)},
    'anim_dead_carried': {'pickup': lifted(6, 14, True), 'carry_loop': slung(2, True), 'place': lifted(0, 5, True, True), 'idle_default': slung(1, True)},
    'anim_drowning': {'drowing_pre': chain_(look((0, 14, 4, 7)), adrift(back=lambda k: 1 - ease(3, 9, k)), lift(34, 0, 8, 8)), 'drowning_loop': chain_(look((0, 136, 4, 7), (40, 60, TEARY, 7), (96, 104, 4, SCREAM), (104, 124, TEARY, WAVY)), adrift(), lift(8, 0, 1, 8), add_(wob=lambda k: dict(hr=4 * S(TAU * k / 136 * 3), er=7 * S(TAU * k / 136 * 3), el=-7 * S(TAU * k / 136 * 3)))), 'drowning_pst': chain_(look((0, 15, 4, 7)), adrift(back=lambda k: ease(5, 10, k)), lift(8, 9, 13, 32), collapse(14, 14, 16, lying(0, 1), lambda q: P({k: q[13][k] for k in STAND}, rot=0., lean=-10., hr=52., ha=150., gnd=0))),
                      'resuscitate_pre': down(breath=0), 'resuscitate_loop': rescued(), 'resuscitate_pst': come_to},
    'anim_incapacitated_carrier': {'pickup': look((3, 10, 1, 5), (10, 15, 4, TEETH)), 'place': chain_(look((0, 3, 4, TEETH), (3, 10, 1, 5), (10, 12, 6, 5)), sigh(5, .8)), 'floor_floor_1_0_loop': chain_(look((0, 24, FIERCE, TEETH)), sweat(2)), 'idle_default': chain_(look((0, 42, FIERCE, TEETH), (24, 36, 4, WAVY)), sweat(6), shake(0, 42, 1., TAU / 42 * 9))},
    'anim_resuscitate': {'resuscitate_pre': look((0, 20, TEARY, 5)), 'resuscitate_loop': chain_(look((0, 90, FIERCE, 5), (30, 44, FIERCE, 6), (60, 74, FIERCE, 6), (110, 136, TEARY, 6), (160, 186, TEARY, WAVY), (186, 206, STAR, SCREAM), (206, 217, FIERCE, 5)), sweat(10, 40, 66, 120, 162)), 'resuscitate_pst': chain_(look((0, 7, TEARY, WAVY), (7, 12, STAR, 6), (12, 40, 5, 6), (40, 42, 5, 1)), perk(7, 12, 32, 40), hearts(12, 20), add_(8, 12, 32, 40, wob=lambda k: dict(tl=12 * S(k * .55))))},
    'anim_bury_dupe': {'working_pre': chain_(without('crying_fx', 'crying_fx_splash', 'drips_fx'), look((2, 90, TEARY, 5), (28, 52, TEARY, WAVY), (36, 40, 4, WAVY), (52, 84, 4, WAVY), (84, 91, TEARY, 5)), droop(4, 12, 80, 90), hold(pick(RUB, 'f'), 52, 60, 80, 88, 'f', lambda k: dict(fx=5 * S(k * .55), fy=4 * C(k * .55))), tears(30, 38, 46, 62))},
    'anim_healing_bed': {'working_pre': chain_(look((0, 12, 6, WAVY), (22, 34, TEARY, WAVY)), abed(-228., 20, 27)), 'working_loop': chain_(look((0, 114, TEARY, 5), (24, 60, 4, TEETH), (90, 94, 2, 5)), abed(-228.), shake(24, 60, 1.6), droop(0, 0, A, A), sweat(30), add_(wob=lambda k: dict(sq=.012 * S(TAU * k / 114 * 3)))), 'working_pst': chain_(abed(-228., 0, 0, 9, 14), SPRING)},
    'med_cot_doctor': {'working_pre': look((0, 5, 1, 1)), 'working_loop': chain_(hum(2, up=1.5, tilt=1.5)), 'working_pst': joy},
    'med_cot_sick': {'working_pre': chain_(look((0, 13, TEARY, WAVY), (28, 40, TEARY, WAVY)), abed(-228., 24, 30)), 'working_loop': chain_(abed(-228.), FLU, add_(wob=lambda k: dict(sq=.02 * S(TAU * k / 58 * 2), hy=1.5 * S(TAU * k / 58 * 2)))), 'working_pst': chain_(abed(-228., 0, 0, 9, 14), SPRING),
                     'holding_it_pre': chain_(abed(-228., 0, 0, 9, 13), look((0, 6, TEARY, WAVY), (6, 11, 4, TEETH), (11, 19, TEARY, TEETH))), 'holding_it_loop': chain_(look((0, 119, TEARY, TEETH), (32, 48, 4, TEETH), (90, 100, 4, WAVY)), shake(0, 119, 1.6, TAU / 119 * 34), sweat(10, 60)),
                     'peeing': chain_(look((0, 20, TEARY, TEETH), (20, 48, 4, WAVY), (48, 70, 6, WHISTLE), (70, 106, 5, 6), (106, 116, TEARY, WAVY)), abed(-228., 100, 110), shake(0, 40, 1.6), sigh(50)), 'eating_dupe_pre': chain_(abed(-228.), look((0, 74, TEARY, WAVY), (74, 100, 5, 6), (100, 106, 5, 7))), 'eating_dupe_loop': chain_(abed(-228.), look((0, 28, 5, 7), (6, 12, 5, 2), (20, 26, 5, 2)), gulp(2)), 'eating_dupe_pst': chain_(abed(-228.), look((0, 14, 5, 7), (14, 30, 5, YUM), (30, 45, TEARY, WAVY)), hearts(12))},
    'medical_bed': {'working_pre': chain_(look((0, 113, TEARY, WAVY), (30, 60, 1, SCREAM)), inside(34, 42), shake(40, 113, 1.2)), 'working_loop': chain_(look((0, 264, TEARY, WAVY), (60, 64, 2, WAVY), (100, 150, 1, 5), (180, 210, 4, WAVY)), inside(), add_(wob=lambda k: dict(hr=3 * S(TAU * k / 264 * 4), er=5 * S(TAU * k / 264 * 4), el=-5 * S(TAU * k / 264 * 4)))), 'working_pst': chain_(look((0, 10, TEARY, WAVY), (10, 20, 2, 5), (20, 48, STAR, 6), (48, 72, 5, SCREAM), (72, 76, 5, 1)), inside(0, 0, 9, 18), calm(.6, 50, 56, 70, 75))},
    'medical_bed_doctor': {'working_pre': joy, 'working_loop': chain_(hum(6, up=1.5, tilt=2.)), 'working_pst': joy},
    'treatment_chair_doctor': {'working_pre': look((0, 16, 1, 1)), 'working_loop': chain_(hum(12, up=1.5, tilt=2.)), 'working_pst': joy},
    'treatment_chair_sick': {'working_pre': look((0, 16, TEARY, WAVY)), 'working_loop': chain_(look((0, 225, TEARY, WAVY), (60, 64, 2, WAVY), (130, 170, 6, 5), (225, 291, 4, 6), (291, 300, TEARY, WAVY), (300, 330, 2, 8), (330, 345, 6, 6), (345, 375, 2, 8), (375, 397, 6, 6), (397, 423, TEARY, WAVY), (423, 456, 4, TEETH), (456, 500, TEARY, 5), (500, 537, TEARY, WAVY)), droop(0, 0, A, A), puffs(30, 100, 190), sweat(140, 410), startle(432), shake(410, 456, 1.6), add_(wob=lambda k: dict(sq=.014 * S(TAU * k / 537 * 12), hy=1.5 * S(TAU * k / 537 * 12)))), 'working_pst': look((0, 19, TEARY, 5))},
    'masseur': {'working_pre': chain_(look((0, 8, 1, 1), (20, 30, 0, 1)), abed(-140., 18, 25)), 'working_loop': chain_(abed(-140.), look((0, 60, 5, 1), (12, 28, 5, YUM), (40, 52, 5, 6)), add_(wob=lambda k: dict(hr=3 * S(TAU * k / 60 * 2), tl=10 * S(TAU * k / 60 * 2), hy=2 * abs(S(TAU * k / 60 * 2)))), hearts(6, 36)), 'working_pst': chain_(abed(-140., 0, 0, 6, 10), look((0, 8, 5, 1), (20, 27, 5, 6)))},
    'masseur_balloon': {'working_pre': chain_(look((0, 8, 1, 1), (20, 30, 1, WAVY)), abed(-140., 18, 25)), 'working_loop': chain_(abed(-140.), look((0, 60, 4, TEETH), (12, 42, 4, SCREAM)), startle(3, 14, 26, 38, 48), shake(0, 60, 2., TAU / 60 * 14)), 'working_pst': chain_(abed(-140., 0, 0, 6, 10), look((0, 4, 4, TEETH), (4, 8, TEARY, WAVY), (20, 27, 6, WAVY)), sigh(18, .8))},
    'apothecary': {'working_loop': chain_(hum(6, up=1.5, tilt=2.), peek((44, 60))), 'working_pst': joy}}
SINK = {k: chain_(v, bubble_up(*b)) for k, v, b in (('sneeze', AHCHOO(58), (26, 34, 42)), ('sneeze_pst', SPLAT, (2, 4)), ('sneeze_short', TINY, ()), ('sneeze_short_pst', SNIFF, (2,)))}
for k, i in (('sneeze', 57), ('sneeze_pst', 0), ('sneeze_short', 11), ('sneeze_short_pst', 0)): SINK[k] = chain_(SINK[k], at_mouth(i, 'sneeze_fx', 'u1h_fxbubbles', dx=40. if 'short' in k else 0.))
ACTS.update({'anim_sneeze_swim': SINK, 'anim_slimelungcough_swim': {'react': chain_(calm(.6), hold(COUGH, 3, 7, 29, 35, 'f'), look((2, 7, 4, 6), (7, 31, 4, WAVY), (12, 15, 6, WAVY), (23, 26, 6, WAVY), (31, 35, 6, 5)), jolts(7, 11, 18, 22), at_mouth(12, 'u1h_fxbubbles', dx=52., dy=10.))},
             'anim_irritated_eyes_swim': {'irritated_eyes': chain_(SORE_EYES(93), bubble_up(24, 40, 56))},
             'anim_incapacitated_drowning': {**ACTS['anim_incapacitated'], 'incapacitate_pre': chain_(look((0, 3, 4, 7), (3, 5, 1, SCREAM)), collapse(4, 9, 14, lying(0, 1))), 'incapacitate_loop': down(up_=(10, 20, 60, 74)), 'idle_default': down(up_=(10, 20, 60, 74))}})
OWN = ('own', 'own'); STAY = ('stand', 'stand'); BED = 'working_loop'
LINKS = {'anim_hits': {'hit': ('own', 'stand')}, 'anim_vomit': {}, 'anim_vomit_positive': {}, 'anim_sneeze': {'sneeze': ('stand', 'own'), 'sneeze_pst': ('sneeze', 'stand'), 'sneeze_short': ('stand', 'own'), 'sneeze_short_pst': ('sneeze_short', 'stand')},
         'anim_incapacitated': {}, 'anim_dead_carried': {}, 'anim_drowning': {'REF': None, 'drowing_pre': ('own', 'drowning_loop'), 'drowning_loop': CYC, 'drowning_pst': ('drowning_loop', 'own')}, 'anim_incapacitated_carrier': {'pickup': ('stand', 'floor_floor_1_0_loop'), 'floor_floor_1_0_loop': CYC, 'idle_default': CYC, 'place': ('idle_default', 'stand')},
         'med_cot_sick': {'holding_it_pre': (BED, 'holding_it_loop'), 'holding_it_loop': CYC, 'peeing': ('holding_it_loop', BED), 'eating_dupe_pre': (BED, 'eating_dupe_loop'), 'eating_dupe_loop': CYC, 'eating_dupe_pst': ('eating_dupe_loop', BED)}}
LINKS['anim_sneeze_swim'] = LINKS['anim_sneeze']; LINKS['anim_incapacitated_drowning'] = {}
LIE_DOWN = ('anim_incapacitated', 'anim_incapacitated_drowning', 'anim_dead_carried')
NAMES = list(ACTS)


# ---------- 合起来 ----------
def linked(name, van):
    o = {k: OWN for k in van} if name in LIE_DOWN or name == 'anim_hits' else links(van)
    if name == 'anim_drowning': o.update({k: OWN for k in van if k.startswith('resus')})
    return {k: v for k, v in {**o, **LINKS.get(name, {})}.items() if v and k in van}


def finish(p):
    """拼成一帧，再处理道具的位置、铺在床上的头发、飘走的白气和气泡。"""
    o = compose(p); W = p.get('warp', {}); o = [dict(e, m=mul(W[e['sym']], e['m'])) if e['sym'] in W else e for e in o if e['sym'] not in p.get('drop', ())]
    if p.get('bed') and p['shown'] and not p['bk']:
        y, dx = p['bed']; i = next(i for i, e in enumerate(o) if e['sym'] == 'aidupe_hair'); x = at(upper(p), NECK)[0]; m = (-1, 0, 0, 1, x + 18 + dx, y); o[i] = dict(o[i], frame=4, m=mul(FLIP_X, m) if p['mir'] else m)
    if 0 < p.get('soul', 0) < 1: u = p['soul']; H = next(e['m'] for e in o if e['sym'] == 'aidupe_head'); x, y = at(H, MOUTH); o.insert(0, E('fx', PUFF, (1., 0, 0, 1., x + 8 * S(u * 6), y - 20 - 90 * u), .95 * (1 - u ** 2)))
    return o + [E('bubble', 0, (s, 0, 0, s, x - 16 * s, y + 16 * s), al) for x, y, s, al in p.get('bb', ())]


@functools.lru_cache(None)
def build(name):
    """一个文件的全部动作：{动作名: [每帧元素]}"""
    van = {k: v[1] for k, v in kanim.load_anim(file_of(name)).items() if any(e['sym'] == 'torso' for f in v[1] for e in f)}; link = linked(name, van); swims = name.endswith('_swim'); free = name.startswith('anim_') and name != 'anim_healing_bed'; home = P(swim.T0, done=1) if swims else STAND
    ps = {k: to_params(trace(van[k])) for k in link}; acts = ACTS[name]
    for k, q in ps.items():
        n = len(q); cyc = link[k] == CYC; faces(q)
        if free and not swims and name not in LIE_DOWN and name != 'anim_drowning' and 'ladder_hit' not in k: plant(q)
        for pat, fn in acts.items():
            if fnmatch.fnmatch(k, pat) and (pat == k or k not in acts): fn(q, n)
        reveal(q, cyc); free and clamp(q); soften(q, cyc)
        for p in q:
            if 'flow' in p: h, t = p['flow']; p['ha'] = p['ha'] * .3 + h - damp(p['rot'] + p['lean']); p['tl'] = p['tl'] * .5 + t - p['rot']
        if swims: wet(q, n, cyc)
        ground(q)
    for k, q in ps.items():
        a, b = link[k]
        if a == 'cyc': continue
        g = lambda t, i: home if t == 'stand' else ps[t][i]; join = settle if free else meet
        if a != 'own': join(q, g(a, -1 if 'pst' in k or a.startswith('sneeze') else 0), 7, False)
        if b != 'own': join(q, g(b, 0), 7, True)
    return {k: [finish(p) for p in q] for k, q in ps.items()}


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    return {(file_of(n), k): v for n in NAMES for k, v in build(n).items()}
