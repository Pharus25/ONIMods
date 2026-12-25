"""把部件挂到游戏骨架上：决定正面/侧面/背面、头发和尾巴的摆法。Mod/AiPose.cs 是同一套规则，改这里也要改那边。

pose() 的输入是原版一帧里的元素，输出只含 PARTS 里的部件和要原样保留的元素；帧号和矩阵就是游戏里用的数值。"""
import functools, hashlib, os, pickle, tempfile
import numpy as np
import design as art

# 部件 -> 每一帧怎么画。眼睛和嘴的第 0 帧由游戏里的表情、眨眼和说话决定。
PARTS = dict(
    aidupe_head=[lambda: art.head('front'), lambda: art.head('side'), lambda: art.head('back'), lambda: art.head('sleep'), lambda: art.head('lie')],
    aidupe_ahoge=[art.ahoge], aidupe_ear=[lambda: art.ear(False), lambda: art.ear(True)],
    aidupe_eyes=[lambda: art.eyes('open')] * 2 + [lambda: art.eyes('closed'), lambda: art.eyes('x'), lambda: art.eyes('squeeze'), lambda: art.eyes('glad'), lambda: art.eyes('drowsy')] + [functools.partial(art.eyes, k) for k in ('fierce', 'star', 'teary', 'dizzy')],
    aidupe_mouth=[lambda: art.mouth('happy')] * 2 + [lambda: art.mouth('chew'), lambda: art.mouth('sleep'), lambda: art.mouth('frown'), lambda: art.mouth('flat'), lambda: art.mouth('ah'), lambda: art.mouth('full'), lambda: art.mouth('content')] + [functools.partial(art.mouth, k) for k in ('scream', 'teeth', 'wavy', 'yum', 'whistle')],
    aidupe_hair=[lambda: art.hair('front', 1.), lambda: art.hair('front', .75), lambda: art.hair('front', .5), lambda: art.hair('back', .55), lambda: art.hair('lie')],
    aidupe_tail=[lambda: art.tail(False), lambda: art.tail(True)],
    aidupe_torso=[lambda: art.torso(0, False), lambda: art.torso(0, True)],
    aidupe_skirt=[lambda: art.skirt(False, .9), lambda: art.skirt(False, .9, .62), lambda: art.skirt(True, .9, .88), lambda: art.skirt(False, .56)],
    aidupe_sleeve=[lambda: art.sleeve(1), lambda: art.sleeve(3), art.forearm], aidupe_cuff=[lambda: art.lower(0)], aidupe_hand=[functools.partial(art.hand, k) for k in ('fist', 'relax', 'open', 'flat', 'side', 'point', 'thumb', 'back', 'fistback')],
    aidupe_bubble=[art.bubble], aidupe_fx=[functools.partial(art.effect, k) for k in ('sweat', 'tear', 'puff', 'note', 'anger', 'heart')], aidupe_leg=[functools.partial(art.leg, i) for i in range(4)], aidupe_ice=[art.ice, lambda: art.ice(True)],
    aidupe_helm=[lambda: BLANK] * 3, aidupe_pack=[lambda: BLANK])  # 头盔和背包平时是空的，穿上太空服才换成 suit.py 画的
BLANK = art.Image.new('RGBA', (4, 4)), 0., 0., 2., 2.
HAIR = (1., .75, .5, .55)
EYES = {0: 0, 8: 2, 12: 2, 21: 2, 25: 2, 37: 2, 42: 2, 9: 3, 38: 3, 18: 4, 20: 4, 32: 4, 39: 4}
MOUTH = {0: 0, 5: 2, 7: 2, 12: 2, 14: 2, 15: 2, 16: 2, 26: 2, 44: 2, 45: 2, 46: 2, 47: 2, 48: 2, 9: 3, 17: 3, 35: 3, 40: 3, 54: 3, 1: 4, 2: 4, 4: 4, 6: 4, 13: 4, 20: 4, 21: 4, 24: 4, 25: 4, 27: 4, 49: 4, 51: 4, 10: 5, 19: 5, 30: 5, 31: 5, 36: 5}
HAND = {f: i for i, fs in enumerate(((10, 11, 12, 13, 14, 15, 16, 19, 23, 44, 45, 46, 51, 59, 63), (2, 50), (0, 3, 4, 6, 7, 9, 31, 32, 34, 35, 47, 48, 53),
                                     (1, 30, 33, 36, 37, 40, 41, 56, 60), (20, 21, 22, 24, 27, 29, 42, 43, 49, 55), (57, 58, 61, 62), (52, 54))) for f in fs}
LEAN = {1: 5, 2: 9, 3: 11, 4: 14, 11: 3, 12: 6, 21: 4, 22: 7, 23: 11, 24: 13, 26: 5}
SLEEVE = {0: 6, 2: -6}
BODY = {'hand_paint', 'cuff', 'arm_lower_sleeve', 'arm_lower', 'arm_sleeve', 'arm_upper', 'foot', 'leg', 'leg_skin', 'belt', 'skirt', 'torso', 'pelvis', 'neck', 'necklace', 'snapto_hat', 'snapto_hat_hair', 'snapto_hair', 'snapto_hair_always',
        'snapto_goggles', 'snapto_eyes', 'snapto_mouth', 'snapto_headshape', 'snapto_cheek'}
SOLE = [art.drawn.LEG[i][-1] for i in range(4)]
AH, ER, EL = (art.local(p) for p in (art.AHOGE, art.EAR_R, art.EAR_L))
CACHE = os.path.join(tempfile.gettempdir(), 'aidupe_parts', hashlib.md5(b''.join(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), 'rb').read() for f in ('design.py', 'parts.py', 'ink.py', 'dupe.py'))).hexdigest()[:12])


@functools.lru_cache(None)
def part(sym, frame):
    """画一个部件；脚本没改过时直接用上次的结果。"""
    f = os.path.join(CACHE, f'{sym}_{frame}.pkl')
    if os.path.exists(f): return pickle.load(open(f, 'rb'))
    r = PARTS[sym][frame](); os.makedirs(CACHE, exist_ok=True); pickle.dump(r, open(f, 'wb')); return r


class HandDupe:
    def get(self, sym, frame): return part(sym, frame) if sym in PARTS else None


def mul(A, B):
    a, b, c, d, x, y = A; e, f, g, h, u, v = B
    return (a * e + c * f, b * e + d * f, a * g + c * h, b * g + d * h, a * u + c * v + x, b * u + d * v + y)


def rot(deg, x=0, y=0, s=1):
    t = np.deg2rad(deg); return (np.cos(t) * s, np.sin(t) * s, -np.sin(t) * s, np.cos(t) * s, x, y)


def angle(m):
    """旋转角度（度）；左右翻转的部件先翻回来再量。"""
    f = -1 if m[0] * m[3] - m[1] * m[2] < 0 else 1; return float(np.degrees(np.arctan2(m[1] * f, m[0] * f)))


def E(sym, frame, m, al=1.): return dict(sym='aidupe_' + sym, frame=frame, abgr=(al, 1, 1, 1), m=tuple(map(float, m)))


def head_front(H, al=1, ah=0, er=0, el=0, ey=0, mo=0):
    """正面的头，从前到后：呆毛、嘴、眼、头、两只鳍耳。"""
    return [E('ahoge', 0, mul(H, rot(ah, *AH)), al), E('mouth', mo, H, al), E('eyes', ey, H, al), E('head', 0, H, al), E('ear', 0, mul(H, rot(er, *ER)), al), E('ear', 1, mul(H, rot(el, *EL)), al)]


def sleep_pose(dx=0., dy=0., ey=2, mo=3, breath=0.):
    """侧躺睡觉：脸朝外，头枕在右边，腿微微蜷起。breath 为 0~1 的呼吸起伏，(dx, dy) 是床面位置。"""
    b = breath; H = rot(76, -14, -70 - b); flip = lambda deg, x, y: mul(rot(deg, x, y), (-1, 0, 0, 1, 0, 0))
    o = [E('hand', 1, rot(62, -60, -16)), E('cuff', 0, rot(58, -46, -26)), E('sleeve', 0, mul(rot(30, -26, -66 - b, .8), rot(6))), E('mouth', mo, H), E('eyes', ey, H), E('head', 3, H),
         E('skirt', 3, rot(82, -98, -37 - b * .5)), E('leg', 1, flip(80, -108, -20)), E('torso', 0, rot(74, -98, -34 - b * .5)), E('leg', 0, flip(96, -108, -32)), E('tail', 0, rot(20 + 3 * b, -104, -56)), E('hair', 4, rot(0, 34, -3))]
    return [dict(e, m=(*e['m'][:4], e['m'][4] + dx, e['m'][5] + dy)) for e in o]


def damp(t):
    """小角度只跟一半，头发大致往下垂；躺平或倒立时整个跟着转。"""
    return t * .45 if abs(t) < 45 else t - np.sign(t) * 24.75


ARM = ('arm_sleeve', 'arm_lower_sleeve', 'hand_paint')
CALM = {'snapto_neck', 'snapto_headfx', 'snapto_pivot', 'snapto_chest'}  # 一直都在、但不是手里东西的部件


def ease(a, b, x): x = min(1., max(0., (x - a) / (b - a))); return x * x * (3 - 2 * x)


def around(p, H):
    """我们的头比原版大一圈：贴着原版头部轮廓的点，往外挪到我们的头部轮廓上。返回 (新的点, 离头心多远, 头部坐标里的 y)。"""
    a, b, c, d, x, y = H; k = a * d - b * c; u, v = p[0] - x, p[1] - y; lx, ly = (d * u - c * v) / k, (a * v - b * u) / k
    ex, ey = (lx - 3) / 68, (ly + 57) / 62; q = float(np.hypot(ex, ey)); w = ease(.35, 1, q) * (1 - ease(1.6, 2.6, q)) * (1 - ease(-20, 15, ly))
    lx, ly = lx + w * (13 + ex * 84 - lx), ly + w * (-71 + ey * 82 - ly); return (a * lx + c * ly + x, b * lx + d * ly + y), q, ly


def limbs(els, hd, side, front, lying):
    """手臂从肩膀到手要连得上。返回 ({序号: 矩阵}, {手的序号: 前臂}, 要画到头前面的序号)。"""
    at = {s: [i for i, e in enumerate(els) if e['sym'] == s] for s in ARM}; M = {}; fore = {}; lift = []
    for s, dx in zip(ARM, (14, 26, 28)):  # 爬梯子：手臂在头后面，手往两边伸出来
        for i in at[s]: m = els[i]['m']; M[i] = (*m[:4], m[4] + np.sign(m[4]) * dx, m[5]) if side else m
    prop = [e['m'] for e in els if e['sym'] not in BODY and e['sym'] not in CALM]; hi = els.index(hd) if hd else -1; far = lambda p, q: float(np.hypot(p[0] - q[0], p[1] - q[1]))
    for c in at['arm_lower_sleeve']:
        E0 = E1 = M[c][4:]
        h = min(at['hand_paint'], key=lambda i: far(M[i][4:], E0), default=None)
        if h is None or far(M[h][4:], E0) > 70: continue
        at['hand_paint'].remove(h); H0 = H1 = M[h][4:]; near = False
        def miss(i): m = M[i]; n = np.hypot(m[2], m[3]) or 1; l = far(m[4:], E0); return far((m[4] + m[2] / n * l, m[5] + m[3] / n * l), E0)
        s = min(at['arm_sleeve'], key=miss, default=None)
        if s is not None and miss(s) > 60: s = None
        if s is not None: at['arm_sleeve'].remove(s)
        if front and not any(far(p[4:], H0) < 45 for p in prop): E1, *_ = around(E0, hd['m']); H1, q, ly = around(H0, hd['m']); near = q < 1.35 and ly < -15
        d = far(E1, H1); u = ((H1[0] - E1[0]) / max(d, 1e-3), (H1[1] - E1[1]) / max(d, 1e-3)); t = ease(24, 34, d) * max(0., d - 17)
        M[h] = (*M[h][:4], *H1); M[c] = (*M[c][:4], E1[0] + u[0] * t, E1[1] + u[1] * t)
        if t > 4: k = (t + 9) / 30; fore[h] = (u[1], -u[0], u[0] * k, u[1] * k, E1[0] - u[0] * 5, E1[1] - u[1] * 5)
        if s is None: continue
        m = M[s]; fr = els[s]['frame']
        L = 49 if fr < 3 else 96; z = mul(m, rot(SLEEVE.get(fr, 0))); tip = (z[2] * L + z[4], z[3] * L + z[5]); w = ease(10, 22, far(tip, E1))
        if w > 0:  # 袖子的末端没够到手肘时，转过去、拉长到手肘
            a0 = np.arctan2(tip[1] - m[5], tip[0] - m[4]); a1 = np.arctan2(E1[1] - m[5], E1[0] - m[4]); k = 1 + w * (far(m[4:], E1) / max(far(m[4:], tip), 1e-3) - 1); g = float(np.degrees((a1 - a0 + np.pi) % (2 * np.pi) - np.pi)) * w; a0 = float(np.degrees(a0))
            q = mul(mul(rot(a0 + g), (k, 0, 0, 1, 0, 0)), mul(rot(-a0), (*m[:4], 0, 0))); M[s] = (*q[:4], m[4], m[5])
        if near and h > hi and not lying and E1[1] < m[5] - 5: lift += [i for i in (c, h) if i > hi]  # 两手抱头：前臂和手画在头前面，上臂仍在头后面
    return M, fore, lift


def pose(els, rest=None, sway=0.):
    """els: 原版一帧。rest: 睡觉类动作的床面偏移 (dx, dy)。sway: 尾巴和呆毛轻摆的相位（弧度）。"""
    f = lambda s: next((e for e in els if e['sym'] == s), None); al = lambda e: e['abgr'][0]
    hd, tr, hr, ey, mo = map(f, ('snapto_headshape', 'torso', 'snapto_hair', 'snapto_eyes', 'snapto_mouth')); keep = [e for e in els if e['sym'] not in BODY]
    ang = angle(tr['m']) if tr else 0.; ey, mo = (EYES.get(ey['frame'], 1) if ey else None), (MOUTH.get(mo['frame'], 1) if mo else None); sn = np.sin(sway)
    if rest is not None and tr and hd and abs(ang) >= 70: return keep + sleep_pose(*rest, 2 if ey is None else ey, 3 if mo is None else mo, (1 - np.cos(sway)) / 2)
    side = hd is not None and hd['frame'] == 2; behind = hr is not None and hr['frame'] == 1; back = tr is not None and 20 <= tr['frame'] < 25
    lying = abs(ang) > 60; low = tr is not None and tr['m'][5] > -30 and not lying
    order = list(els)
    for i, e in enumerate(els):  # 手画在袖口花边后面
        if e['sym'] == 'hand_paint':
            j = next((k for k in range(i + 1, min(i + 6, len(els))) if els[k]['sym'] == 'arm_lower_sleeve'), None)
            if j: order[i:j + 1] = els[i + 1:j + 1] + [e]
    if side:  # 爬梯子：手臂在头后面
        i = order.index(hd); arm = lambda e: e['sym'] in ARM; front = [e for e in order[:i] if arm(e)]
        order = [e for e in order[:i] if not arm(e)] + [hd] + front + order[i + 1:]
    M, fore, lift = limbs(els, hd, side, hd is not None and not (side or behind or back or hd['frame'] == 3), lying); at = {id(e): i for i, e in enumerate(els)}
    if lift:
        up = [els[i] for i in lift]; ids = {id(e) for e in up}; order = [e for e in order if id(e) not in ids]; i = order.index(hd); order[i:i] = up
    top, arms, out = [], [], []
    for e in order:
        s, m, a, fr = e['sym'], e['m'], al(e), e['frame']
        m = M.get(at[id(e)], m)
        if e is hd:
            if behind: top.append(E('head', 2, m, a)); out += top[-1:]
            elif side: top.append(E('head', 1, m, a)); out += top[-1:]
            else:
                if fr == 3: m = mul(rot(angle(m), m[4], min(m[5], -30) if m[5] > -60 else m[5]), (np.sign(m[0] * m[3] - m[1] * m[2]) or 1, 0, 0, 1, 0, 0)); ey, mo = 2 if ey is None else ey, 3  # 趴着：原版只画后脑勺，这里闭着眼
                h = head_front(m, a, 6 * sn, 3 * sn, -3 * sn, ey, mo); h = [x for x in h if x['frame'] is not None]; top += h; out += h
        elif s == 'skirt': out.append(E('skirt', 2 if back else 1 if low else 0, m, a))
        elif s == 'torso':
            k = np.tan(np.deg2rad(LEAN.get(fr, 0))); out.append(E('torso', int(back), mul(m, (1, 0, -k, 1, 0, 0)), a))
        elif s == 'arm_sleeve': x = E('sleeve', 0 if fr < 3 else 1, mul(m, rot(SLEEVE.get(fr, 0))), a); arms.append(x); out.append(x)
        elif s == 'arm_lower_sleeve': x = E('cuff', 0, m, a); arms.append(x); out.append(x)
        elif s == 'hand_paint':
            x = E('hand', HAND.get(fr, 1), m, a); arms.append(x); out.append(x)
            if at[id(e)] in fore: x = E('sleeve', 2, fore[at[id(e)]], a); arms.append(x); out.append(x)
        elif s == 'leg_skin':
            fr = min(fr, 3); a_, b, c, d, x, y = m; ex, ey_ = SOLE[fr]
            if not lying and y > -90: y -= max(0, max(b * (ex + u) + d * (ey_ + 14) + y for u in (-10, 20)) - 3)  # 站在地上时，鞋底不低于地面
            out.append(E('leg', fr, (a_, b, c, d, x, y), a))
        elif s not in BODY: out.append(e)
    tail_ = hair = None
    if tr: t = 0 if abs(ang) < 40 else ang - np.sign(ang) * 40; tail_ = E('tail', int(low), rot(t + 7 * sn, tr['m'][4], tr['m'][5] + (-9 if low else 0)), al(tr))
    if hd:
        t = angle(hd['m']); L = 1. if hd['m'][5] < -170 or lying else float(np.clip((-hd['m'][5] - (20 if low else 10)) / 150, .5, 1))
        i = 3 if back or behind else 0 if L > .87 else 1 if L > .62 else 2; L = min(L, .6) if i == 3 else L
        flip = -1 if hd['m'][0] * hd['m'][3] - hd['m'][1] * hd['m'][2] < 0 else 1
        if hd['frame'] == 3 and hd['m'][5] > -60: hair = E('hair', 4, (-1, 0, 0, 1, hd['m'][4] - 30, -3), al(hd))  # 趴在地上，头发铺在背后
        else: hair = E('hair', i, mul(rot(damp(t), *hd['m'][4:]), (flip, 0, -.03 * sn, L / HAIR[i], 0, 0)), al(hd))
    loose = [x for x in (tail_, hair) if x]
    if back:  # 背对镜头：头和长发在最前，盖住后背；尾巴在裙子前面
        ids = {id(x) for x in top + arms}; out = top + loose + [e for e in out if id(e) not in ids] + arms
    else: out += loose
    if low: out = [dict(e, m=(*e['m'][:5], e['m'][5] - 9)) if e['sym'].startswith('aidupe') else e for e in out]  # 裙摆和鞋有厚度，坐下时整体抬高一点
    return out


BACKS = {1: 7, 0: 8}  # 放松的手、拳头 -> 露出手背的样子


def palms(els):
    """哪些手应该手心朝里、露出手背：正面时是近侧（右手），背对镜头时是两只手，手指朝下或朝身体前面的时候。返回 [(第几个部件, 是不是远侧, 是否露手背)]。

    方向按身体的坐标量，躺着时也对。AiPose.cs 的 Turn() 是同一套规则。"""
    t = next((e for e in els if e['sym'] == 'aidupe_torso'), None); a, b, c, d = t['m'][:4] if t else (1, 0, 0, 1); k = a * d - b * c or 1; o = []
    for i, e in enumerate(els):
        if e['sym'] != 'aidupe_hand' or e['frame'] not in BACKS: continue
        p, q, r, s = e['m'][:4]; f = -1 if (p * s - q * r) / k < 0 else 1; u, v = (d * r - c * s) / k * f, (a * s - b * r) / k; o.append((i, f < 0, u + v > 0 and (f > 0 or bool(t and t['frame'] == 1))))
    return o


def turn(els):
    """该露手背的手换成手背那一面。"""
    o = list(els)
    for i, _, x in palms(els):
        if x: o[i] = dict(o[i], frame=BACKS[o[i]['frame']])
    return o


def turn_clip(fr, least=8):
    """整段动作一起换；只露一下（不到 least 帧）的不换，免得手闪一下。开头和结尾照单独一帧的规则，才接得上别的动作。"""
    P = [palms(f) for f in fr]; o = [list(f) for f in fr]
    for far in (False, True):
        q = [next((x for x in p if x[1] == far), None) for p in P]; s = [x and x[2] for x in q]; i = 0
        while i < len(s):
            j = i
            while j < len(s) and s[j] == s[i]: j += 1
            if s[i] is not None and 0 < i and j < len(s) and j - i < least and s[i - 1] is not None: s[i:j] = [s[i - 1]] * (j - i)
            i = j
        for k, (x, y) in enumerate(zip(q, s)):
            if x and y: e = o[k][x[0]]; o[k][x[0]] = dict(e, frame=BACKS[e['frame']])
    return o


def fit(els):
    """给一帧加上头盔（在头的最前面）和背包（正面时在身体后面、头发和尾巴前面，背面时压在头发上）的位置。AiPose.cs 的 Fit() 是同一套规则。"""
    o = list(els); at = lambda *s: [i for i, e in enumerate(o) if e['sym'][7:] in s and e['sym'].startswith('aidupe_')]; hd, tr = at('head')[:1], at('torso')[:1]
    helm = dict(o[hd[0]], sym='aidupe_helm', frame={1: 1, 2: 2}.get(o[hd[0]]['frame'], 0)) if hd else None
    if tr: i = tr[0]; back = o[i]['frame'] == 1; o.insert(min([k for k in at('tail', 'hair') if back or k > i] or [i + (not back)]), dict(o[i], sym='aidupe_pack', frame=0))
    if helm: o.insert(at('head', 'ahoge', 'eyes', 'mouth')[0], helm)
    return o


BEDS = (('pacify_bed', 65, -127), ('sleep_bed', 65, -127), ('_bed_', 65, -127), ('rest_bed', 65, -127), ('healing_bed', 15, -215), ('med_cot', 15, -215), ('sleep_floor', 0, 0), ('pacify_floor', 0, 0), ('restrain_victim', 0, 0))


HANDLESS = ('anim_idles_hover', 'anim_moonwalk')  # 原版只画了头和手，没有手臂和身体：不画飘着的手


def shown(file, els):
    return [e for e in els if e['sym'] != 'hand_paint'] if any(k in file for k in HANDLESS) else els


def rest_of(file, anim=''):
    """睡觉类动作的床面偏移；别的动作返回 None。"""
    if anim.endswith('_bed'): return 65., -127.
    return next(((float(x), float(y)) for k, x, y in BEDS if k in file), None)
