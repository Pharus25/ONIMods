"""单独设计的动作：睡觉和吃饭。动作长度和原版一致，咀嚼、呼吸、脚步声才对得上。

先用 fig() 按一组参数摆姿势，再用 Track 在几个关键姿势之间插值。坐标都是站姿时的坐标，身体转动时跟着一起转。"""
import numpy as np
import kanim
from dupe import *
from motion import BASE, GROUP, HIP, NECK, S, C, TAU, about, pulse, extras

SN, SF = (-12.5, -151.6), (36.2, -147.1)  # 肩膀
LEGS = [BASE[i[0]]['m'] for i in (GROUP['leg_near'], GROUP['leg_far'])]
HEAD0, HAIR0, TORSO0, SKIRT0 = (BASE[GROUP[k][0]]['m'] for k in ('head', 'hair', 'torso', 'skirt'))
FRONT, BACK = 1, 0
at = lambda M, p: (M[0] * p[0] + M[2] * p[1] + M[4], M[1] * p[0] + M[3] * p[1] + M[5])

# 站着时的参数。带 # 的是帧号或开关，不插值。
STAND = dict(
    x=0., y=0., rot=0., sq=0., lean=0.,             # 身体：位移、整体旋转（绕胯）、压扁、上身前倾
    hr=0., hx=0., hy=0., er=0., el=0., ah=0.,       # 头：转、移动；耳朵和呆毛
    nx=-60.25, ny=-106.1, nl=19.6, nu=50., nb=1., na=0.,  # 近侧的手：位置、前臂长、上臂长、手肘朝哪边弯（1 到 -1）、手腕多转的角度
    fx=64.15, fy=-88.35, fl=22.1, fu=45.3, fb=-1., fa=0.,  # 远侧的手
    a1=0., a2=0., l1=0., l2=0., lx=0.,              # 两条腿的角度、抬高、一起往前挪
    sk=0., skw=0., skh=0., tl=0., tx=0., ty=0., ts=1., ha=0., hl=1., hs=0., bub=0.,  # 裙子、尾巴、头发、鼻涕泡
    dx=0., dy=0., da=0., ds=1.,                     # 食物的位置（和近侧手的坐标系相同）和大小
    ux=108.55, uy=-144.05, ua=0.,                   # 盐瓶的位置（世界坐标）和倾斜
    gx=0., gy=0., ga=0., gs=.75, gm=1.,            # 工具枪的位置（和手的坐标系相同）、角度、大小和翻面（-1 是握把朝上）
    ey=0, mo=0, nf=1, ff=1, fup=0, f1=0, f2=0, gnd=1, skf=0, hf=0, hd=0, tm=0, tf=0, food=0, salt=0, gun=0, bk=0, mir=0, flr=0.)  # flr 是地面的高度，跳到别的格子时用；mir 是整个人左右翻过来，只有 jump.py 用
DISCRETE = {'ey', 'mo', 'nf', 'ff', 'fup', 'f1', 'f2', 'gnd', 'skf', 'hf', 'hd', 'tm', 'tf', 'food', 'salt', 'gun', 'bk', 'mir', 'flr'}
LAG = dict(tl=2.5, ts=1., ha=2., hs=2.5, er=2., el=2., ah=2.5, sk=1., bub=0.)  # 软的部位慢半拍


def limb(o, s, h, up, lo, bend, fr, turn, mir):
    """一条手臂：肩膀 s、手 h（世界坐标）。返回 (手和袖口, 袖子)，手够不到时整条手臂拉长一点。"""
    v = np.subtract(h, s); d = float(np.hypot(*v)) or 1e-3; k = max(1., d / (up + lo - .3)); up, lo = up * k, lo * k; d = max(d, abs(up - lo) + .5); v = v / np.hypot(*v)
    a = bend * np.arccos(np.clip((up * up + d * d - lo * lo) / (2 * up * d), -1, 1)); u = np.array([v[0] * np.cos(a) - v[1] * np.sin(a), v[0] * np.sin(a) + v[1] * np.cos(a)])
    e = s + u * up; w = np.subtract(h, e); lo = float(np.hypot(*w)); w = w / (lo or 1); m = -1 if mir else 1
    def along(u, x, y, k=1., t=0.):
        q = (u[1] * m, -u[0] * m, u[0] * k, u[1] * k, x, y); return mul(q, rot(t)) if t else q
    t = max(0., lo - 20.); low = [E('cuff', 0, along(w, *(e + w * t))), E('hand', fr, along(w, *h, t=turn))]
    if t > 4: low.append(E('sleeve', 2, along(w, *(e - w * 5), k=(t + 9) / 30)))
    return low, [E('sleeve', 0, along(u, *s, k=up / 49))]


def fig(p):
    """按参数摆出一帧，返回从前到后的元素。"""
    B = mul((1, 0, 0, 1, p['x'], p['y']), about(HIP, p['rot'], sx=1 + p['sq'] * .6, sy=1 - p['sq'])); U = mul(B, about(HIP, p['lean'])); ang = p['rot'] + p['lean']
    H = mul(mul(U, about(NECK, p['hr'], p['hx'], p['hy'])), HEAD0); neck = at(mul(U, about(NECK, p['hr'], p['hx'], p['hy'])), NECK)
    n, ns = limb(p, at(U, SN), at(U, (p['nx'], p['ny'])), p['nu'], p['nl'], p['nb'], p['nf'], p['na'], False); f, fs = limb(p, at(U, SF), at(U, (p['fx'], p['fy'])), p['fu'], p['fl'], p['fb'], p['ff'], p['fa'], True)
    if p['hd'] in (1, 2): head = [E('head', p['hd'], H)]  # 侧脸、后脑勺：呆毛和耳朵画在一起
    elif p['hd'] == 0: head = head_front(H, 1, p['ah'], p['er'], p['el'], p['ey'], p['mo'])
    else: head = [E('ahoge', 0, mul(H, rot(p['ah'], *AH))), E('mouth', p['mo'], H), E('eyes', p['ey'], H), E('head', 4, H), E('ear', 0, mul(H, rot(p['er'], *ER)))]
    if p['bub'] > .03: q = at(H, (1, -16)); head.insert(0, E('bubble', 0, (p['bub'], 0, 0, p['bub'], *q)))
    legs = []
    for m0, a, fr, l in zip(LEGS, (p['a1'], p['a2']), (p['f1'], p['f2']), (p['l1'], p['l2'])):
        m = mul(B, mul((1, 0, 0, 1, m0[4] + p['lx'], m0[5] - l), mul(rot(a), (*m0[:4], 0, 0))))
        if p['gnd']: ex, ey = SOLE[fr]; low = max(m[1] * (ex + u) + m[3] * (ey + 14) + m[5] for u in (-10, 20)); m = (*m[:5], m[5] - max(0., low - 3 - p['flr']))
        legs.append(E('leg', fr, m))
    skirt = E('skirt', p['skf'], mul(mul(B, about(HIP, p['sk'] + p['lean'] * .4, sx=1 + p['skw'], sy=1 + p['skh'])), SKIRT0)); torso = E('torso', 0, mul(U, TORSO0))
    tail = E('tail', p['tf'] == 2, mul(mul(B, (1, 0, 0, 1, p['tx'] - 2.9, p['ty'] - 62.7)), mul(rot(p['tl']), (-p['ts'] if p['tm'] else p['ts'], 0, 0, p['ts'], 0, 0))))
    if p['hf'] == 4: hair = E('hair', 4, rot(p['ha'], neck[0] + 48, neck[1] + 68))
    else: hair = E('hair', p['hf'], mul(rot(p['ha'] + damp(ang), *neck), (1, 0, p['hs'], p['hl'], 0, 0)))
    if p['bk']:  # 背对镜头：后背、蝴蝶结，手在身体前面，所以画在最后
        torso, skirt = dict(torso, frame=1), dict(skirt, frame=2); hair = dict(hair, frame=3); o = head + ([tail, hair] if p['tf'] == 1 else [hair, tail]) + [skirt, legs[0], torso, legs[1]] + n + ns + f + fs
    else: o = n + (f if p['fup'] else []) + head + ([tail] if p['tf'] == 1 else []) + ns + (fs if p['fup'] else []) + [skirt, legs[0], torso, legs[1]] + ([] if p['fup'] else f + fs) + ([tail] if p['tf'] != 1 else []) + [hair]
    X = [dict(sym='snapto_headfx', frame=0, abgr=(1, 1, 1, 1), m=H)]
    if p['food']: X.append(dict(sym='snapto_chest', frame=0, abgr=(1, 1, 1, 1), m=mul(mul(U, (1, 0, 0, 1, p['dx'], p['dy'])), mul(rot(p['da'] - ang * .5), (p['ds'], 0, 0, p['ds'], 0, 0)))))
    if p['salt']:  # 拿起来时画在手的后面、脸的前面；放在桌上时画在身后
        q = dict(sym='saltshaker', frame=0, abgr=(1, 1, 1, 1), m=mul(rot(p['ua'], p['ux'], p['uy']), (-1, 0, 0, 1, 0, 0)))
        if p['uy'] < -150: o.insert(len(n) + 2, q)
        else: X.append(q)
    if p['gun']:  # 1 拿在手里，画在近侧手和袖子之间；2 背在身后
        q = dict(sym='snapto_rgthand', frame=0, abgr=(1, 1, 1, 1), m=mul(U, mul(rot(p['ga'], p['gx'], p['gy']), (p['gs'], 0, 0, p['gs'] * p['gm'], 0, 0))))
        if p['gun'] == 1: o.insert(2, q)
        else: X.append(q)
    return o + X


class Track:
    """关键姿势：[(帧, 改动)]，每个参数单独在写到它的两帧之间缓入缓出。"""
    def __init__(self, keys, start=STAND):
        self.k = {n: [(0, v)] for n, v in start.items()}
        for t, d in keys:
            for n, v in d.items():
                if n == 'hold':
                    for m in v.split(): self.k[m].append((t, self.k[m][-1][1]))
                elif t == 0: self.k[n] = [(0, v)]
                else: self.k[n].append((t, v))

    def at(self, t):
        p = {}
        for n, ks in self.k.items():
            if len(ks) == 1: p[n] = ks[0][1]; continue
            if n in DISCRETE: p[n] = [v for q, v in ks if q <= t + 1e-6][-1]; continue
            u = t - LAG.get(n, 0) * (1 if ks[-1][0] else 0); i = max([j for j, (q, _) in enumerate(ks) if q <= u] or [0])
            if i == len(ks) - 1 or u <= 0: p[n] = ks[max(i, 0)][1] if u > 0 else ks[0][1]; continue
            (a, v), (b, w) = ks[i], ks[i + 1]; x = (u - a) / (b - a); p[n] = v + (w - v) * x * x * (3 - 2 * x)
        return p


def play(n, keys, start=STAND): t = Track(keys, start); return [t.at(k) for k in range(n)]


def P(base, **d): return {**base, **d}


def add(p, **d): return {**p, **{k: p[k] + v for k, v in d.items()}}


# ---------- 常用姿势 ----------
REACH = dict(nl=26., nu=38., nb=1., fl=26., fu=38., fb=-1.)  # 两手在胸前平端：手肘朝外
NIBBLE = dict(nx=-26., ny=-140., na=20., nf=1, fx=50., fy=-138., fa=20., ff=1, fup=1, dx=12., dy=-134., ds=.5, **REACH)  # 双手捧着食物
SEAT = P(STAND, y=-22., a1=-6., a2=8., f1=1, f2=1, gnd=0, skw=.04, skh=-.12, food=1, mo=7, ey=5, **NIBBLE)
FLOOR = P(SEAT, y=38., a1=-62., a2=-58., f1=3, f2=3, gnd=1, skf=1, skh=.1, tl=6., ty=-8., tf=2, hl=.62)
HOLD = dict(nx=-8., ny=-118., nl=34., nf=3, fx=36., fy=-122., fl=34., ff=3, fup=1, tm=1, tf=1, tx=-20., ty=10., tl=-50., ts=.82)  # 抱着自己的尾巴
SIT = P(STAND, y=36., a1=-60., a2=-56., f1=3, f2=3, gnd=0, skf=1, hl=.62, ey=6, mo=5, **HOLD)
LIE = P(SIT, x=-60., y=-12., rot=78., a1=-10., a2=-30., f1=1, f2=2, skf=3, hf=4, hd=4, hr=-2., hl=1., ey=2, mo=8)
BED, GROUND = (45., -104.), (-34., 0.)  # 床面、地面相对 LIE 的位置（床占两格，小人站在左边那一格）
FIX = dict(nx=-92., ny=-226., nl=50., nu=50., nb=1., nf=1, fx=118., fy=-226., fl=50., fu=50., fb=-1., ff=1, fup=1)  # 两手扶着发带
HANDS0 = {k: STAND[k] for k in ('nx', 'ny', 'nl', 'nu', 'nb', 'na', 'nf', 'fx', 'fy', 'fl', 'fu', 'fb', 'fa', 'ff', 'fup')}
YAWN = dict(nx=4., ny=-168., nl=40., nu=30., nb=-1., nf=3, na=0., hr=-7., ey=2, mo=6)


def fix_band(n, t):
    """扶正发带，用在原版摘帽子、戴帽子的那一段。t 是扶住的那一帧。"""
    return play(n, [(max(1, t - 9), dict(hold=' '.join(k for k in HANDS0 if k not in DISCRETE))), (t - 5, dict(nf=1, ff=1, fup=1)), (t, {**FIX, 'ey': 2, 'hr': -3., 'er': 8., 'el': -8., 'ah': 8.}), (t + 3, dict(hr=4., ah=-8.)), (t + 6, dict(hr=-1.5, ah=3., er=-4., el=4., hold='nx ny nl nu nb fx fy fl fu fb', mo=8)),
                    (t + 7, dict(ey=5)), (n - 2, dict(fup=0, ey=0, mo=0)), (n - 1, dict(hr=0., ah=0., er=0., el=0., **{k: HANDS0[k] for k in HANDS0 if k not in DISCRETE}))])


def one_hand(ps):
    """手里拿着食物，只用另一只手扶发带。"""
    return [P(p, food=1, dx=-50., dy=-136., ds=.7, **{k: STAND[k] for k in HANDS0 if k[0] == 'n'}) for p in ps]


# ---------- 吃饭 ----------
def chew(k, base, kick=1.):
    """双手捧着小口吃：第 14 和 26 帧各咬一口，其余时间鼓着腮帮子嚼。28 帧一圈。"""
    a, b = pulse(k, 7, 17), pulse(k, 20, 28); w = TAU * k / 28; bite = a + b; up = abs(S(2 * w)) * (1 - bite)
    p = add(base, dy=-13. * bite, ny=-8. * bite, fy=-8. * bite, nb=-.45 * bite, fb=.45 * bite, hr=3.5 * bite + 1.6 * S(w), hy=5. * bite - 1.5 * up, sq=.012 * up, ah=5 * S(2 * w), er=4 * up, el=-4 * up, tl=8 * S(w), a1=9 * kick * S(w), a2=-9 * kick * S(w), skw=.01 * up)
    m = 6 if 9 <= k < 13 or 22 <= k < 25 else (7, 2)[k // 3 % 2] if not 13 <= k < 15 else 7; return P(p, mo=m, ey=1 if m == 6 else 5)


def take_bite(t, seat):
    """低头道谢，再张大嘴咬下第一口：从 t 开始，t+12 咬下，t+19 接上循环。"""
    y = seat['y']; return [(t, dict(hold='hr hy dy ny fy nb fb sq', ey=1)), (t + 1, dict(mo=6)), (t + 6, dict(hr=-8., hy=-3., dy=-130., ny=-136., fy=-134., er=10., el=-10., ah=-6.)), (t + 11, dict(hr=6., hy=6., dy=-146., ny=-148., fy=-146., nb=.55, fb=-.55, sq=.05)), (t + 12, dict(mo=7, ey=5)),
            (t + 15, dict(sq=-.01, ah=8., er=-4., el=4.)), (t + 17, dict(hr=0., hy=0., dy=seat['dy'], ny=seat['ny'], fy=seat['fy'], nb=1., fb=-1., sq=0., er=0., el=0., ah=0., ey=5))]


CARRY = P(STAND, food=1, dx=-50., dy=-136., ds=.7)
GRIP = {k: v for k, v in NIBBLE.items() if k not in DISCRETE}


def sit_down(seat=SEAT):
    """跳上椅子坐好（第 13 帧坐稳），把食物捧到胸前，眯眼笑着点点头。"""
    return [(3, dict(y=6., sq=.09, hr=3., ny=-108., fy=-92.)), (5, dict(f1=1, f2=1, gnd=0, fup=1, nf=1)), (8, dict(y=-50., sq=-.06, hr=-3., a1=-14., a2=16., er=-9., el=9.)), (12, dict(y=seat['y'], sq=.08, a1=seat['a1'], a2=seat['a2'], skw=.09, skh=-.16, er=9., el=-9., mo=8, ey=5, **GRIP)),
            (15, dict(sq=0., skw=seat['skw'], skh=seat['skh'], hr=0., er=0., el=0.)), (19, dict(hr=9., hy=4., ah=-9.)), (23, dict(hr=0., hy=0., ah=0.))]


def thanks(t):
    """双手合十低头：我吃饱啦。t 是低头的那一帧。"""
    flat = dict(nx=4., ny=-130., nl=34., nu=44., nb=1., na=-60., fx=20., fy=-128., fl=34., fu=44., fb=-1., fa=-60.); return [(1, dict(food=0, nf=3, ff=3, mo=7)), (t - 3, dict(mo=8, ey=2, **flat)), (t, dict(hr=9., hy=4., hold=' '.join(flat))), (t + 3, dict(hr=0., hy=0., hold=' '.join(flat)))]


def table_pst(n=27):
    a = thanks(6); return play(n, a + [(12, dict(y=-34., sq=-.05, fx=60., fy=-120., nx=-56., ny=-126., nl=26., nu=50., nb=1., na=0., fl=26., fu=45., fb=-1., fa=0., nf=2, ff=2, ey=1, mo=1)), (13, dict(f1=0, f2=0, gnd=1, fup=0)), (16, dict(y=5., sq=.09, a1=0., a2=0., skw=.08, skh=0., er=10., el=-10.)),
                               (17, dict(nf=1, ff=1)), (20, dict(y=-1., sq=-.02, er=-3., el=3.)), (23, dict(**{k: STAND[k] for k in STAND if k not in DISCRETE and k not in ('ux', 'uy', 'ua')}, ey=0, mo=0)), (26, {})], start=chew(0, SEAT))


def salt_part(t):
    """拿起盐瓶在食物上面撒四下，再放回去。t+26 拿起，t+41、52、63、74 各撒一下，t+91 放下。"""
    o = [(t + 17, dict(hold='nx ny fx fy nl fl nu fu fb fa dx dy hr hx')), (t + 24, dict(nx=-28., ny=-138., dx=4., dy=-134., fx=102., fy=-136., fl=34., fu=48., fb=-.6, fa=-60., ff=0, hr=5., ey=1, mo=8)), (t + 26, dict(hold='fx fy ux uy ua nx ny dx dy fb fl fu fa')),
         (t + 34, dict(fx=100., fy=-190., fl=40., fu=44., fb=1., fa=-10., ux=84., uy=-218., ua=-124., nx=-14., ny=-136., dx=20., dy=-132., hr=3.))]
    for i, k in enumerate((41, 52, 63, 74)): o += [(t + k - 3, dict(fy=-198., uy=-226., ua=-114., hr=1., ey=5 if i else 1)), (t + k, dict(fy=-182., uy=-210., ua=-134., hr=4.5, ah=(-1) ** i * 6.)), (t + k + 4, dict(fy=-190., uy=-218., ua=-124.))]
    return o + [(t + 82, dict(hold='fx fy ux uy ua nx ny dx dy hr ah fb fl fu fa', ey=1)), (t + 91, dict(fx=102., fy=-136., fb=-.6, fa=-60., ux=108.55, uy=-144.05, ua=0., hr=4., ah=0.)), (t + 93, dict(hold='fx fy fb fl fu fa hr nx ny dx dy')), (t + 94, dict(ff=1)), (t + 102, dict(hr=0., ey=5, **GRIP))]


def talk(n, style):
    """边吃边聊：食物拿在近侧手里，远侧的手比划，嘴一张一合。"""
    base = P(SEAT, nx=-26., ny=-138., dx=6., dy=-134., fx=52., fy=-126., fl=30., fu=44., fb=-1., fa=0., ff=1, ey=1, mo=1); e = n - 12; beat = lambda k, a, b: a <= k < b
    G = {1: (dict(fx=104., fy=-180., fl=38., fu=40., fb=.9, fa=10.), 2), 2: (dict(fx=96., fy=-198., fl=46., fu=42., fb=1., fa=0.), 5), 3: (dict(fx=30., fy=-156., fl=40., fu=28., fb=1., fa=0.), 3), 4: (dict(fx=92., fy=-150., fl=40., fu=46., fb=-.5, fa=-30.), 4)}
    g, hand = G[style]; back = {k: base[k] for k in g}; half = 12 + (n - 24) // 2; keys = [(10, {k: v for k, v in base.items() if k not in DISCRETE and v != SEAT[k]}), (12, dict(ff=hand, hold=' '.join(g))), (20, g), (half - 10, dict(hold=' '.join(g))), (half - 2, back), (half + 2, dict(hold=' '.join(g))), (half + 10, g), (e - 10, dict(hold=' '.join(g))),
        (e, dict(ff=1, hold='nx ny dx dy', **back)), (n - 2, {k: SEAT[k] for k in base if k not in DISCRETE and base[k] != SEAT[k]}), (n - 1, {})]
    o = []
    for k, p in enumerate(play(n, keys, start=SEAT)):
        on = ease(4, 14, k) * (1 - ease(e, n - 3, k)); w = TAU * k / 28; up = 1. if beat(k, 16, half - 6) or beat(k, half + 6, e - 6) else 0.; q = {}
        if style == 1: q = dict(fx=10 * S(3 * w) * up * on, hr=3 * S(w) * on)
        elif style == 2: q = dict(fy=-6 * abs(S(2 * w)) * up * on, hr=(3 + 3 * S(w)) * on, y=-3 * abs(S(2 * w)) * up * on)
        elif style == 3: q = dict(sq=.03 * abs(S(3 * w)) * up * on, hr=(5 + 2 * S(3 * w)) * on, hy=2 * abs(S(3 * w)) * on)
        else: q = dict(fy=8 * S(2 * w) * up * on, hr=-4 * S(w) * on, lean=2 * S(w) * on)
        p = add(p, **q, tl=8 * S(w), a1=9 * S(w) * on, a2=-9 * S(w) * on, ah=5 * S(2 * w) * on, er=4 * S(2 * w) * on, el=-4 * S(2 * w) * on)
        if 8 <= k < n - 8:
            laugh = style == 3 and up; p['ey'] = 5 if laugh else 2 if k % 47 in (30, 31, 32) else 1; p['mo'] = (1, 6)[k // 3 % 2] if laugh else (1, 5, 1, 8, 6, 5)[k // 4 % 6] if up else 8
        else: p['ey'], p['mo'] = 5, 7
        o.append(p)
    return o


def grains(o, ps, t):
    """盐粒：从瓶口往下落到食物上。"""
    for i, k0 in enumerate(t):
        for j in range(5):
            for a in range(10):
                k = k0 + j + a
                if k < len(o): p = ps[k0 + j]; s = .5 * (1 - a / 12); o[k].insert(0, dict(sym='salt_particle', frame=0, abgr=(1, 1, 1, 1), m=(s, 0, 0, s, p['ux'] - 27 + (j * 7 % 11 - 5) * (1 + a * .12), p['uy'] + 16 + a * a * .42 + a * 1.6)))
    return o


SEATS = {'': None, '_L': (-93.3, 1), '_R': (108.35, -1)}


def place(els, v, c, ends=False):
    """长餐桌左右两边的座位：整个人平移，右边的再左右翻过来。c 为 0 是站的位置，1 是坐下。"""
    if v is None: return els
    x, f = v; M = (f, 0, 0, 1, x * c if f > 0 else x * c - (0 if not ends else 8.3 * (1 - c)), 2.2 * c); return [dict(e, m=mul(M, e['m'])) for e in els]


def eating():
    o = {}
    for tag, v in SEATS.items():
        file = 'anim_eat_table' + tag; both = lambda ps, c, end=False: [place(fig(p), v if not (v and v[1] < 0 and c(k) == 0 and not end) else None, c(k), end) for k, p in enumerate(ps)]
        inn = lambda a: lambda k: ease(a + 2, a + 13, k); out = lambda k: 1 - ease(7, 17, k); on = lambda k: 1.; salty = lambda ps: [P(p, salt=1) for p in ps]
        pre = play(43, sit_down() + take_bite(23, SEAT), CARRY); loop = [chew(k, SEAT) for k in range(28)]; pst = table_pst(); salt = play(124, sit_down() + salt_part(0) + take_bite(104, SEAT), P(CARRY, salt=1))
        hat = lambda a: one_hand(fix_band(a, 13)); on_hat = lambda t: fix_band(24, t)
        o[file, 'working_pre'] = both(pre, inn(0)); o[file, 'working_loop'] = both(loop, on); o[file, 'working_pst'] = both(pst, out, True)
        o[file, 'hat_pre'] = both(hat(26) + pre, lambda k: inn(26)(k) if k >= 29 else 0.) if not v or v[1] > 0 else [fig(p) for p in hat(26)] + o[file, 'working_pre']; o[file, 'hat_pst'] = both(pst + on_hat(10), out, True)
        o[file, 'salt_pre'] = grains(both(salt, inn(0)), salt, (41, 52, 63, 74)) if not v else [place(e, v, inn(0)(k)) if not (v[1] < 0 and k < 3) else e for k, e in enumerate(grains([fig(p) for p in salt], salt, (41, 52, 63, 74)))]
        o[file, 'salt_hat_pre'] = [fig(P(p, salt=1)) for p in hat(31)] + o[file, 'salt_pre']; o[file, 'salt_loop'] = o[file, 'salt_hat_loop'] = both(salty(loop), on); o[file, 'salt_pst'] = both(salty(pst), out, True); o[file, 'salt_hat_pst'] = both(salty(pst + on_hat(10)), out, True)
        if v and v[1] < 0:  # 右边的座位：站起来以后转回正面，再扶发带
            for nm, ps in (('hat_pst', pst + on_hat(10)), ('salt_hat_pst', salty(pst + on_hat(10)))): o[file, nm][24:] = [fig(p) for p in ps[24:]]
        for i in range(1, 5): nm = f'convo_loop_0{i}'; o[file, nm] = both(salty(talk(len(kanim.load_anim(file.lower())[nm][1]), i)), on)
        if v:  # 盐瓶放在桌上不跟着人动
            for (f, a), fr in o.items():
                if f == file:
                    for e in fr:
                        for x in e:
                            if x['sym'] == 'saltshaker' and abs(x['m'][1]) < 1e-6: x['m'] = (-v[1], 0, 0, 1, 15.25 if v[1] > 0 else -.2, -141.85)
    F = 'anim_eat_floor'; sit = play(50, [(4, dict(y=8., sq=.06, hr=4., ny=-104., fy=-88., mo=8)), (8, dict(fup=1, f1=3, f2=3, skf=1, tf=2, nf=1)), (11, dict(y=42., sq=.08, a1=-62., a2=-58., skh=0., skw=.08, hl=.6, tl=6., ty=-8., er=10., el=-10., **GRIP)), (14, dict(ey=5)),
        (15, dict(y=38., sq=0., skw=.04, skh=.1, hl=.62, hr=0., er=0., el=0.)), (22, dict(hr=9., hy=4., ah=-9.)), (27, dict(hr=0., hy=0., ah=0.))] + take_bite(31, FLOOR), CARRY)
    up = lambda n, t: play(n, thanks(5) + [(8, dict(hold='y')), (10, dict(f1=0, f2=0, skf=0, tf=0, fup=0, ey=1, mo=1)), (13, dict(y=6., sq=.06, a1=0., a2=0., skw=0., skh=0., hl=1., tl=0., ty=0., nx=-50., ny=-104., nl=26., nu=50., nb=1., na=0., fx=60., fy=-92., fl=26., fu=45., fb=-1., fa=0.)), (14, dict(nf=1, ff=1)), (17, dict(y=-5., sq=-.03, er=-6., el=6.)),
        (21, dict(**{k: STAND[k] for k in STAND if k not in DISCRETE and k not in ('ux', 'uy', 'ua')}, ey=0, mo=0)), (n - 1, {})], chew(0, FLOOR, 0.))
    o[F, 'working_pre'] = [fig(p) for p in sit]; o[F, 'working_loop'] = [fig(chew(k, FLOOR, .5)) for k in range(28)]; o[F, 'working_pst'] = [fig(p) for p in up(35, 0)]
    o[F, 'hat_pre'] = [fig(p) for p in one_hand(fix_band(23, 12))] + o[F, 'working_pre']; o[F, 'hat_pst'] = [fig(p) for p in up(22, 0) + fix_band(21, 8)]
    return o


# ---------- 睡觉 ----------
def down(at_, dy=0.): return dict(x=LIE['x'] + at_[0], y=LIE['y'] + at_[1] + dy)


def sleeping(k, at_, n=56):
    """抱着尾巴睡：第 11 帧吸气、第 26 帧呼气，呼气时鼻涕泡变大，尾巴尖和耳朵偶尔动一下。"""
    out = ease(24, 46, k) - ease(50, 56, k) - ease(0, 8, k) * 0; brt = ease(4, 22, k) * (1 - ease(26, 48, k)); w = TAU * k / n; tw = pulse(k, 30, 35) - .6 * pulse(k, 34, 39)
    p = P(LIE, **down(at_)); p = add(p, sq=.05 * brt, hx=1.5 * brt, hr=-1.6 * brt, tl=2.5 * S(w), er=9 * tw, ah=3 * S(w - .6), ny=-2 * brt, fy=-2 * brt); p['bub'] = .25 + .75 * out if 0 <= out else 0.; p['mo'] = 3 if k >= 24 else 8; return p


LYING = {k: v for k, v in LIE.items() if k not in DISCRETE}; FLIP = {k: v for k, v in LIE.items() if k in DISCRETE}; SITTING = {k: v for k, v in SIT.items() if k not in DISCRETE and k not in ('x', 'y')}; SITFLIP = {k: v for k, v in SIT.items() if k in DISCRETE}
def lying(at_): return {**LYING, **down(at_), 'bub': .25}
def seated(at_): return {**SITTING, 'gnd': int(at_ is GROUND), 'x': LIE['x'] + at_[0] + (68. if at_ is BED else 40.), 'y': SIT['y'] + at_[1]}
UPRIGHT = {k: STAND[k] for k in STAND if k not in DISCRETE and k not in ('ux', 'uy', 'ua')}


def fall_asleep(t, at_):
    """从坐着往旁边一倒，抱着尾巴躺好。t 是落下的那一帧。"""
    return [(t - 6, dict(hold=' '.join(LYING))), (t - 2, {**FLIP, 'ey': 4, 'mo': 5}), (t, {**lying(at_), 'sq': .07, 'bub': 0.}), (t + 2, dict(ey=2, mo=8)), (t + 4, dict(sq=0., bub=0.))]


def get_up(t0, t1, at_):
    """从躺着撑起来坐好：t0 开始，t1 坐稳。"""
    return [(t0, dict(hold=' '.join(LYING))), (t0 + 2, {**SITFLIP, 'gnd': int(at_ is GROUND), 'ey': 6, 'mo': 5}), (t1 - 2, {**seated(at_), 'rot': -4., 'bub': 0.}), (t1 + 1, dict(rot=0., hr=6., er=-8., el=8.))]


def back_to_bed(t, n, at_): return fall_asleep(t, at_)[:-1] + [(n - 2, dict(sq=0., bub=.25)), (n - 1, {})]


def upset(n, at_, kind, land):
    """被吵醒：光照、害怕、寒冷时都先坐起来，再倒回去继续睡。"""
    s = sleeping(0, at_); a = land - 8; keys = [(3, dict(ey=6, mo=5, bub=0.)), *get_up(7, 17, at_)]
    if kind == 'light':  # 迷迷糊糊坐着，抬手挡光，再揉揉眼睛
        keys += [(22, dict(hold='nx ny nl nu nb hr')), (30, dict(nx=6., ny=-206., nl=44., nu=36., nb=-1., nf=3, na=30., hr=8., ey=4, mo=4)), (62, dict(hold='nx ny nl nu nb na hr')), (70, dict(nx=SIT['nx'], ny=SIT['ny'], nl=34., nu=50., nb=1., na=0., hr=8., ey=6, mo=5)), (82, dict(hr=13.)), (86, dict(hr=2.)), (99, dict(hold='hr nx ny nl nu nb fx fy fl fu fb')),
                 (108, dict(nx=-14., ny=-186., nl=42., nu=30., nb=-1., nf=1, hr=4., ey=4, mo=5)), (166, dict(hold='nx ny nl nu nb fx fy fl fu fb hr')), (174, dict(nx=SIT['nx'], ny=SIT['ny'], nl=34., nu=50., nb=1., nf=3, fx=SIT['fx'], fy=SIT['fy'], fl=34., fu=45.3, fb=-1., ff=3, ey=6, mo=5))]
    elif kind == 'afraid': keys += [(20, dict(ey=1, mo=4)), (30, dict(hold='hr hx')), (36, dict(hr=-9., hx=-6.)), (62, dict(hold='hr hx')), (70, dict(hr=9., hx=6., er=-14., el=14.)), (98, dict(hold='hr hx')), (106, dict(hr=-7., hx=-5.)), (126, dict(hold='hr hx')), (134, dict(hr=5., hx=0., ey=4)), (150, dict(ey=6, mo=5))]
    else: keys += [(20, dict(ey=4, mo=4)), (60, dict(hold='hr')), (68, dict(hr=9., hy=4.)), (110, dict(ey=6)), (118, dict(ey=4)), (150, dict(hold='hr hy', mo=5))]
    keys = [q for q in keys if q[0] < a] + [(a, dict(hold='hr hx hy er el', ey=6, mo=5))] + back_to_bed(land, n, at_); o = []
    for k, p in enumerate(play(n, keys, s)):
        on = ease(17, 26, k) * (1 - ease(a - 4, a, k))
        if kind == 'light': rub = 1. if 110 <= k < 166 else 0.; p = add(p, nx=4 * rub * S(k * .9), ny=4 * rub * C(k * .9), hr=2 * rub * S(k * .45), ah=5 * on * S(k * .12), tl=5 * on * S(k * .1))
        elif kind == 'afraid':
            p = add(p, x=.9 * on * S(k * 2.4), hr=.7 * on * S(k * 2.1), ah=4 * on * S(k * 1.6), tl=3 * on * S(k * 2.2))
            if p['ey'] == 1 and k % 41 in (12, 13, 14): p['ey'] = 2
        else: p = add(p, x=1.6 * on * S(k * 2.5), hr=1.2 * on * S(k * 2.2 + 1), ny=1.5 * on * S(k * 2.3), fy=1.5 * on * S(k * 2.3 + 1), ah=6 * on * S(k * 1.9), er=5 * on * S(k * 2.1), el=-5 * on * S(k * 2.1), tl=4 * on * S(k * 2.4))
        o.append(p)
    return o


def disturbed(n, at_):
    """被声音吵到：没起来，耳朵一抖，睁眼瞄一下，缩了缩又睡着。"""
    return play(n, [(3, dict(ey=1, mo=5, er=16., bub=0., hr=-6., hold='sq')), (6, dict(er=-8., sq=.03)), (9, dict(er=12.)), (13, dict(er=0., sq=0.)), (18, dict(ey=6)), (24, dict(hold='hr')), (30, dict(hr=3., ey=4, mo=4, sq=.05)), (36, dict(hold='sq hr')), (n - 10, dict(hr=-2., sq=0., ey=2, mo=8)), (n - 4, dict(bub=.25)), (n - 1, {})], sleeping(0, at_))


def sleep():
    o = {}; B, F = 'anim_sleep_bed', 'anim_sleep_floor'
    hop = lambda n: [(2, dict(y=7., sq=.09, hr=5., ey=6, mo=5)), (6, dict(hold='rot')), (7, dict(gnd=0, fup=1)), (9, dict(y=-96., x=24., sq=-.05, ny=-124., fy=-122.)), (12, {**FLIP, 'ey': 2, 'mo': 8}), (15, {**lying(BED), 'bub': 0., 'sq': .08}), (18, dict(sq=-.01)), (n - 2, dict(sq=0., bub=.25)), (n - 1, {})]
    leave = lambda n: [(1, dict(ey=6, mo=5, bub=0., hold='sq')), (4, dict(sq=.05, hr=4., hold='rot x y')), (6, {**SITFLIP, 'ey': 6}), (9, dict(rot=0., x=22., y=-66., a1=0., a2=0., sq=-.04)), (10, dict(f1=0, f2=0, skf=0, tf=0, tm=0, fup=0, nf=1, ff=1, gnd=1)), (13, {**UPRIGHT, 'y': 7., 'sq': .08}), (17, dict(y=0., sq=0., ey=0, mo=0)), (n - 1, {})]
    yawn = lambda n, t: play(n, [(t - 9, dict(ey=6, mo=5, hold='nx ny nl nu nb na hr')), (t - 3, dict(nf=3)), (t, YAWN), (t + 8, dict(hold='nx ny nl nu nb na hr', mo=5, ey=6)), (n - 3, dict(nf=1, hr=0., **{k: STAND[k] for k in ('nx', 'ny', 'nl', 'nu', 'nb', 'na')})), (n - 1, {})])
    f = lambda ps: [fig(p) for p in ps]; loop = lambda q: f(sleeping(k, q) for k in range(56))
    o[B, 'working_pre'] = f(play(22, hop(22))); o[B, 'working_loop'] = loop(BED); o[B, 'working_pst'] = f(play(22, leave(22), sleeping(0, BED)))
    o[B, 'hat_pre'] = f(yawn(26, 11)) + o[B, 'working_pre']; o[B, 'hat_pst'] = o[B, 'working_pst'] + f(fix_band(24, 10))
    o[F, 'working_pre'] = f(play(36, [(1, dict(ey=6, mo=5)), (3, dict(hold='nx ny nl nu nb hr')), (5, dict(nf=3)), (8, YAWN), (15, dict(hold='nx ny nl nu nb hr x y', mo=5, ey=6)), (18, {**SITFLIP, 'gnd': 1}), (22, {**seated(GROUND), 'sq': .07}), (25, dict(sq=0., hr=8., ey=2))] + fall_asleep(30, GROUND)[:-1] + [(34, dict(sq=0., bub=.25)), (35, {})]))
    o[F, 'working_loop'] = loop(GROUND)
    o[F, 'working_pst'] = f(play(67, [(3, dict(ey=6, mo=5, bub=0.)), *get_up(8, 19, GROUND), (24, dict(hold='x y a1 a2 nx ny fx fy hr')), (27, dict(f1=0, f2=0, skf=0, tf=0, tm=0, fup=0, gnd=1, nf=1, ff=1)), (30, {**UPRIGHT, 'y': 6., 'sq': .07}), (34, dict(y=0., sq=0., ey=6)), (37, dict(hold='nx ny nl nu nb fx fy fl fu fb hr sq y', ff=2, nf=2, fup=1)),
        (44, dict(nx=-105., ny=-215., nl=50., nu=50., nb=1., fx=131., fy=-215., fl=50., fu=50., fb=-1., sq=-.05, hr=-6., ey=4, mo=6, er=12., el=-12.)), (52, dict(hold='nx ny nl nu nb fx fy fl fu fb hr sq y er el')), (54, dict(ey=5, mo=1)), (59, dict(fup=0, nf=1, ff=1)), (61, dict(**UPRIGHT, ey=0, mo=0)), (66, {})], sleeping(0, GROUND)))
    for file, q, n in ((B, BED, (197, 54, 173, 173)), (F, GROUND, (196, 67, 166, 166))):
        o[file, 'interrupt'] = f(upset(n[0], q, 'light', n[0] - 5)); o[file, 'interrupt_light'] = f(disturbed(n[1], q)); o[file, 'interrupt_afraid'] = f(upset(n[2], q, 'afraid', n[2] - 6)); o[file, 'interrupt_cold'] = f(upset(n[3], q, 'cold', n[3] - 6))
    return o


def clips():
    """睡觉和吃饭的全部动作：{(文件, 动作名): [每帧元素]}"""
    return {k: [e + extras(k[0], k[1], i, len(fr), e) for i, e in enumerate(fr)] for k, fr in {**eating(), **sleep()}.items()}


if __name__ == '__main__':
    import sys
    from render import draw
    from PIL import Image
    d = HandDupe(); q = eval('(' + open(sys.argv[2], encoding='utf8').read() + ')'); n = 6; s = Image.new('RGB', (n * 400, 420 * ((len(q) + n - 1) // n)))
    for i, p in enumerate(q): s.paste(draw(fig(p), d, size=(400, 420), origin=(200, 380), scale=1, bg=(225, 228, 232, 255)).convert('RGB'), (i % n * 400, i // n * 420))
    s.save(sys.argv[1])
