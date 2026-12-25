"""单独设计的动作：操作机器（anim_interacts_* 里“生产和机器”那一类）。

机器和小人是两份动画同时放，手脚必须落在原版的位置上才碰得到机器。所以每一帧分三步：
1. trace()：从原版读出胯、脖子、手、脚在哪里，换算成 fig() 的参数。身体的倾斜由胯和脖子的连线决定，头不会偏到脖子后面。
2. ACTS：每台机器自己的表演（表情、点头、蹦跳、使劲），写成对参数的改动。身体怎么动，手都留在机器上。
3. soften()：尾巴、头发、裙子、耳朵按身体的加速度甩动，循环动作首尾相接。"""
import fnmatch, functools
import kanim, motion
from daily import *
from dupe import BODY, HAND, SLEEVE, around, part

PRE = 'anim_interacts_'
det = lambda m: m[0] * m[3] - m[1] * m[2]
FLIP_X = (-1, 0, 0, 1, 0, 0)
SOFTS = ('tl', 'ha', 'hs', 'sk', 'skw', 'skh', 'ah', 'er', 'el', 'hl')


def inv(m):
    a, b, c, d, x, y = m; k = a * d - b * c; return (d / k, -b / k, -c / k, a / k, (c * y - d * x) / k, (b * x - a * y) / k)


HEAD0I, TORSO0I = inv(HEAD0), inv(TORSO0)
UP0 = float(np.degrees(np.arctan2(NECK[1] - HIP[1], NECK[0] - HIP[0]))); LONG0 = float(np.hypot(NECK[1] - HIP[1], NECK[0] - HIP[0]))
IDLE_HAND = {e['frame'] for e in kanim.load_anim('anim_idles_default')['idle_default'][1][0] if e['sym'] == 'hand_paint'}
unit = lambda v: np.asarray(v, float) / (float(np.hypot(*v)) or 1e-6)
turn = lambda a, b: float(np.degrees(np.arctan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1])))
wrap = lambda a: (a + 180) % 360 - 180


# ---------- 第一步：读原版 ----------
def arms_of(f, M):
    """每只手配上自己的袖口和袖子：[(手, 手肘, 肩膀, 画在哪个位置, 帧号, 矩阵)]，坐标已经换成朝右。"""
    pick = lambda s: [(i, e, mul(M, e['m'])) for i, e in enumerate(f) if e['sym'] == s]; cuffs, sleeves, o = pick('arm_lower_sleeve'), pick('arm_sleeve'), []; far = lambda p, q: float(np.hypot(p[0] - q[0], p[1] - q[1]))
    for i, e, m in pick('hand_paint'):
        h = m[4:]; c = min(cuffs, key=lambda c: far(c[2][4:], h), default=None); c = c if c and far(c[2][4:], h) < 70 else None
        if c: cuffs = [x for x in cuffs if x is not c]
        w = c[2][4:] if c else h
        def miss(s): z = mul(s[2], rot(SLEEVE.get(s[1]['frame'], 0))); L = 49 if s[1]['frame'] < 3 else 96; return far((z[2] * L + z[4], z[3] * L + z[5]), w)
        s = min(sleeves, key=miss, default=None)
        if s: sleeves = [x for x in sleeves if x is not s]
        o.append((h, w, s[2][4:] if s else None, i, e['frame'], m))
    return o


def trace(fs):
    """原版的每一帧 -> 参数。手的位置 wn、wf 是世界坐标，legs 是两条腿的矩阵。"""
    o = []; last = None
    for f in fs:
        g = lambda s: next((e for e in f if e['sym'] == s), None); t, h = g('torso'), g('snapto_headshape'); r = dict(shown=bool(t and h))
        if not r['shown']: o.append(dict(o[-1], shown=False) if o else dict(r)); continue
        r['mir'] = det((h if h['frame'] != 1 else t)['m']) < 0; M = FLIP_X if r['mir'] else (1, 0, 0, 1, 0, 0); tm, hm = mul(M, t['m']), mul(M, h['m'])
        if det(tm) < 0: tm = mul(tm, FLIP_X)
        if det(hm) < 0: hm = mul(hm, FLIP_X)
        hip = at(mul(tm, TORSO0I), HIP); H = mul(hm, HEAD0I); neck = at(H, NECK); v = np.subtract(neck, hip)
        r.update(hip=hip, th=wrap(float(np.degrees(np.arctan2(v[1], v[0]))) - UP0), long=float(np.hypot(*v)) / LONG0, head=angle(hm), neck=neck, hd={1: 2, 2: 1, 3: 3}.get(h['frame'], 0), M=M, tm=tm, orig=f)
        r['bk'] = int(r['hd'] == 2 or r['hd'] == 1 and 20 <= t['frame'] < 25); r['ti'], r['hi'] = f.index(t), f.index(h); r['hm'] = hm
        r['legs'] = [(min(e['frame'], 3), mul(M, e['m'])) for e in f if e['sym'] == 'leg_skin'][:2]; r['arms'] = arms_of(f, M)
        r['eye'], r['mouth'] = (g(s)['frame'] if g(s) else None for s in ('snapto_eyes', 'snapto_mouth')); o.append(r)
    first = next((x for x in o if x['shown']), None)
    o = [x if 'hip' in x else dict(first, shown=False) for x in o]
    for a, b in zip(o, o[1:]):  # 角度连起来，翻跟头时不会突然跳回去；左右翻面时重新开始
        if a['mir'] == b['mir']:
            for k in ('th', 'head'): b[k] = a[k] + wrap(b[k] - a[k])
    sides(o); return o


def sides(o):
    """哪只是近侧的手：肩膀在左边的那只，同时不让两只手突然对调。"""
    want = []
    for r in o:
        a = r['arms']; I = inv(r['tm']); x = [at(I, q[2])[0] if q[2] else None for q in a]
        if len(a) > 2: a = r['arms'] = sorted(a, key=lambda q: q[2] is None)[:2]; x = [at(I, q[2])[0] if q[2] else None for q in a]
        if len(a) == 2: c = 0. if None in x else x[0] - x[1]; want.append([(0, 1), (1, 0), c])
        elif a: c = (x[0] if x[0] is not None else at(I, a[0][0])[0]); want.append([(0, None), (None, 0), c * 2])
        else: want.append([(None, None), (None, None), 0.])
    cost, back = [np.array([want[0][2], -want[0][2]])], []
    for i in range(1, len(o)):
        A, B = o[i - 1], o[i]; same = A['mir'] == B['mir'] and A['bk'] == B['bk']; T = np.zeros((2, 2))
        for p in (0, 1):
            for q in (0, 1):
                d = 0.
                for s in (0, 1):
                    u, w = want[i - 1][p][s], want[i][q][s]
                    if same and u is not None and w is not None: d += float(np.hypot(*np.subtract(A['arms'][u][0], B['arms'][w][0])))
                T[p, q] = d * 2
        z = cost[-1][:, None] + T; back.append(z.argmin(0)); cost.append(z.min(0) + np.array([want[i][2], -want[i][2]]))
    j = int(cost[-1].argmin()); pick = [j]
    for b in back[::-1]: j = int(b[j]); pick.append(j)
    for r, w, j in zip(o, want, pick[::-1]): r['n'], r['f'] = (None if q is None else r['arms'][q] for q in w[j])


def smooth(v, w=1):
    v = np.asarray(v, float); k = np.array([1., 2., 1.]) if w == 1 else np.array([1., 2., 3., 2., 1.]); r = len(k) // 2; return np.convolve(np.pad(v, r, 'edge'), k / k.sum(), 'valid')


SIDE = {'n': (SN, 50., 1.), 'f': (SF, 45.3, -1.)}


def short(m):
    """原版快速移动时把腿拉成一片残影，我们的腿最多拉长这么多。"""
    a, b, c, d, x, y = m; i, j = np.hypot(a, b) or 1., np.hypot(c, d) or 1.; i, j = min(1., 1.15 / i), min(1., 1.35 / j); return a * i, b * i, c * j, d * j, x, y


def to_params(o):
    """trace 的结果 -> 每帧的 fig 参数，外加 wn、wf（手的世界坐标）、legs 等。"""
    ps = []
    for r in o:
        th = r['th']; low = .4 + .6 * ease(.35, .85, r['long']); th = th * low if abs(th) < 90 else th  # 蹲着时原版把上身画得很短，连线的角度会夸大
        if r['bk'] and abs(th) < 90: th = 34 * np.tanh(th / 34)  # 背对镜头弯太低，头发会把手全挡住
        lean = float(np.clip(th, -26, 26)); p = P(STAND, x=r['hip'][0] - HIP[0], y=r['hip'][1] - HIP[1], lean=lean, rot=th - lean, sq=float(np.clip((1 - r['long']) * .55, -.07, .12)), bk=r['bk'], hd=0 if r['hd'] == 3 else r['hd'], fup=0, gnd=0)
        if abs(th - r['th']) > 1: p['x'] += .6 * (r['neck'][0] - at(upper(p), NECK)[0])
        R = mul(inv(upper(p)), mul(r['hm'], HEAD0I)); q = at(R, NECK); p.update(hr=wrap(r['head'] - angle(HEAD0) - th), hx=float(np.clip(q[0] - NECK[0], -5, 5)), hy=float(np.clip(q[1] - NECK[1], -7, 6)))
        if r['bk'] and r['hd'] == 2: p.update(tf=1)
        p.update(shown=r['shown'], mir=int(r['mir']), legs=[(fr, short(m)) for fr, m in r['legs']], src=r, kx=0., ky=0., hold=90., freen=0, freef=0)
        for s in 'nf':
            a = r[s]; S0, up, b0 = SIDE[s]; U = upper(p)
            if a is None: p['w' + s] = at(U, (STAND[s + 'x'], STAND[s + 'y'])); p[s + 'z'] = 0; p['gone' + s] = 1; p[s + 'dir'] = None; p['mv' + s] = (0., 0.); continue
            h, e, sh, i, fr, m = a; sh = sh or at(U, S0); d = np.subtract(h, sh); L = float(np.hypot(*d)) or 1.; w = np.subtract(e, sh); bend = (d[0] * w[1] - d[1] * w[0]) / L
            p[s + 'b'] = float(np.clip(-bend / 9, -1, 1)); p[s + 'l'] = float(np.clip(np.hypot(*np.subtract(h, e)), 19.6, 40)); p[s + 'u'] = up; p['gone' + s] = 0
            tools = [mul(r['M'], x['m'])[4:] for x in r['orig'] if tool(x['sym']) and x['sym'] != 'snapto_rgthand']; g = h
            if r['hd'] in (0, 2) and not any(np.hypot(*np.subtract(t, h)) < 45 for t in tools): g = around(h, mul(upper(p), mul(about(NECK, p['hr'], p['hx'], p['hy']), HEAD0)))[0]
            p['w' + s] = h; p['mv' + s] = (g[0] - h[0], g[1] - h[1]); k = np.hypot(m[2], m[3]) or 1.; p[s + 'dir'] = (m[2] / k, m[3] / k)
            low = at(inv(U), h)[1] > -128; p[s + 'f'] = (1 if low else 2) if fr in IDLE_HAND else HAND.get(fr, 1)
            p[s + 'z'] = 0 if i > r['ti'] else 2 if i < r['hi'] else 1
        ps.append(p)
    for s in 'nf':  # 手肘的弯向和长短慢慢变，不突然折过来
        for k in ('b', 'l'):
            v = [p[s + k] for p in ps]
            for p, x in zip(ps, smooth(v, 2) if len(v) > 4 else v): p[s + k] = float(x)
    return ps


def head_m(p): return mul(mul(upper(p), about(NECK, p['hr'], p['hx'], p['hy'])), HEAD0)


def in_head(p, q, grow=0.):
    """点 q 在头的轮廓里有多深：1 是正好在边上，越小越靠里。"""
    x, y = at(inv(head_m(p)), q); return float(np.hypot((x - 3) / (84 + grow), (y + 71) / (80 + grow)))


def reveal(ps, cyc):
    """手不能被头发挡住，也不能挡住脸：背对镜头时挪到头发外面，正面和侧面时挪到头的轮廓边上。挪动的量前后平滑，手不会突然跳。"""
    n = len(ps)
    for s, side in (('n', -1), ('f', 1)):
        D = np.zeros((n, 2)); was = side; face_ = 0
        for i, p in enumerate(ps):
            if p.get('done') or p['gone' + s] or not p['shown']: was = side; face_ = 0; continue
            m_ = p['mv' + s]; D[i] = m_; q = tuple(np.add(p['w' + s], m_))
            if p['bk']:
                U = upper(p); x, y = at(inv(U), q); w = 88 - 8 * ease(-130, -100, y) - 30 * ease(-70, -40, y); c = 10.; face_ = 0
                if y < -235: continue
                if p[s + 'z'] == 0: p[s + 'z'] = 1
                k = np.sign(x - c) or side; was = k if abs(x - c) > 24 else was; edge = c + was * w; d = 0.
                if abs(x - c) < w + 4: d = edge + was * 4 * abs(x - c) / w - x
                D[i] += np.subtract(at(U, (x + d, y)), at(U, (x, y)))
            elif p[s + 'z'] == 2 or p['hd'] == 0 and p[s + 'z'] == 1 and in_head(p, q) < 1:
                H = head_m(p); x, y = at(inv(H), q); u = np.array([(x - 3) / 92, (y + 66) / 80]); r = float(np.hypot(*u))
                if r >= 1.: face_ = 0; continue
                if abs(u[0]) > .25 or not face_: face_ = np.sign(u[0]) or 1
                # 往外推：靠近下巴的往下，其余往两边
                down = ease(.2, .75, u[1]); e = np.array([face_ * np.sqrt(max(0., 1 - min(1., u[1] ** 2))), u[1]]); g = np.array([u[0], np.sqrt(max(0., 1 - min(1., u[0] ** 2)))]); t = e * (1 - down) + g * down; t = t / max(np.hypot(*t), 1e-3)
                D[i] = np.subtract(at(H, (3 + t[0] * 92, -66 + t[1] * 80)), q) + m_
            else: face_ = 0
        if any(p['free' + s] for p in ps): D *= np.array([[1. - p['free' + s]] for p in ps])  # 表演里自己安排好的手，不再挪
        r = 4; K = np.hanning(2 * r + 3)[1:-1]; K /= K.sum()
        for j in (0, 1): D[:, j] = np.convolve(np.pad(D[:, j], r, 'wrap' if cyc else 'edge'), K, 'valid')
        for p, d in zip(ps, D): p['dv' + s] = d; p['w' + s] = (p['w' + s][0] + d[0], p['w' + s][1] + d[1])
        B = []
        for p in ps:  # 手肘别横在脸上：另一边弯能避开就换一边
            b_ = p[s + 'b']
            if not p['bk'] and not p.get('done') and not p['gone' + s]:
                S0 = at(upper(p), SIDE[s][0]); go = lambda z: in_head(p, elbow(S0, p['w' + s], p[s + 'u'], p[s + 'l'], z)); out_ = side * -1.
                if go(b_) < .95 and go(out_) > go(b_) + .1: b_ = out_
            B.append(b_)
        for p, x in zip(ps, smooth(B, 2) if n > 4 else B): p[s + 'b'] = float(x)


def upper(p): return mul(mul((1, 0, 0, 1, p['x'], p['y']), about(HIP, p['rot'], sx=1 + p['sq'] * .6, sy=1 - p['sq'])), about(HIP, p['lean']))


CALMS = {'snapto_neck', 'snapto_headfx', 'snapto_pivot', 'snapto_chest'}


def tool(s): return s not in BODY and s not in CALMS and s != 'nose'


# ---------- 第三步：软的部位 ----------
def chase(v, w, z, init=None):
    """弹簧跟着 v 走，返回比 v 落后多少。w 越大越紧，z 越大越不晃。"""
    x = v[0] if init is None else v[0] - init[0]; u = 0. if init is None else init[1]; o = []
    for t in v:
        for _ in range(2): u += (-w * w * (x - t) - 2 * z * w * u) * .5; x += u * .5
        o.append(t - x)
    return np.array(o), (o[-1], u)


SQ = lambda v, m: m * np.tanh(np.asarray(v) / m)


def soften(ps, cyc, drop=None):
    """按胯和头的运动算出尾巴、头发、裙子、呆毛和耳朵的摆动，加到参数上。cyc 是循环动作：先空转两圈再取。"""
    n = len(ps); R = 3 if cyc else 1; f = np.array([-1. if p['mir'] else 1. for p in ps])
    hip = np.array([(p['x'] * s, p['y']) for p, s in zip(ps, f)]); hp = [at(mul(upper(p), about(NECK, p['hr'], p['hx'], p['hy'])), (NECK[0], NECK[1] - 60)) for p in ps]; hp = np.array([(a * s, b) for (a, b), s in zip(hp, f)])
    ang = np.array([(p['rot'] + p['lean']) * s for p, s in zip(ps, f)]); ang = np.degrees(np.unwrap(np.radians(ang))); hd = np.degrees(np.unwrap(np.radians(np.array([p['hr'] + p['rot'] + p['lean'] for p in ps]) * f)))
    def go(v, w, z, wind=False):
        turnn = v[-1] - v[0] if wind and abs(v[-1] - v[0]) > 180 else 0.; turnn = round(turnn / 360) * 360.
        t = np.concatenate([v + turnn * i for i in range(R)]); return chase(t, w, z)[0][-n:]
    hx, hy, px, py = go(hip[:, 0], .30, .32), go(hip[:, 1], .34, .35), go(hp[:, 0], .34, .38), go(hp[:, 1], .4, .35); a, b = go(ang, .32, .4, True), go(hd, .5, .3, True)
    add_ = dict(tl=SQ((hx * .55 + hy * .5) * 1. - a * f * 0 - a * .25, 26), ha=SQ(px * .22 - a * .3, 13), hs=SQ(px * -.0022, .13), hl=SQ(-py * .003, .1), sk=SQ(hx * .16 - a * .12, 9), skw=SQ(np.abs(hy) * .0022, .07), skh=SQ(-hy * .003, .09), ah=SQ(-px * .5 - b * .5 + py * .25, 22), er=SQ(py * .55 + b * .15, 16), el=SQ(-py * .55 + b * .15, 16))
    for i, p in enumerate(ps):
        s = f[i]
        for k, v in add_.items(): p[k] = p[k] + float(v[i]) * (s if k in ('tl', 'ha', 'hs', 'sk', 'ah') else 1.)
    return ps


def rim(sym, frame):
    """部件最外圈的几个点，用来量有没有伸到地面以下。"""
    im, cx, cy, w, h = part(sym, frame); a = np.asarray(im)[..., 3] > 60; H, W = a.shape; o = []
    for t in np.linspace(0, TAU, 24, endpoint=False):
        yy, xx = np.nonzero(a); i = int((xx * np.cos(t) + yy * np.sin(t)).argmax()); o.append(((xx[i] / W - .5) * w + cx, (yy[i] / H - .5) * h + cy))
    return o


rim = functools.lru_cache(None)(rim)
lowest = lambda m, sym, fr: max(at(m, q)[1] for q in rim(sym, fr))


def ground(ps):
    """蹲下、趴下时，头、头发和尾巴都留在地面以上。"""
    for p in ps:
        if p.get('done') or not p['shown'] or p['y'] > 60: continue
        d = lowest(head_m(p), 'aidupe_head', min(p['hd'], 2)) - 4
        if d > 0: p['y'] -= d; p['ky'] -= d
        ang = p['rot'] + p['lean']; hy = at(upper(p), NECK)[1]; p['prone'] = abs(wrap(ang)) > 60 and hy > -75
        if abs(wrap(ang)) < 60 and not p['bk']:
            L = float(np.clip((-hy - 12) / 150, .5, 1)); p['hf'] = 0 if L > .87 else 1 if L > .62 else 2; p['hl'] = p['hl'] * L / (1., .75, .5)[p['hf']]
        B = mul((1, 0, 0, 1, p['x'], p['y']), about(HIP, p['rot'])); tail = lambda: lowest(mul(mul(B, (1, 0, 0, 1, p['tx'] - 2.9, p['ty'] - 62.7)), rot(p['tl'], s=p['ts'])), 'aidupe_tail', 0)
        for _ in range(24):
            if tail() <= 5: break
            p['tl'] += 2.5
        p['ty'] -= max(0., tail() - 5)


# ---------- 拼成一帧 ----------
def elbow(s, h, up, lo, bend):
    v = np.subtract(h, s); d = float(np.hypot(*v)) or 1e-3; k = max(1., d / (up + lo - .3)); up, lo = up * k, lo * k; d = max(d, abs(up - lo) + .5); v = unit(v)
    a = bend * np.arccos(np.clip((up * up + d * d - lo * lo) / (2 * up * d), -1, 1)); return np.asarray(s) + np.array([v[0] * np.cos(a) - v[1] * np.sin(a), v[0] * np.sin(a) + v[1] * np.cos(a)]) * up


def compose(p):
    """参数 -> 元素。手回到世界坐标里的落点；道具跟着手，按原版的前后关系插进去。"""
    r = p['src']
    if p.get('done'): return props(p['done'], p, r)
    if not p['shown']: return [dict(e) for e in r['orig'] if e['sym'] in CALMS]
    els = [e for e in fig(P(p, fup=0)) if e['sym'].startswith('aidupe') and e['sym'][7:] not in ('hand', 'cuff', 'sleeve')]; U = upper(p); legs = iter(p['legs'])
    for e in els:
        if e['sym'] != 'aidupe_leg': continue
        g = next(legs, None)
        if g is None: continue
        fr, (a, b, c, d, x, y) = g; ex, ey = SOLE[fr]; x, y = x + p['kx'], y + p['ky']
        if y > -90: y -= max(0, max(b * (ex + u) + d * (ey + 14) + y for u in (-10, 20)) - 3)  # 鞋底不低于地面
        e.update(frame=fr, m=(a, b, c, d, x, y))
    if p.get('prone'): i = next(i for i, e in enumerate(els) if e['sym'] == 'aidupe_hair'); els[i] = dict(els[i], frame=4, m=(-1, 0, 0, 1, at(U, NECK)[0] + 18, -3))
    for s in 'fn':
        if p['gone' + s]: continue
        S0, h, m = at(U, SIDE[s][0]), p['w' + s], -1 if s == 'f' else 1; bend, turn_ = p[s + 'b'], p[s + 'a']
        if p[s + 'dir'] is not None: turn_ += m * float(np.clip(turn(np.subtract(h, elbow(S0, h, p[s + 'u'], p[s + 'l'], bend)), p[s + 'dir']), -40, 40))
        low, up = limb(p, S0, h, p[s + 'u'], p[s + 'l'], bend, p[s + 'f'], turn_, s == 'f'); z = p[s + 'z']; find = lambda k: next(i for i, e in enumerate(els) if e['sym'] == 'aidupe_' + k)
        if z == 0: i = max(k for k, e in enumerate(els) if e['sym'] in ('aidupe_torso', 'aidupe_leg')) + 1; els[i:i] = low + up
        elif p['bk'] and z == 1: i = find('skirt'); els[i:i] = low + up  # 背对镜头：手在头发后面、裙子前面
        elif p['bk']: els[0:0] = low + up
        else:
            i = find('skirt'); els[i:i] = up; mid = [e for e in low if e['sym'] == 'aidupe_sleeve']
            if mid and in_head(p, elbow(S0, h, p[s + 'u'], p[s + 'l'], bend)) < 1.05: els[i:i] = mid; low = low[:2]  # 手肘在头的后面：只有手和袖口在前面
            els[0:0] = low
    if p.get('pop'): H = next(e['m'] for e in els if e['sym'] == 'aidupe_head'); els[0:0] = [E('fx', kd, rot(dg, *at(H, (x, y)), sz), min(1., al)) for kd, x, y, sz, al, dg in p['pop'] if al > .03 and sz > .05]
    if p['mir']: els = [dict(e, m=mul(FLIP_X, e['m'])) for e in els]
    return props(els, p, r)


def props(body, p, r):
    """挂点和道具。原版画在身体前面的，插到拿着它的那只手后面；其余的画在身后。"""
    f = r['orig']; have = set(); front, back = [], []; sgn = -1 if p['mir'] else 1; hands = [(np.array(r[s][0]), p['w' + s], s, r[s][3]) for s in 'nf' if r[s]]; out = list(body)
    head = next(e for e in body if e['sym'] == 'aidupe_head')
    for i, e in enumerate(f):
        s = e['sym']
        if s in BODY or s == 'nose' or (s in CALMS or s.startswith('snapto')) and s in have: continue
        have.add(s); e = dict(e)
        if s == 'snapto_headfx': e['m'] = head['m']
        if not tool(s): back.append(e); continue
        c = mul(r['M'], e['m'])[4:]; near = min(hands, key=lambda h: np.hypot(*(h[0] - c)), default=None)
        if near is not None and np.hypot(*(near[0] - c)) < p['hold']: d = np.subtract(near[1], near[0]); e['m'] = (*e['m'][:4], e['m'][4] + sgn * d[0], e['m'][5] + d[1])
        else: near = None
        if i > r['ti'] and i > max([h[3] for h in hands], default=0): back.append(e); continue
        w = near and np.array((near[1][0] * sgn, near[1][1])); j = 0
        if near is not None and near[3] < i: j = next((k + 1 for k, x in enumerate(out) if x['sym'] == 'aidupe_hand' and np.hypot(x['m'][4] - w[0], x['m'][5] - w[1]) < 2), 0)
        elif i > r['hi']: j = next((k for k, x in enumerate(out) if x['sym'] == 'aidupe_skirt'), 0)
        out.insert(j, e)
    return out + back


# ---------- 连起来 ----------
def links(names):
    """每一段从哪里开始、到哪里结束：'stand' 是站着，别的是另一段的 (名字, 帧)，None 是不接。"""
    o = {}
    for nm in names:
        if nm.endswith('_loop'): o[nm] = 'cyc', 'cyc'; continue
        loop = next((x for x in names if x.endswith('_loop') and (len(nm.split('_')) == 2 or nm.split('_')[0] == x.split('_')[0] or 'working_loop' == x)), None)
        if loop is None or nm == 'interacts': o[nm] = 'stand', 'stand'
        elif nm.endswith('pre') or nm == 'wax': o[nm] = 'stand', loop
        elif 'pst' in nm: o[nm] = loop, 'stand'
        else: o[nm] = loop, loop
    return o


LINKS = {}  # 个别文件里和一般规则不同的衔接；写 None 的那一段不做
KEEP = [k for k in STAND if k not in DISCRETE and k not in ('ux', 'uy', 'ua', 'x', 'y', 'nx', 'ny', 'fx', 'fy')]


def meet(ps, goal, w, end):
    """让一段的开头或结尾和 goal 的姿势接上：差的部分在 w 帧里慢慢消掉。"""
    n = len(ps); e = n - 1 if end else 0; a = ps[e]; w = min(w, n - 1); soft = {k: goal[k] - a[k] for k in KEEP if k not in ('rot',)}; soft['rot'] = wrap(goal['rot'] - a['rot']); pos = {k: goal[k] - a[k] for k in 'xy'}; hand = {}
    if a['mir'] != goal['mir']: return
    near = abs(pos['x']) < 25 and abs(pos['y']) < 25
    for s in 'nf':
        g = goal.get('w' + s) or at(upper(goal), (goal[s + 'x'], goal[s + 'y'])); d = np.subtract(g, a['w' + s]); hand[s] = d if np.hypot(*d) < (120 if goal.get('done') else 40) else np.zeros(2)
    for i, p in enumerate(ps):
        t = abs(i - e)
        if t > w or p['mir'] != a['mir']: continue
        u = 1 - ease(0, w, t)
        for k, d in soft.items():
            if near or k in SOFTS: p[k] += d * u
        if goal is STAND and abs(p['y']) < 25 and abs(p['rot'] + p['lean']) < 20:  # 站着开始、站着结束：手垂在身边
            for s in 'nf': g = at(upper(p), (STAND[s + 'x'], STAND[s + 'y'])); p['w' + s] = tuple(np.add(p['w' + s], np.subtract(g, p['w' + s]) * u))
            hand = dict(n=np.zeros(2), f=np.zeros(2))
        if near:
            for k, d in pos.items(): p[k] += d * u
            for s in 'nf': p['w' + s] = tuple(np.add(p['w' + s], hand[s] * u))
        elif 'dvn' in goal and not goal.get('done'):  # 原版在这里自己就跳，手只接上挪开的那一部分
            for s in 'nf': p['w' + s] = tuple(np.add(p['w' + s], np.subtract(goal['dv' + s], a['dv' + s]) * u))


def file_of(name): return name if name.startswith('anim_') else PRE + name


@functools.lru_cache(None)
def machine(name):
    """一台机器的全部动作：{动作名: [每帧元素]}"""
    van = {k: v[1] for k, v in kanim.load_anim(file_of(name)).items() if any(e['sym'] == 'torso' for f in v[1] for e in f)}; link = {**links(van), **LINKS.get(name, {})}; van = {k: v for k, v in van.items() if link[k]}; ps = {k: to_params(trace(fs)) for k, fs in van.items()}; acts = ACTS.get(name, {})
    for k, q in ps.items():
        n = len(q); faces(q)
        for pat, fn in acts.items():
            if fnmatch.fnmatch(k, pat): q = ps[k] = fn(q, n) or q
        reveal(q, link[k][0] == 'cyc'); soften(q, link[k][0] == 'cyc'); ground(q)
    for k, q in ps.items():
        a, b = link[k]
        if a == 'cyc': continue
        g = lambda t, i: STAND if t == 'stand' else ps[t][i]
        meet(q, g(a, 0 if 'pst' not in k else -1), 7, False); meet(q, g(b, 0), 7, True)
    return {k: [compose(p) for p in q] for k, q in ps.items()}


# 原版的表情 -> 她的 (眼睛, 嘴)。0 交给游戏的心情和眨眼
FACE = {(7, 8): (1, 1), (7, 28): (5, 6), (7, 22): (1, 1), (None, 17): (4, 6), (12, 28): (5, 1), (7, 11): (4, 6)}
EYE = {0: 0, 2: 1, 4: 6, 6: 4, 7: 1, 8: 5, 12: 2, 18: 4, 19: 6, 20: 6, 22: 1, 32: 4}
MTH = {0: 0, 2: 4, 3: 5, 5: 5, 7: 5, 8: 1, 9: 8, 10: 6, 11: 6, 13: 4, 17: 6, 19: 5, 20: 4, 22: 8, 25: 4, 28: 6, 29: 4, 31: 8, 36: 5}


def faces(q):
    for p in q:
        r = p['src']; e, m = r.get('eye'), r.get('mouth'); p['ey'], p['mo'] = FACE.get((e, m)) or (EYE.get(e, 1) if e is not None else 0, MTH.get(m, 1) if m is not None else 0)


# ---------- 第二步：每台机器的表演 ----------
# 每个函数收到一整段的参数，按节拍加上自己的改动。循环里只用 S()，头尾都是 0，和开始、结束接得上。
def swing(p, i, deg):
    """单独甩一条腿（悬空的时候用）。"""
    if i < len(p['legs']): fr, m = p['legs'][i]; p['legs'] = [*p['legs'][:i], (fr, (*mul(rot(deg), (*m[:4], 0, 0))[:4], *m[4:])), *p['legs'][i + 1:]]


def shift(dx, a=0, b=0):
    """身体往旁边挪一点，手还在机器上，脸就不会被挡住。a、b 是开头和结尾用几帧挪过去。"""
    def f(q, n):
        for k, p in enumerate(q): u = (ease(0, a, k) if a else 1.) * (1 - ease(n - 1 - b, n - 1, k) if b else 1.); s = -1 if p['mir'] else 1; p['x'] += dx * u * s; p['kx'] += dx * u * s
    return f


def tuck(a, b, c, d):
    """关在小柜子里：尾巴卷起来，耳朵收着，不从墙里穿出来。a 到 b 收起，c 到 d 放开。"""
    def f(q, n):
        for k, p in enumerate(q): u = (ease(a, b, k) if b > a else 1.) * (1 - ease(c, d, k) if d > c else 1.); p['ts'] = p['ts'] * (1 - .5 * u); bump(p, tx=14 * u, er=-24 * u, el=24 * u)
    return f


def bump(p, **d):
    for k, v in d.items(): p[k] = p[k] + v


def groove(beats, up=3., tilt=3., wag=10., on=lambda k: 1.):
    """干活时跟着节拍轻轻晃：踮脚、歪头、摇尾巴。beats 是整段里踩几拍。"""
    def f(q, n):
        for k, p in enumerate(q):
            w = TAU * k / n * beats; a = on(k); u = abs(S(w / 2)) if beats % 2 == 0 else (1 - C(w)) / 2
            bump(p, y=-up * u * a, sq=.022 * (1 - 2 * u) * a * min(1., up) * (abs(S(w)) if k else 0.), hr=tilt * S(w / 2 if beats % 2 == 0 else w) * a, tl=wag * S(w) * a, skw=.012 * S(w) * a, ha=1.5 * S(w) * a)
    return f


def joy(q, n):
    """收尾：转过身来以后眯眼笑着点一下头，最后回到平常的样子。"""
    i = max([k for k, p in enumerate(q) if p['bk'] or p['hd']] + [-1]) + 1; m = n - i
    if m < 9: return
    a, b = i + 2, min(n - 3, i + 26)
    for k in range(a, b):
        p = q[k]; u = pulse(k, a, b); bump(p, hr=5 * u, hy=2.5 * u, tl=8 * S((k - a) * .7) * u, er=6 * u, el=-6 * u)
        if p['ey'] in (0, 1) and p['mo'] in (0, 1): p['ey'], p['mo'] = 5, 1


def chain_(*fs):
    def f(q, n):
        for g in fs: g(q, n)
    return f


def face(ey=None, mo=None, a=0., b=1.):
    """在 a 到 b（整段的比例）之间换表情。"""
    def f(q, n):
        for k, p in enumerate(q):
            if a * n <= k < b * n and not p['hd']: p['ey'] = p['ey'] if ey is None else ey; p['mo'] = p['mo'] if mo is None else mo
    return f


def peek(*spans):
    """背对镜头站久了，侧过脸来看一眼。spans 是 (从哪一帧, 到哪一帧)。"""
    def f(q, n):
        for a, b in spans:
            for k in range(a, min(b, n)):
                if q[k]['hd'] == 2: q[k]['hd'] = 1
            for k in range(max(0, a - 4), min(n, b + 4)): bump(q[k], hr=4 * pulse(k, a - 4, b + 4), hy=1.5 * (pulse(k, a - 4, a + 4) + pulse(k, b - 4, b + 4)), tl=9 * S((k - a) * .5) * pulse(k, a - 4, b + 4))
    return f


def startle(*at_):
    """电火花、敲击、喷气的一瞬间：缩一下脖子，尾巴炸起来，马上又放松。"""
    def f(q, n):
        for t in at_:
            for k in range(t, min(n, t + 14)): u = np.exp(-(k - t) / 3.5) * min(1., (k - t + 1) / 2); bump(q[k], hy=5 * u, sq=.06 * u, tl=22 * u, hr=-4 * u, skw=.04 * u, ha=3 * u)
    return f


def dangle(beats, amp=14.):
    """脚够不着地：两条腿前后晃。"""
    def f(q, n):
        for k, p in enumerate(q): w = TAU * k / n * beats; swing(p, 0, amp * S(w)); swing(p, 1, -amp * S(w)); bump(p, tl=9 * S(w), hr=2.5 * S(w))
    return f


def speed(q):
    y = np.array([p['y'] for p in q]); return smooth(np.gradient(y), 2)


def jumper(down=(4, 4), up=(5, 6), k0=.0055):
    """蹦跳着压机器：往上飞时拉长、眯眼笑，落地时压扁、使劲闭眼。"""
    def f(q, n):
        v = speed(q); a = np.gradient(v)
        for p, u, g in zip(q, v, a):
            bump(p, sq=float(np.clip(-abs(u) * k0 - g * .012, -.06, .1))); swing(p, 0, float(np.clip(-u * .5, -10, 10))); swing(p, 1, float(np.clip(u * .5, -10, 10)))
            if not p['hd'] and (p['ey'], p['mo']) != (0, 0) or abs(u) > 3: p['ey'], p['mo'] = up if u < -1.5 or p['y'] < min(x['y'] for x in q) + 25 else down
    return f


def effort(beats, phase=0., amp=1., faces=True):
    """一下一下使劲：用力时闭眼、压低身子，松劲时抬头喘口气。"""
    def f(q, n):
        for k, p in enumerate(q):
            u = S(TAU * k / n * beats + phase); bump(p, sq=.03 * u * amp, hr=3. * u * amp, hy=2 * u * amp, ah=6 * u, tl=10 * S(TAU * k / n * beats + phase - .8) * amp)
            if faces and not p['hd']: p['ey'], p['mo'] = (4, 4) if u > .15 else (1, 6) if u < -.6 else (1, 5)
    return f


def treadmill(q, n):
    """发电轮：用定稿的跑步动作，踩在轮子里原地跑。"""
    c = [(p['x'], p['y']) for p in q]; x = sum(a for a, _ in c) / n; y = max(b for _, b in c); o = []
    for k, p in enumerate(q):
        els = [dict(e, m=(*e['m'][:4], e['m'][4] + x, e['m'][5] + y)) for e in motion.run(k, n)]
        for e in els:
            if e['sym'] == 'aidupe_eyes': e['frame'] = 1 if k % n < n - 1 else 1
            if e['sym'] == 'aidupe_mouth': e['frame'] = 1 if k < n // 2 else 6
            if e['sym'] == 'aidupe_hand': e['frame'] = 1  # 轮子里的手放松，不跟着跑步握拳
        p['done'] = els; hs = [e['m'][4:] for e in els if e['sym'] == 'aidupe_hand']; p['wn'], p['wf'] = hs[0], hs[-1]; t = next(e['m'] for e in els if e['sym'] == 'aidupe_torso'); q0 = mul(t, TORSO0I); h_ = at(q0, HIP); p.update(x=h_[0] - HIP[0], y=h_[1] - HIP[1], lean=angle(q0), rot=0., sq=0.); hd_ = next(e['m'] for e in els if e['sym'] == 'aidupe_head'); p.update(hr=angle(mul(hd_, HEAD0I)) - angle(q0)); p.update({k: STAND[k] for k in SOFTS})
        tail = next(e['m'] for e in els if e['sym'] == 'aidupe_tail'); hr_ = next(e['m'] for e in els if e['sym'] == 'aidupe_hair'); p.update(tl=angle(tail), ha=angle(hr_) - damp(angle(q0)))


def dizzy(a, b, c):
    """a 到 b 天旋地转（叉叉眼），b 到 c 甩甩头清醒过来。"""
    def f(q, n):
        for k in range(a, min(c, n)):
            p = q[k]
            if p['hd']: continue
            if k < b: p['ey'], p['mo'] = 3, 6; bump(p, hr=5 * S((k - a) * .45) * ease(a, a + 6, k), ah=9 * S((k - a) * .45 - 1))
            else: u = pulse(k, b, c); p['ey'], p['mo'] = (4, 5) if k < c - 3 else (1, 8); bump(p, hr=11 * S((k - b) * 1.55) * u, ah=12 * S((k - b) * 1.55 - 1) * u, er=8 * S((k - b) * 1.55) * u, el=8 * S((k - b) * 1.55) * u)
    return f


def sleepy(q, n):
    """充能时飘着打瞌睡：脑袋一点一点，点到底又猛地抬起来。"""
    for k, p in enumerate(q): u = k / n; d = ease(.1, .72, u) - ease(.74, .84, u); bump(p, hr=9 * d, hy=5 * d, ah=-8 * d, er=-6 * d, el=6 * d, y=2.5 * S(TAU * u)); p['ey'], p['mo'] = (2, 8) if .45 < u < .75 else (1, 5) if .75 <= u < .88 else (6, 8)


def huffy(q, n):
    """等得不耐烦：鼓着腮帮子，脚尖一下一下点地，尾巴拍地。"""
    for k, p in enumerate(q):
        on = ease(8, 16, k) * (1 - ease(n - 14, n - 5, k)); t = max(0., S(k * TAU / 12)); swing(p, 1, -12 * t * on); bump(p, tl=14 * t * on, hr=2.5 * S(k * TAU / 48) * on, er=-7 * on, el=7 * on)
        if on > .5: p['ey'], p['mo'] = (2 if k % 48 in (30, 31, 32) else 6 if k > n * .55 else 1), 7


def reading(q, n):
    """看书看得入神，尾巴尖跟着晃；翻页时舔一下手指。"""
    for k, p in enumerate(q):
        on = ease(30, 44, k) * (1 - ease(n - 28, n - 14, k)); bump(p, tl=9 * S(k * TAU / 40) * on, hr=2.2 * S(k * TAU / 80) * on, er=4 * S(k * TAU / 40) * on)
        if on > .5 and p['mo'] != 6: p['ey'], p['mo'] = (5, 1) if 112 < k < 134 else (2 if k % 52 in (40, 41, 42) else 6, 8)


def weary(q, n):
    """累得手撑着膝盖喘气，肩膀一起一伏，耳朵也耷拉下来。"""
    for k, p in enumerate(q):
        on = ease(28, 50, k) * (1 - ease(n - 30, n - 12, k)); u = S(k * TAU / 26); bump(p, sq=.028 * u * on, hy=2.5 * u * on, er=-10 * on, el=10 * on, ah=-8 * on)
        if on > .5: p['ey'], p['mo'] = 6 if k % 60 < 48 else 2, 6 if u > 0 else 4


hum = lambda b, **d: groove(b, **d)
ACTS = {
    'algae_distillery': {'*_loop': dangle(2), '*_pst': joy},
    'algae_terarrium': {'*_loop': chain_(startle(9), groove(1, 0., 2.5, 12.)), '*_pst': joy},
    'bottle_emptier': {'*_loop': hum(2), '*_pst': joy},
    'bottler': {'pick_up': joy},
    'centrifuge': {'weak_working_loop': face(5, 6), 'weak_working_pst': joy, 'turbo_working_loop': face(4, 6), 'turbo_working_pre': face(4, 6, .72), 'turbo_working_pst': dizzy(3, 30, 42)},
    'changingarea': {'*_pre': tuck(34, 46, 0, 0), '*_loop': tuck(0, 0, 0, 0), '*_pst': chain_(tuck(0, 0, 7, 15), face(5, 1, .25, .85))},
    'changingarea_jetsuit_arrow': {'*_pre': face(5, 1, .35, 1.01), '*_loop': face(5, 1), '*_pst': face(5, 1, 0., .7)},
    'chemistrylab': {'*_loop': hum(4, up=1.5, tilt=1.5), '*_pst': joy},
    'clothingfactory': {'*_loop': hum(4), '*_pst': joy},
    'compost': {'*_loop': effort(1, -1.2, .9, False), '*_pst': joy},
    'cookstation': {'*_loop': hum(6, up=4., tilt=4.)},
    'cookstation_gourtmet': {'*_loop': hum(6, up=2., wag=16.), '*_pst': joy},
    'craftingstation': {'*_loop': chain_(hum(4, up=2.), startle(30, 45, 60))},
    'dehydrator': {'*_loop': hum(6, up=2.)},
    'desalinator': {'*_loop': effort(3, 0., .5, False), '*_pst': joy},
    'dumpable': {'working': joy},
    'egg_cracker': {'working_loop': chain_(hum(1), startle(13), face(4, 6, .5, .68), shift(-24)), 'working_pre': chain_(face(1, 1, .4), shift(-24, a=14)), 'working_pst': shift(-24, b=9)},
    'electricianworkdesk': {'*_loop': chain_(hum(6, up=2., tilt=2.), startle(43, 64, 104), peek((12, 34), (122, 142))), '*_pst': joy},
    'fabricator_generic': {'*_loop': chain_(hum(4), peek((22, 42)))},
    'fertilizer_maker': {'*_loop': hum(4), '*_pst': joy},
    'generatormanual': {'*_loop': treadmill, '*_pst': dizzy(36, 88, 102)},
    'icefan': {'*_loop': effort(2, 1.2, 1.1), '*_pst': chain_(face(4, 4, 0., .3), joy)},
    'liquidfan': {'*_loop': effort(6, 0., .7)},
    'machineshop': {'*_loop': chain_(hum(4), peek((22, 42)))},
    'metalrefinery': {'*_loop': hum(3), '*_pst*': joy, '*_complete': peek((34, 62))},
    'milk_separator': {},
    'milkpress': {'*_loop': jumper(), '*_pst_complete': chain_(jumper(), joy), '*_pre': jumper((0, 0), (5, 1))},
    'missile_fabricator': {'*_loop': hum(6, up=1.5, tilt=2.), '*_pst': joy},
    'musher': {'*_loop': effort(2, 0., .8, False), '*_pst': joy},
    'oil_cap': {'*_loop': effort(4, 0., .5, False), '*_pst': joy},
    'oilrefinery': {'*_loop': hum(4), '*_pst': joy},
    'planttender': {'*_loop': hum(2)},
    'plywoodpress': {'*_loop': chain_(hum(14, up=2.), peek((60, 96), (236, 270))), '*_pst': joy},
    'rehydrator': {'*_loop': chain_(hum(2, up=1.5, wag=16.)), '*_pst': joy},
    'rockrefinery': {'*_loop': chain_(face(1, 5), hum(4, up=2.))},
    'sludge_press': {'*_loop': jumper(), '*_pst*': jumper((4, 5), (5, 1)), '*_pre': jumper((0, 0), (5, 1))},
    'smelter': {'*_loop': chain_(hum(4, up=2.), face(5, 1, .25, .7)), '*_pst': joy},
    'spice_grinder': {'*_loop': effort(1, 0., 1., False)},
    'suit_fabricator': {'*_loop': face(4, 5), '*_pst': face(5, 1, .2, .7)},
    'suitrecharger': {'*_loop': sleepy, '*_pre': chain_(dangle(4, 6.)), '*_pst': joy},
    'super_snazzy_suit_alteration_station': {'*_loop': hum(12, up=1.5, tilt=2.), '*_pst_complete': joy},
    'supermaterial_refinery': {'working_loop': chain_(hum(2, up=2.), face(1, 1)), 'check_watch': face(6, 8, .3, .85), 'tired': weary, 'impatient': huffy, 'read': reading, 'Cartwheel': face(5, 1, .1, .95), 'Moonwalk': hum(8, up=2.), 'working_pst': joy, 'clean': hum(8, up=1.5)},
    'tube_launcher': {'*_loop': chain_(dangle(2, 9.), face(5, 1, .4, .8))},
    'waterpump': {'*_loop': effort(2, 1.4, 1.2)}}
NAMES = ['algae_distillery', 'algae_terarrium', 'bottle_emptier', 'bottler', 'centrifuge', 'changingarea', 'changingarea_jetsuit_arrow', 'chemistrylab', 'clothingfactory', 'compost', 'cookstation', 'cookstation_gourtmet', 'craftingstation', 'dehydrator', 'desalinator', 'dumpable', 'egg_cracker', 'electricianworkdesk',
         'fabricator_generic', 'fertilizer_maker', 'generatormanual', 'icefan', 'liquidfan', 'machineshop', 'metalrefinery', 'milk_separator', 'milkpress', 'missile_fabricator', 'musher', 'oil_cap', 'oilrefinery', 'planttender', 'plywoodpress', 'rehydrator', 'rockrefinery', 'sludge_press', 'smelter', 'spice_grinder',
         'suit_fabricator', 'suitrecharger', 'super_snazzy_suit_alteration_station', 'supermaterial_refinery', 'tube_launcher', 'waterpump']


def clips(only=None):
    """{(文件, 动作名): [每帧元素]}"""
    return {(file_of(n), k): v for n in (only or NAMES) for k, v in machine(n).items()}
