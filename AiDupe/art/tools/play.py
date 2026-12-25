"""单独设计的动作：娱乐（街机、发气球、收气球、桑拿、热水浴缸、冲浪板、点唱机跳舞、风洞、贴贴纸）。

这里的 make() 是这一批三个脚本共用的拼装流程（stress.py 压力和崩溃、ranch.py 畜牧和其他互动也用它），步骤和 medic.build() 一样：
读原版 -> ACTS 里的表演 -> 手躲开脸 -> 头发和尾巴自己甩 -> 各段接起来。多了三样：
- blow()：头发和尾巴被风吹着、倒过来往下垂，方向是相对世界的。
- on_head()：毛巾、喊叫的线条这类东西按她的头重新对位置。
- LINKS 里可以写 (另一段, 帧号)，风洞、热水浴缸这种分成好几段的靠它接上。"""
import fnmatch, functools, math
import kanim, swim
from operate import *
from moods import SWEAT, TEAR, PUFF, FIERCE, STAR, TEARY, DIZZY, SCREAM, TEETH, WAVY, YUM, WHISTLE, HIPS, BELLY, CHEST, FISTS, TEMPLES, CLASP
from life import fx, notes, hearts, sweat, look, gulp, shake, sway, hop, puffs
from emotes import A, UP, WIDE, CHEEKS, KNEES, pick, hold, add_, bounce, calm, flap, droop, perk, sigh, tears, anger, plant, clamp, wet, bubble_up, settle, CYC
from medic import at_mouth, finish, warp, without, inside, jolts, abed

OWN = ('own', 'own'); STILL_ = ('stand', 'stand')


def blow(hair, tail, a=0, b=0, c=A, e=A, wob=8., rate=.5):
    """头发和尾巴被吹向 hair、tail（世界方向，规则同 swim.flow）。a 到 b 帧吹起来，c 到 e 帧落下。"""
    def f(q, n):
        w = TAU * max(1, round(n * rate / TAU)) / n
        for k, p in enumerate(q):
            u = (ease(a, b, k) if b > a else float(k >= a)) * (1 - ease(c, e, k) if e > c else float(k < c)); h = hair(k) if callable(hair) else hair; t = tail(k) if callable(tail) else tail
            if u > 0: p['wind'] = (h + wob * S(w * k), t + wob * 1.3 * S(w * k - 1.1), u)
    return f


def lift_hair(p, d=128.):
    """头发往头顶那边吹时，贴图里发根那一头会从下巴底下露出来，所以把整片往头发飘去的方向挪，让发根藏在头后面。"""
    if 'wind' not in p or p.get('bed') or p['wind'][2] <= 0: return
    r = np.radians(p['ha'] + damp(p['rot'] + p['lean'])); s = d * min(1., p['wind'][2] * 3) * (1 - math.cos(r - np.radians(angle(head_m(p))))) / 2; warp(p, ('aidupe_hair',), (1, 0, 0, 1, (1 if p['mir'] else -1) * s * math.sin(r), s * math.cos(r)))


def keep_up(q):
    """坐在地上时裙摆不低于地面，弯腰时发梢不垂到地面以下。"""
    for p in q:
        if p['bk'] or p.get('done') or p.get('prone') or 'wind' in p: continue
        low = lambda s: max([lowest(e['m'], s, e['frame']) for e in compose(p) if e['sym'] == s], default=0.); d = low('aidupe_skirt') - 2
        if 0 < d < 60: p['y'] -= d; p['ky'] -= d
        for _ in range(14):
            if low('aidupe_hair') <= 4: break
            p['hl'] *= .96


def on_head(*syms, dx=0., dy=0., s=1.):
    """道具跟着她的头走：原版相对头的位置照搬过来，再按头的坐标挪 dx、dy，放大 s。"""
    def f(q, n):
        for p in q:
            M = mul(mul(head_m(p), (s, 0, 0, s, dx, dy)), inv(p['src']['hm'])); p['hold'] = 0.; warp(p, syms, mul(mul(FLIP_X, M), FLIP_X) if p['mir'] else M)
    return f


def loop_links(van):
    """名字里带 _loop 的和 idle_default 是循环，其余按 operate.links() 的规则。"""
    return {**links(van), **{k: CYC for k in van if k.endswith('_loop') or k == 'idle_default'}}


def make(name, acts, link=None, free=False):
    """一个文件的全部动作：{动作名: [每帧元素]}。free 是脚踩在地上、不对着机器的动作：脚不离地，手臂不拉长。"""
    van = {k: v[1] for k, v in kanim.load_anim(file_of(name)).items() if any(e['sym'] == 'torso' for f in v[1] for e in f)}; link = {k: v for k, v in {**loop_links(van), **(link or {})}.items() if v and k in van}
    swims = name.endswith('_swim'); home = P(swim.T0, done=1) if swims else STAND; ps = {k: to_params(trace(van[k])) for k in link}
    for k, q in ps.items():
        n = len(q); cyc = link[k] == CYC; faces(q)
        if free and not swims: plant(q)
        for pat, fn in acts.items():
            if fnmatch.fnmatch(k, pat) and (pat == k or k not in acts): fn(q, n)
        reveal(q, cyc); free and clamp(q); soften(q, cyc)
        for p in q:
            if 'wind' in p: h, t, u = p['wind']; p['ha'] += (h + p['ha'] * .3 - damp(p['rot'] + p['lean']) - p['ha']) * u; p['tl'] += (t + p['tl'] * .4 - p['rot'] - p['tl']) * u
        if swims: wet(q, n, cyc)
        ground(q)
    for k, q in ps.items():
        a, b = link[k]
        if a == 'cyc': continue
        def goal(t, i): return home if t == 'stand' else ps[t[0]][t[1]] if isinstance(t, tuple) else ps[t][i]
        if a != 'own': (settle if free or a == 'stand' else meet)(q, goal(a, -1 if 'pst' in k else 0), min(7, n_half(q)), False)
        if b != 'own': (settle if free or b == 'stand' else meet)(q, goal(b, 0), min(7, n_half(q)), True)
    for q in ps.values():
        if free and not swims: keep_up(q)
        for p in q: lift_hair(p)
    return {k: [finish(p) for p in q] for k, q in ps.items()}


def n_half(q): return max(2, len(q) // 2)


# ---------- 表演 ----------
GLEE = lambda n: look((0, n, 5, 6))
WAVE_ = lambda beats: (lambda q, n: [bump(p, tl=12 * S(TAU * k / n * beats), er=5 * S(TAU * k / n * beats), el=-5 * S(TAU * k / n * beats)) for k, p in enumerate(q)])
TOWEL = on_head('towel', dx=-4., dy=-26., s=1.16)


def tunnel():
    """风洞：风小时吓得大叫、摔下来；风正好时张开手飞；风大时枕着手躺着飘。"""
    up = lambda *t, **d: blow(168., 66., *t, wob=9., rate=.8, **d); low = lambda *t: blow(150., 30., *t, wob=8., rate=.8)
    return {'weak_working_front_pre': chain_(look((0, 15, TEARY, WAVY)), droop(2, 8, A, A)), 'weak_working_back_pre': chain_(look((0, 60, TEARY, WAVY)), up(0, 5)), 'weak_working_loop': chain_(look((0, 42, 4, SCREAM), (14, 28, TEARY, SCREAM)), up(), shake(0, 42, 2.2, TAU / 42 * 9), fx((TEAR, 4, 24, 46, -10, 8, -60, .9, 180), (TEAR, 18, 38, -42, -10, -8, -60, .9, 180))),
            'weak_working_back_pst': chain_(look((0, 5, 4, SCREAM), (5, 34, DIZZY, WAVY), (34, 46, TEARY, SCREAM), (46, 56, TEARY, WAVY)), up(0, 0, 1, 2), abed(-132., 0, 2, 37, 40), startle(5)), 'weak_working_front_pst': chain_(look((0, 60, TEARY, WAVY), (14, 20, 4, WAVY)), droop(8, 16, 40, 48), sigh(20, .9)),
            'medium_working_front_pre': chain_(look((0, 60, 5, 6)), perk(0, 6, A, A)), 'medium_working_back_pre': chain_(look((0, 60, 5, 6), (12, 60, 5, SCREAM)), low(0, 5)), 'medium_working_loop': chain_(look((0, 40, 5, SCREAM), (12, 26, 5, 6)), low(), WAVE_(2)), 'medium_working_back_pst': chain_(look((0, 60, 5, 6)), low(0, 0, 4, 14)), 'medium_working_front_pst': chain_(look((0, 60, 5, 6), (24, 60, 5, 1)), hearts(10)),
            'strong_working_front_pre': look((0, 60, 5, 1)), 'strong_working_back_pre': chain_(look((0, 60, 5, 1)), up(0, 5)), 'strong_working_loop': chain_(look((0, 35, 5, 1), (10, 22, 5, WHISTLE)), up(), WAVE_(1)), 'strong_working_back_pst': chain_(look((0, 60, 5, 6), (14, 60, 5, 1)), up(0, 0, 4, 14)), 'strong_working_front_pst': look((0, 60, 5, 1))}


def tunnel_links(van):
    o = {}
    for w in ('weak', 'medium', 'strong'):
        n = lambda x: f'{w}_working_{x}'; o[n('loop')] = CYC; o[n('front_pre')] = ('stand', 'own') if n('back_pre') in van else ('own', n('loop'))
        if n('back_pre') in van: o[n('back_pre')] = ((n('front_pre'), -1), n('loop'))
        o[n('back_pst')] = ((n('loop'), 0), 'own'); o[n('front_pst')] = ((n('back_pst'), -1), 'stand')
    return o


SEA = lambda *t: blow(74., 14., *t, wob=9., rate=.9)  # 冲浪时对面有风扇吹着
def surf(eyes, mouth, *extra, **more): return {'working_pre': chain_(look((0, 26, 1, 8), (26, 38, eyes, mouth)), SEA(26, 36)), 'working_loop': chain_(look((0, 60, eyes, mouth)), SEA(), *extra), 'working_pst': chain_(look((0, 13, eyes, mouth), (13, 27, 5, 1)), SEA(0, 0, 4, 12)), **more}
def fart(q, n):
    """泡着泡着放了个屁：先一愣，再缩进水里装没事，最后又眯眼笑。"""
    chain_(look((0, 96, 5, 1), (96, 112, 4, 7), (112, 150, 1, 8), (150, 250, TEARY, WAVY), (176, 180, 2, WAVY), (214, 218, 2, WAVY), (250, 300, 6, WHISTLE), (300, n, 5, 1)), shake(96, 110, 2.), sweat(154, 190, 222), add_(150, 164, 238, 252, er=-14., el=14.), notes(258, 276), sway(6, 2.))(q, n)


ACTS = {
    'arcade_cabinet_playerone': {'working_pre': look((0, 8, STAR, 6)), 'working_loop_one_p': chain_(groove(6, 2., 3., 13.), startle(47, 104, 152), peek((66, 88), (150, 168))), 'working_pst': look((0, 15, 5, 6))},
    'arcade_cabinet_playertwo': {'working_pre': look((0, 7, STAR, 6)), 'working_loop_two_p': chain_(groove(6, 2., 3., 13.), startle(30, 84, 128), peek((96, 116),)), 'working_pst': look((0, 23, 5, 6))},
    'balloon_artist': {'working_pre': chain_(look((0, 9, 5, 1), (30, 54, 5, SCREAM), (42, 54, 5, 6)), perk(30, 35, A, A), hearts(36)), 'working_loop': chain_(GLEE(59), groove(2, 2., 3., 13.), perk(0, 0, A, A), hearts(14, 34)), 'working_pst': chain_(look((0, 8, 5, 1), (8, 24, STAR, 6), (24, 32, 5, 1)), perk(0, 0, 20, 30))},
    'balloon_receiver': {'working_pre': chain_(look((0, 12, 1, 1), (12, 40, STAR, 6), (40, 54, 5, 6)), perk(12, 18, A, A), hearts(20)), 'working_loop': chain_(look((0, 9, 5, 1), (9, 28, 5, SCREAM), (28, 46, STAR, 6), (46, 59, 5, 6)), perk(0, 0, A, A), hearts(12, 40)), 'working_pst': chain_(look((0, 32, 5, 1)), perk(0, 0, 12, 24), add_(wob=lambda k: dict(tl=9 * S(k * .5) * pulse(k, 0, 32))))},
    'sauna': {'working_pre': chain_(look((0, 12, 5, 1), (58, 76, 5, 6), (76, 89, 5, 1)), inside(44, 60), TOWEL), 'working_loop': chain_(look((0, 90, 5, 1), (22, 46, 5, WHISTLE), (64, 78, 5, YUM)), inside(), sway(2, 2.5, 8.), TOWEL, puffs(26)), 'working_pst': chain_(look((0, 6, 5, 1), (6, 23, 5, SCREAM), (23, 48, 4, 7), (48, 62, 5, 6), (62, 98, 5, 1)), inside(0, 0, 50, 62), TOWEL)},
    'mechanical_surfboard': surf(4, TEETH, shake(0, 60, 1.8, TAU / 60 * 15), sweat(4, 32), look((22, 36, TEARY, WAVY))),
    'mechanical_surfboard2': surf(5, 6, look((14, 40, 5, SCREAM)), WAVE_(2)),
    'mechanical_surfboard3': surf(5, SCREAM, look((20, 44, STAR, 6)), WAVE_(2)),
    'phonobox_danceone': {'working_pre': GLEE(12), 'working_loop': chain_(GLEE(30), look((8, 15, 5, SCREAM), (23, 30, 5, SCREAM)), WAVE_(2), perk(0, 0, A, A)), 'working_pst': look((0, 8, 5, 6), (8, 13, 5, 1))},
    'phonobox_dancetwo': {'working_pre': look((0, 12, 5, 1)), 'working_loop': chain_(look((0, 30, 5, TEETH), (0, 15, 5, 6)), groove(2, 3., 4., 14.), perk(0, 0, A, A)), 'working_pst': look((0, 13, 5, 1))},
    'phonobox_dancethree': {'working_pre': look((0, 12, 5, 1)), 'working_loop': chain_(look((0, 60, 5, 1), (18, 34, 5, WHISTLE)), WAVE_(2), notes(4, 20)), 'working_pst': look((0, 13, 5, 1))},
    'hottub': {'working_pre_front': chain_(look((0, 8, STAR, 6)), startle(30)), 'working_pre_back': chain_(look((11, 30, 5, SCREAM), (30, 38, 5, 1)), blow(150., 60., 0, 3, 4, 14)), 'working_loop1': chain_(look((0, 249, 5, 1), (40, 84, 5, WHISTLE), (130, 170, 6, 1), (200, 226, 5, YUM)), sway(4, 3., 8.), notes(42, 58)), 'working_loop2': chain_(look((0, 283, 5, 1), (20, 44, 5, 6), (90, 170, 2, 1), (170, 216, 5, 6)), sway(3, 2.)),
               'working_loop3': fart, 'working_pst_back': chain_(look((0, 16, 5, 1), (16, 24, 5, 6)), blow(120., 30., 17, 21)), 'working_pst_front': chain_(look((0, 16, 5, 6), (16, 42, 5, SCREAM), (42, 45, 5, 1)), blow(150., 50., 0, 0, 6, 16), hearts(22))},
    'anim_stickers': {'working_pre': look((0, 9, 5, 1)), 'working_loop': groove(4, 0., 3., 14.), 'working_pst': chain_(look((0, 18, 5, 6)), hearts(4))}}
ACTS.update({f'windtunnel_{s}': tunnel() for s in ('left', 'center', 'right')}); ACTS['windtunnel_right']['medium_working_front_pre'] = ACTS['windtunnel_right']['medium_working_back_pre']  # 右边中风这段原版起错了名字：没有 back_pre，front_pre 的内容其实是 back_pre
H = 'working_loop1'
LINKS = {'arcade_cabinet_playerone': {'working_pre': ('stand', 'working_loop_one_p'), 'working_loop_one_p': CYC, 'working_pst': ('working_loop_one_p', 'stand')}, 'arcade_cabinet_playertwo': {'working_pre': ('stand', 'working_loop_two_p'), 'working_loop_two_p': CYC, 'working_pst': ('working_loop_two_p', 'stand')},
         'hottub': {'working_pre_front': ('stand', 'own'), 'working_pre_back': (('working_pre_front', -1), H), H: CYC, 'working_loop2': (H, H), 'working_loop3': (H, H), 'working_pst_back': ((H, 0), 'own'), 'working_pst_front': (('working_pst_back', -1), 'stand')}}
FREE = ('balloon_artist', 'balloon_receiver', 'phonobox_danceone', 'phonobox_dancetwo', 'phonobox_dancethree', 'anim_stickers')
NAMES = list(ACTS)


@functools.lru_cache(None)
def build(name):
    link = tunnel_links(kanim.load_anim(file_of(name))) if name.startswith('windtunnel') else LINKS.get(name)
    return make(name, ACTS[name], link, name in FREE)


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    return {(file_of(n), k): v for n in NAMES for k, v in build(n).items()}
