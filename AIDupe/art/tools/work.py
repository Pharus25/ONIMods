"""单独设计的动作：挖掘和建造（拾取、存放、喷漆、收割等用工具枪的动作也是这一套）。

五个方向：平、斜上、上、斜下、下；站着、在梯子上、在滑杆上和水里各一套。帧数和原版一致。"""
import dupe
from daily import *
from climb import LADDER, POLE

GRIP_AT, HOLD_AT = (-5, 14), (72, 3)  # 枪上握把和托举的位置，所有工具枪都一样


def grip(p):
    """两只手跟着枪走：近侧手握着握把，远侧手托着枪管。"""
    g = mul(rot(p['ga'], p['gx'], p['gy']), (p['gs'], 0, 0, p['gs'] * p['gm'], 0, 0)); n, f = at(g, GRIP_AT), at(g, HOLD_AT); return P(p, nx=n[0], ny=n[1], fx=f[0], fy=f[1])


ARMS = dict(nl=44., nu=50., nb=1., nf=0, fl=42., fu=46., fb=-1., ff=1, fup=1, gun=1)
AIM = dict(
    fwd=P(STAND, lean=-3., y=4., a1=16., a2=-14., gx=-34., gy=-80., ga=0., tl=6., skw=.04, hr=2., **ARMS),
    diag_up=P(STAND, lean=-8., y=4., a1=18., a2=-16., gx=-14., gy=-68., ga=-32., tl=8., skw=.04, hr=-5., hx=-8., **ARMS),
    up=P(STAND, lean=-9., y=5., x=-10., a1=16., a2=-18., gx=66., gy=-92., ga=-83., gm=-1., tl=10., skw=.05, hr=-9., hx=-14., **ARMS),
    diag_dn=P(STAND, lean=4., y=3., a1=14., a2=-16., gx=-52., gy=-96., ga=32., gs=.7, tl=2., skw=.04, hr=4., hy=-2., **ARMS),
    dn=P(STAND, lean=2., y=-4., a1=24., a2=-24., gx=-4., gy=-116., ga=88., gs=.62, tl=-4., skw=.1, hr=5., hy=-5., **ARMS))
AIM = {k: grip(v) for k, v in AIM.items()}

# 站的地方：在梯子上时一只脚踩着横档、尾巴从下面勾住；在滑杆上时两脚夹着杆、尾巴盘在杆下；水里蹬腿摆尾
STANCE = dict(
    ground={},
    ladder=dict(x=-8., y=-16., gnd=0, a1=14., a2=-30., f1=1, f2=1, l1=8., tl=-30., skw=.02),
    pole=dict(x=-14., y=-16., gnd=0, a1=-14., a2=-20., f1=1, f2=2, l2=8., tm=1, tl=50., tx=-10., ty=10., skw=0.),
    swim=dict(y=-4., gnd=0, a1=14., a2=-20., f1=1, f2=1, tl=-18., hl=.86, skh=.06))
N = 19
RESTS = dict(ladder=LADDER, pole=POLE)  # 掏枪之前的姿势，没写的是站着；喷气飞行的在 hover.py 里加


def beam(k, aim, where):
    """开着工具枪的循环：枪身不停抖，身体被后坐力一下一下往回推；朝下挖时像抱着风钻一样上下颠。"""
    p = {**AIM[aim], **STANCE[where]}; w = TAU * k / N; a = np.radians(p['ga']); buzz = 1.5 * S(5 * w) + .7 * S(8 * w + 1); push = 7.5 * (.5 - .5 * C(2 * w)); rec = push + buzz
    bob = 9 * abs(S(2 * w)) if aim == 'dn' else 3 * (.5 - .5 * C(2 * w)); lift = -bob if aim == 'dn' or where != 'ground' else bob
    p = add(p, gx=-rec * np.cos(a), gy=-rec * np.sin(a) + (bob * .8 if aim == 'dn' else 0), y=lift, sq=.02 * S(2 * w - .5), lean=-.3 * push * np.cos(a), hr=1.4 * S(2 * w - .6), hy=.8 * S(5 * w), ah=9 * S(2 * w - 1.2), er=8 * S(2 * w - .9), el=-8 * S(2 * w - .9), hs=.04 * S(w), hl=-.02 * S(2 * w - 1),
            tl=5 * S(w - .5), skw=.03 * S(2 * w - .8), skh=.04 * S(2 * w - 1.4))
    if where == 'swim': p = add(p, a1=20 * S(w), a2=-20 * S(w), tl=10 * S(w - .8), y=-3 * S(w), ha=3 * S(w - 1))
    elif where == 'pole': p = add(p, rot=1.2 * S(w))
    return grip(p)


def draw_gun(n, aim, where):
    """掏枪：手伸到背后，抽出枪来转一圈，稳稳端住。收枪是倒过来的。"""
    a = {**AIM[aim], **STANCE[where]}; rest = RESTS.get(where) or {**STAND, **STANCE[where]}; soft = {k: a[k] for k in a if k not in DISCRETE}; m = n - 1
    start = P(rest, gx=-58., gy=-150., ga=a['ga'] - 300., gs=.4, gm=a['gm']); body = {k: v for k, v in soft.items() if k not in ('gx', 'gy', 'ga', 'gs', 'nx', 'ny', 'fx', 'fy', 'fl', 'fu', 'fb')}
    q = play(n, [(.3 * m, dict(nx=-60., ny=-146., nl=44., nu=50., nb=1., hr=6., lean=5., sq=.05, er=-7., el=7., hold='gx gy ga gs')), (.72 * m, {**body, 'gx': a['gx'], 'gy': a['gy'] - 10., 'ga': a['ga'] + 9., 'gs': a['gs'] * 1.08, 'sq': -.03}), (.86 * m, dict(sq=.06, gy=a['gy'] + 5., ga=a['ga'] - 3., gs=a['gs'], skh=a['skh'] - .06, er=8., el=-8., ah=-8.)), (m, {**soft, 'sq': 0., 'er': 0., 'el': 0., 'ah': 0.})], start)
    o = []
    for k, p in enumerate(q):
        out = k > .28 * m; p.update({d: a[d] for d in DISCRETE} if out else {d: rest[d] for d in DISCRETE})
        if out: g = grip(p); t = ease(.55 * m, .85 * m, k); p = P(p, nx=g['nx'], ny=g['ny'], fx=p['fx'] + (g['fx'] - p['fx']) * t, fy=p['fy'] + (g['fy'] - p['fy']) * t, fl=rest['fl'] + (a['fl'] - rest['fl']) * t, fu=rest['fu'] + (a['fu'] - rest['fu']) * t, fb=a['fb'], fup=int(t > .5))
        o.append(p)
    return o


def clips():
    """{(文件, 动作名): [每帧元素]}"""
    o = {}
    for where, file, head in (('ground', 'default', ''), ('ladder', 'default', 'ladder_'), ('pole', 'firepole', 'pole_'), ('swim', 'swim', 'swim_')):
        file = 'anim_construction_' + file; van = kanim.load_anim(file); old = lambda nm, k: dupe.pose(dupe.shown(file, van[nm][1][k]), dupe.rest_of(file + '_kanim', nm)); climb = where in ('ladder', 'pole')
        for aim in AIM:
            tail = ('' if aim == 'fwd' else '_' + aim) if climb else '_' + aim; pre, pst = f'{head}dig{tail}_pre', f'{head}dig{tail}_pst'; loop = f'{head}dig_loop{tail}' if climb and 'diag' in aim else f'{head}dig{tail}_loop'
            a, b = len(van[pre][1]), len(van[pst][1]); A, B = [fig(p) for p in draw_gun(a, aim, where)], [fig(p) for p in draw_gun(b, aim, where)][::-1]
            if where == 'swim': A[:2] = [old(pre, k) for k in (0, 1)]; B[-2:] = [old(pst, k) for k in (b - 2, b - 1)]
            o[file, pre], o[file, loop], o[file, pst] = A, [fig(beam(k, aim, where)) for k in range(len(van[loop][1]))], B
    return {k: [e + extras(k[0], k[1], i, len(fr), e) for i, e in enumerate(fr)] for k, fr in o.items()}


if __name__ == '__main__':
    import sys
    sys.path.insert(0, sys.argv[1]); from dg import Src; from render import draw; from PIL import Image
    q = eval('(' + open(sys.argv[1] + '/q.txt', encoding='utf8').read() + ')'); n = 5; s = Image.new('RGB', (n * 400, 420 * ((len(q) + n - 1) // n))); src = {g: Src(g) for g in ('excavator', 'constructor_gun')}
    for i, p in enumerate(q): s.paste(draw(fig(p), src['constructor_gun' if i // 5 % 2 else 'excavator'], size=(400, 420), origin=(190, 370), scale=1, bg=(225, 228, 232, 255)).convert('RGB'), (i % n * 400, i // n * 420))
    s.save(sys.argv[1] + '/key.png')
