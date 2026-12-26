"""单独设计的动作：日常互动（上厕所、洗手、洗澡、喝东西、拖地、雕刻、研究、学技能）。

做法和 operate.py 一样：手脚跟着原版落在机器上，自己的表演写在 ACTS 里。她的脸比原版低、比原版大，
所以杯子、瓶子和书要用 carry()、below() 另外对准她的嘴。"""
import functools
import kanim, operate
from daily import *
from operate import *
from moods import FIERCE, STAR, TEARY, DIZZY, SCREAM, TEETH, WAVY, YUM, WHISTLE, SWEAT, TEAR, PUFF, NOTE, HEART, fall_, fxs


# ---------- 把东西送到嘴边 ----------
def curve(keys, k):
    """关键帧之间缓入缓出：[(帧, 数, 数……)] -> 第 k 帧的几个数。"""
    if k <= keys[0][0]: return np.array(keys[0][1:], float)
    for a, b in zip(keys, keys[1:]):
        if k <= b[0]: u = ease(a[0], b[0], k); return np.array(a[1:], float) * (1 - u) + np.array(b[1:], float) * u
    return np.array(keys[-1][1:], float)


def carry(hands, *keys):
    """手和手里的东西多挪一点，方向按头的朝向算。keys 是 (帧, 往右, 往下, 是不是完全由这里安排)。"""
    def f(q, n):
        for k, p in enumerate(q):
            dx, dy, u = curve(keys, k); H = head_m(p); d = np.subtract(at(H, (dx, dy)), at(H, (0, 0)))
            for s in hands: p['w' + s] = tuple(np.add(p['w' + s], d)); p['free' + s] = u
            if u: p['hold'] = 130.  # 瓶子长，中心离手远，也要跟着手走
    return f


def reach(hands, *keys):
    """手多伸出去一点，方向不跟着头转。keys 是 (帧, 往右, 往下)。"""
    def f(q, n):
        for k, p in enumerate(q):
            d = curve(keys, k)
            for s in hands: p['w' + s] = tuple(np.add(p['w' + s], d))
    return f


def swap(a):
    """从第 a 帧起左右手认反了，换回来。"""
    def f(q, n):
        for p in q[a:]:
            for k in ('w', 'mv', 'gone'): p[k + 'n'], p[k + 'f'] = p[k + 'f'], p[k + 'n']
            for k in ('dir', 'z', 'f'): p['n' + k], p['f' + k] = p['f' + k], p['n' + k]
            p['src'] = dict(p['src'], n=p['src']['f'], f=p['src']['n'])
    return f


def below(sym, y):
    """书不挡眼睛：道具的中心在头的坐标里不高于 y，拿着它的手一起往下挪。"""
    def f(q, n):
        D = np.zeros(n)
        for k, p in enumerate(q):
            r = p['src']; e = next((e for e in r['orig'] if e['sym'] == sym), None)
            if e: D[k] = max(0., y - at(inv(head_m(p)), mul(r['M'], e['m'])[4:])[1])
        for p, d in zip(q, smooth(D, 2)):
            H = head_m(p); v = np.subtract(at(H, (0, d)), at(H, (0, 0))); e = next((e for e in p['src']['orig'] if e['sym'] == sym), None); c = e and mul(p['src']['M'], e['m'])[4:]
            for s in 'nf':
                if c is None or np.hypot(*np.subtract(c, p['w' + s])) < 75: p['w' + s] = tuple(np.add(p['w' + s], v)); p['free' + s] = float(ease(0, 8, d))
    return f


def rise(dy, a=0, b=0, c=0, d=0):
    """整个人往上挪，让脸正好在小窗后面。a 到 b 升起来，c 到 d 放下。"""
    def f(q, n):
        for k, p in enumerate(q):
            u = (ease(a, b, k) if b > a else 1.) * (1 - ease(c, d, k) if d > c else 1.); p['y'] -= dy * u; p['ky'] -= dy * u
            for s in 'nf': p['w' + s] = (p['w' + s][0], p['w' + s][1] - dy * u)
    return f


# ---------- 小动作 ----------
def rub(beats, hands='nf', ax=5., ay=5., dy=0.):
    """两只手打着圈互相搓。dy 把两只手上下错开，都看得见。"""
    def f(q, n):
        for k, p in enumerate(q):
            for s, m in zip('nf', (1, -1)):
                if s in hands: w = TAU * k / n * beats; p['w' + s] = (p['w' + s][0] + m * ax * S(w), p['w' + s][1] + m * ay * (C(w) if len(hands) > 1 else S(2 * w) * .5) + m * dy)
    return f


def fx(*items):
    """小特效：(种类, 开始帧, 结束帧, x, y, 往右飘, 往下飘, 大小, 角度)，坐标跟着头。"""
    def f(q, n):
        for k, p in enumerate(q): p['pop'] = [*p.get('pop', []), *fxs(*[(kd, fall_(k, max(n, b), a, b, *r)) for kd, a, b, *r in items])]
    return f


def notes(*starts, x=96, side=1): return fx(*[(NOTE, a, a + 38, x * side, -40, (24 + 8 * (i % 2)) * side, -72, 1.05, (-8, 8)[i % 2] * side) for i, a in enumerate(starts)])
def hearts(*starts): return fx(*[(HEART, a, a + 30, (-46, 58, 8)[i % 3], -96, (-10, 10, 0)[i % 3], -50, .85, (-8, 8, 0)[i % 3]) for i, a in enumerate(starts)])
def sweat(*starts): return fx(*[(SWEAT, a, a + 24, (70, -52)[i % 2], -72, (4, -4)[i % 2], 40, .8, 0) for i, a in enumerate(starts)])
def puffs(*starts): return fx(*[(PUFF, a, a + 24, 26, -2, 38, -14, .75, 0) for a in starts])


def look(*spans):
    """按帧换表情：(从, 到, 眼睛, 嘴)，None 是不改。"""
    def f(q, n):
        for a, b, e, m in spans:
            for p in q[a:b]:
                if not p['hd']: p['ey'] = p['ey'] if e is None else e; p['mo'] = p['mo'] if m is None else m
    return f


def gulp(beats, a=0, b=10 ** 6):
    """一口一口往下咽：头轻轻点，耳朵跟着动。"""
    def f(q, n):
        b_ = min(b, n)
        for k in range(a, b_): u = (1 - C(TAU * (k - a) / (b_ - a) * beats)) / 2; bump(q[k], hy=2.2 * u, er=6 * u, el=-6 * u, ah=5 * u)
    return f


def shake(a, b, amp=1.4, rate=1.6):
    """发抖。a 到 b 之间，两头渐弱。"""
    def f(q, n):
        for k in range(a, min(b, n)): u = 1. if a == 0 and b >= n else pulse(k, a, b); bump(q[k], hr=amp * S(k * rate) * u, x=amp * .6 * S(k * rate + 1) * u)
    return f


def sway(beats, tilt=4., tail=10.):
    """舒舒服服地左右晃脑袋。"""
    def f(q, n):
        for k, p in enumerate(q): w = TAU * k / n * beats; bump(p, hr=tilt * S(w), hx=1.5 * S(w), tl=tail * S(w - .6), er=4 * S(2 * w), el=-4 * S(2 * w))
    return f


def hop(*at_, high=9., w=12):
    """原地小跳一下：先压低，再跳起来。只给脚踩在地上的时候用。"""
    def f(q, n):
        for t in at_:
            for k in range(max(0, t), min(n, t + w)): u = pulse(k, t + 2, t + w); bump(q[k], y=-high * u, ky=-high * u, sq=.05 * (pulse(k, t - 3, t + 4) - .6 * u), er=10 * u, el=-10 * u, tl=12 * S((k - t) * .6) * u)
    return f


SIPE = (-12, 34, 1.)  # 咖啡杯：杯沿贴着嘴
ACTS = {
    'outhouse': {'working_loop': chain_(dangle(3, 8.), look((0, 45, 1, WHISTLE), (45, 90, 5, WHISTLE)), notes(2, 46)), 'working_pre': shake(16, 37, 1.2), 'working_pst': look((0, 24, 6, 8), (24, 62, 5, 6)), 'unclog_loop': chain_(effort(2, 0., .8, False), look((0, 28, 4, WAVY)), sweat(3)), 'unclog_pre': look((14, 26, 1, WAVY)), 'unclog_pst': look((0, 8, 4, WAVY), (9, 24, 5, 1)),
                 'degunk_loop': chain_(effort(1, 0., .9, False), look((0, 22, FIERCE, 5))), 'degunk_pst': joy},
    'toiletflush': {'working_loop': sway(2, 3.), 'working_pst': look((20, 64, 5, 6)), 'degunk_loop': chain_(effort(1, 0., .9, False), look((0, 22, FIERCE, 5)))},
    'gravitas_toilet': {'working_loop': shake(5, 16, 2.), 'working_pst': joy},
    'shower': {'working_pre': look((0, 19, 5, 6)), 'working_loop': chain_(rub(5, 'n', 7., 5.), sway(2, 5.), look((0, 34, 5, 1), (34, 69, 5, WHISTLE)), notes(2, 32)), 'working_pst': look((0, 14, 5, 1))},
    'wash_sink': {'working_pre': reach('f', (4, 0, 0), (8, -176, 4)), 'working_loop': chain_(reach('f', (0, -176, 4)), rub(3, dy=6.), sway(1, 3.5, 14.)), 'working_pst': chain_(reach('f', (0, -176, 4), (5, 0, 0)), joy)},
    'washbasin': {'working_pre': reach('f', (4, 0, 0), (8, -176, 4)), 'working_loop': chain_(reach('f', (0, -176, 4)), rub(3, dy=6.), sway(1, 3.5, 14.)), 'working_pst': chain_(reach('f', (0, -176, 4), (5, 0, 0)), joy)},
    'handsanitizer': {'working_loop': chain_(shake(17, 44, 1.6), look((0, 48, 4, WAVY))), 'working_pst': look((0, 6, 4, WAVY), (6, 11, TEARY, 5))},
    'ore_scrubber': {'working_pre': swap(-2), 'working_loop': chain_(swap(-2), effort(1, 1.2, .9, False), look((0, 32, 1, 5), (10, 20, 4, 4))), 'working_pst': joy},
    'watercooler': {'working_pre': chain_(carry('n', (63, 0, 0, 0), (68, -40, 24, 1)), look((44, 66, 5, 6))), 'working_loop': chain_(carry('n', (0, -40, 24, 1)), gulp(2), look((0, 24, 2, 8))), 'working_pst': chain_(carry('n', (0, -40, 24, 1), (5, 0, 0, 0)), look((9, 25, 5, YUM)), hearts(12))},
    'espresso_machine': {'working_pre': chain_(carry('f', (207, 0, 0, 0), (215, *SIPE)), look((8, 60, STAR, 6), (92, 186, 5, 1), (186, 208, STAR, 6), (214, 221, 5, 8)), sway(3, 2.)),
                         'working_loop': chain_(carry('f', (0, *SIPE), (36, *SIPE), (45, 0, 0, 0), (65, 0, 0, 0), (74, *SIPE)), gulp(3, 2, 34), look((0, 40, 5, 8), (40, 68, 5, YUM), (68, 75, 5, 8)), puffs(42), hearts(40)), 'working_pst': chain_(carry('f', (0, *SIPE), (6, 0, 0, 0)), look((4, 30, 5, 1), (30, 54, 5, 6)))},
    'sodamaker': {'working_pre': look((8, 118, 5, 6), (118, 131, 2, 8)), 'working_loop': chain_(carry('nf', (0, -36, 0, 1), (6, -38, 50, 1), (33, -38, 50, 1), (40, -36, 0, 1)), gulp(4, 6, 34), look((0, 34, 2, 8), (34, 46, 4, SCREAM), (46, 60, TEARY, WAVY), (60, 64, 2, 8)), shake(35, 58, 2.), puffs(36)), 'working_pst': look((0, 4, 5, 1), (4, 24, 5, YUM))},
    'juicer': {'working_pre': carry('nf', (120, 0, 0, 0), (129, -40, 37, 1)), 'working_loop': chain_(carry('nf', (0, -40, 37, 1)), gulp(3, 0, 38), look((0, 38, 1, 8), (38, 82, 5, 7), (82, 110, 5, 1)), hearts(44, 54, 64)),
               'working_pst': chain_(carry('nf', (0, -40, 37, 1), (6, 0, 0, 0)), look((7, 20, 5, SCREAM), (20, 60, 4, 7), (60, 96, 5, YUM)), puffs(58))},
    'anim_mop_dirtywater': {'working_pre': look((18, 32, FIERCE, 5)), 'working_loop': chain_(effort(2, 0., .8, False), look((0, 13, 4, 4), (13, 26, 1, 5), (26, 39, 4, 4), (39, 52, 1, 5)), sweat(4, 30)), 'working_pst': look((0, 5, 4, 4), (5, 15, 5, 1))},
    'sculpture': {'working_loop': chain_(carry('f', (0, 22, 14, 0)), startle(11, 27)), 'working_pre': carry('f', (6, 0, 0, 0), (13, 22, 14, 0)), 'working_pst': chain_(carry('f', (0, 22, 14, 0), (7, 0, 0, 0)), joy)},
    'research_center': {'working_loop': chain_(hum(4, up=1.5, tilt=2.5), notes(64, side=-1)), 'working_pst': joy},
    'research2': {'working_loop': chain_(hum(4, up=1.5, tilt=2.5), peek((52, 74))), 'working_pst': joy},
    'research_space': {'working_pre': look((165, 206, STAR, 6)), 'working_loop': chain_(sway(3, 3.), look((0, 177, STAR, 6), (60, 92, STAR, 1), (140, 177, STAR, 1))), 'working_pst': look((0, 42, STAR, 1), (42, 76, 1, 1), (76, 98, 5, 6))},
    'research_unlock': {'working_pre': look((60, 90, 1, 7), (90, 128, 4, 4), (128, 146, STAR, 6)), 'working_loop': look((0, 11, STAR, 6)), 'working_pst': chain_(shift(-14, a=16, b=24), look((8, 84, STAR, 6), (84, 206, 5, 1), (206, 232, 5, 6)), sway(4, 2.5), hearts(96, 130, 160))},
    'telescope': {'working_pre': tuck(30, 46, 0, 0), 'working_loop': chain_(tuck(0, 0, 0, 0), sway(4, 2.), look((0, 60, 1, 8), (60, 120, STAR, 6), (120, 200, 0, 8), (200, 300, 1, 8), (300, 360, STAR, 6), (360, 408, 1, 8))), 'working_pst': tuck(0, 0, 16, 26)},
    'geotuner': {'working_loop': chain_(hum(6, up=1.5, tilt=2.), peek((106, 128))), 'working_pst': look((26, 58, 5, 6))},
    'mission_control_station': {'working_loop': chain_(sway(5, 2.), look((0, 96, 0, 1), (96, 144, 1, 6), (144, 200, STAR, WHISTLE))), 'working_pst': look((20, 44, 5, 1))},
    'job_station': {'working_pre': look((22, 48, STAR, 6)), 'working_loop': chain_(effort(1, 0., .7, False), look((0, 30, 4, 6))), 'working_pst': look((4, 20, STAR, 6), (20, 36, 5, 1))},
    'respeccer': {'working_pre': chain_(rise(74, 60, 84), tuck(56, 78, 0, 0), look((60, 100, 1, WAVY))), 'working_loop': chain_(rise(74), tuck(0, 0, 0, 0), look((0, 60, TEARY, WAVY), (60, 200, DIZZY, WAVY), (200, 241, TEARY, WAVY))), 'working_pst': chain_(rise(74, 0, 0, 10, 32), tuck(0, 0, 16, 34), look((0, 60, DIZZY, WAVY), (60, 74, 4, 5)))},
    'neuralvacillator': {'working_pre': look((22, 60, 1, 1), (60, 104, 1, WAVY), (104, 140, TEARY, WAVY), (140, 148, 4, 4)), 'working_loop': chain_(shake(0, 42, 1.6, TAU / 6), look((0, 42, DIZZY, WAVY))), 'working_pst': look((0, 24, DIZZY, WAVY), (24, 36, 1, 8))},
    'hqbase_skill_upgrade': {'upgrade': chain_(look((60, 128, STAR, 6), (128, 178, 5, 6), (208, 220, 5, 1)), hop(178, 192))},
    'anim_skills_upgrade': {'hat_wait_pre': below('manual_for_dupes', 34), 'hat_wait_loop': chain_(below('manual_for_dupes', 34), sway(2, 2.)), 'hat_wait_pst': chain_(below('manual_for_dupes', 34), look((28, 90, STAR, 6)), hearts(34, 48, 60))},
    'anim_hat': {'hat_wait_pre': below('manual_for_dupes', 34), 'hat_wait_loop': chain_(below('manual_for_dupes', 34), sway(2, 2.)), 'hat_wait_pst': below('manual_for_dupes', 34), 'hat_first': chain_(look((14, 122, STAR, 6), (122, 170, 5, 1)), hearts(40, 62, 84)), 'hat_on': look((20, 58, STAR, 6)), 'hat_off': look((6, 22, 2, 8))}}
STILL_ = ('stand', 'stand')
LINKS = {'espresso_machine': {'on': None, 'off': None}, 'sodamaker': {'on': None, 'off': None}, 'anim_hat': {'hat_first': STILL_, 'hat_off': STILL_, 'hat_on': STILL_}}
NAMES = ['outhouse', 'toiletflush', 'gravitas_toilet', 'shower', 'wash_sink', 'washbasin', 'handsanitizer', 'ore_scrubber', 'watercooler', 'espresso_machine', 'sodamaker', 'juicer', 'anim_mop_dirtywater', 'sculpture',
         'research_center', 'research2', 'research_space', 'research_unlock', 'telescope', 'geotuner', 'mission_control_station', 'job_station', 'respeccer', 'neuralvacillator', 'hqbase_skill_upgrade', 'anim_skills_upgrade', 'anim_hat']
operate.ACTS.update(ACTS); operate.LINKS.update(LINKS)


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    o = operate.clips(NAMES)
    for k, a, b in (('working_pre', 88, 100), ('working_loop', 0, 241), ('working_pst', 0, 9)):  # 舱门关着：只看得见小窗里的脸，尾巴和头发不从舱壁里穿出来
        c = o['anim_interacts_respeccer', k]; c[a:b] = [[e for e in f if e['sym'] not in ('aidupe_tail', 'aidupe_hair', 'aidupe_ear', 'aidupe_ahoge')] for f in c[a:b]]
    return o
