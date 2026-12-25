"""单独设计的动作：和同伴一起做的拥抱、击掌、碰拳。游戏留着这几段没用，由 Mod/AiSocial.cs 播放。

两个人站在相邻的两格，面对面（相距 200）。同伴用原版的动作：击掌、碰拳是同一个文件里的另一半（_l 站左边，_r 站右边），
拥抱用树鼠抱小人时小人的那三段（anim_react_pip 的 hug_dupe_*），因为原版的拥抱没画完、两个人还画在同一份里。
所以她的拥抱长度跟着 hug_dupe_*，和原版 anim_react_hug 不一样。同伴总在她的 +x 方向。"""
import functools
import kanim, moods
from moods import *

HIGH, FIST, HUGS, PIP = 'anim_react_highfive', 'anim_react_fistbump', 'anim_react_hug', 'anim_react_pip'
STAGES = {'working_pre': 'hug_dupe_pre', 'working_loop': 'hug_dupe_loop', 'working_pst': 'hug_dupe_pst'}  # 她的 -> 同伴的
ARM = {'aidupe_hand': 14, 'aidupe_cuff': 6, 'aidupe_sleeve': 26}  # 手臂的部件，和它们靠手那一端的位置
BACK, HALF = (20, 22), 42.  # 原版背对镜头的身体是哪几帧，身体的一半有多宽
LENGTH = {k: len(kanim.load_anim(PIP)[v][1]) for k, v in STAGES.items()}
OPEN = dict(nx=-104., ny=-176., nl=48., nu=50., nb=-.6, nf=2, fx=134., fy=-172., fl=48., fu=46., fb=.6, ff=2, fup=0)  # 张开双臂
WRAP = dict(nx=98., ny=-135., nl=46., nu=52., nb=1., nf=3, na=0., fx=112., fy=-128., fl=50., fu=50., fb=-1., ff=3, fa=0., fup=0)  # 近侧的手臂环着同伴的背；远侧的手臂绕到同伴身前，被同伴挡住，见 behind()
EMBRACE = P(S0, **WRAP, x=58., y=-2., lean=10., hr=5., hx=0., hy=3., sq=.02, ey=5, mo=8, t1=16., t2=4., h1=7., f1=2, f2=1, er=8., el=-8., tl=10., ha=13., hs=-.06, skw=-.03)


def pop(ps, *items):
    """小特效：(种类, 第几帧出现, 第几帧消失, x, y, 移动 x, 移动 y, 大小)。"""
    for k, p in enumerate(ps): p['pop'] = fxs(*[(i[0], fall_(k, 10 ** 6, *i[1:])) for i in items if i[1] <= k < i[2]])
    return ps


def high_five(n, right):
    """同伴个子高，她要跳起来才拍得到。"""
    d = int(right)  # 站右边的那个晚一点抬手，和原版一样
    up = dict(fx=78., fy=-250., fl=54., fu=58., fb=.5, ff=3, fa=0.)
    ps = play(n, [(1, dict(hold='fx fy')), (4 + d, dict(y=11., sq=.09, lean=-5., hr=-4., hy=4., air=0., fx=98., fy=-176., fl=44., fu=46., nx=-72., ny=-124., er=-10., el=10., tl=-8.)), (9, dict(hold='nx ny')),
                  (10, dict(x=6., y=-128., air=122., sq=-.05, lean=5., hr=-7., hy=-2., **{k: v for k, v in up.items() if k not in ('ff',)}, nx=-88., ny=-150., t1=26., t2=-20., h1=12., er=22., el=-22., ah=-12., tl=20., hl=.92, skh=.08, skw=.06)),
                  (13, dict(x=4., y=-118., air=112., fx=82., fy=-246., hold='nx ny lean hr')), (18, dict(x=0., y=9., air=0., sq=.08, lean=2., hr=3., hy=5., h1=0., t1=14., t2=-4., fx=84., fy=-150., nx=-66., ny=-116., er=-12., el=12., ah=8., tl=-6., hl=1.04, skh=-.05, skw=.05)),
                  (n - 1, {k: S0[k] for k in NUM})], S0)
    for k, p in enumerate(ps):
        p['ff'] = 3 if 5 <= k < 16 else 2 if 3 <= k < 18 else S0['ff']; p['nf'] = 0 if 4 <= k < 18 else S0['nf']; p['fup'] = int(5 <= k < 17)
        p['ey'], p['mo'] = (STAR, 6) if 3 <= k < 9 else (5, 6) if 9 <= k < 21 else (0, 0) if k in (0, n - 1) else (1, 1); p['f1'], p['f2'] = (2, 1) if 7 <= k < 16 else (S0['f1'], S0['f2'])
    return ps


def fist_bump(n, right):
    """碰拳，停一下，两手“砰”地张开往后一仰，再开心地晃一晃。"""
    d = 2 * int(right)
    ps = play(n, [(1, dict(hold='nx ny')), (6, dict(nx=-52., ny=-150., nl=30., nu=44., nb=-1., lean=-4., hr=-3., x=-4., sq=.03, er=6., el=-6.)), (11, dict(x=8., y=3., nx=90., ny=-136., nl=54., nu=56., nb=.5, na=0., ha=13., hs=-.06, lean=5., hr=2., hy=3., sq=.02, tl=8.)),
                  (13, dict(x=3., sq=.05, er=-7., el=7., nx=86.)), (16, dict(x=5., sq=.01, er=5., el=-5., nx=90.)), (20 + d, dict(hold='x y nx ny nl nu nb na lean hr hy sq ha hs fx fy fl fu fb')),
                  (23 + d, dict(nx=-46., ny=-104., nl=34., nu=50., fx=92., fy=-118., nb=.8)),  # 手从低处绕出去，不扫过脸
                  (26 + d, dict(x=-12., y=-10., nx=-104., ny=-194., nl=48., nu=50., nb=-.6, na=0., fx=126., fy=-190., fl=48., fu=46., fb=.6, lean=-11., hr=-7., hy=-2., sq=-.03, er=20., el=-20., ah=-14., tl=22., t1=2., t2=18., h2=14., skh=.06, skw=.06, ha=4., hs=0.)),
                  (31 + d, dict(x=-10., y=-4., hold='nx ny fx fy lean hr')), (36 + d // 2, dict(x=0., y=6., nx=-66., ny=-124., nl=26., nu=50., fx=76., fy=-120., fl=28., fu=45.3, lean=2., hr=3., hy=4., sq=.05, er=-6., el=6., ah=6., tl=-4., t1=14., t2=-4., h2=0., skh=0., skw=.02, ha=0.)),
                  (n - 1, {k: S0[k] for k in NUM})], S0)
    for k, p in enumerate(ps):
        boom = 21 + d <= k < 34 + d // 2; p['nf'] = 0 if 4 <= k < 21 + d else 2 if boom else S0['nf']; p['ff'] = 2 if boom else S0['ff']; p['f2'] = 1 if 23 + d <= k < 34 else S0['f2']
        p['ey'], p['mo'] = (0, 0) if k in (0, n - 1) else (5, 8) if 12 <= k < 20 + d else (STAR, 6) if 20 + d <= k < 32 + d // 2 else (5, 1) if k < 39 and k >= 32 + d // 2 else (1, 1); p['fup'] = 0
    return pop(ps, (NOTE, 21 + d, 40, 74, -46, 26, -30, .9), (HEART, 22 + d, 40, -52, -84, -14, -34, .8))


def behind(e, mate):
    """拥抱时同伴背对镜头，她远侧的手臂在同伴身前。她整个人画在同伴前面，所以伸到同伴身体那边的部分不画，看起来就是被挡住了。"""
    t = next(x for x in mate if x['sym'] == 'torso')
    if t['frame'] not in BACK: return e
    edge = 200 - t['m'][4] - HALF; far = lambda x: x['sym'] in ARM and x['m'][0] * x['m'][3] - x['m'][1] * x['m'][2] < 0
    return [x for x in e if not (far(x) and at(x['m'], (0, ARM[x['sym']]))[0] > edge)]


def cuddle(k, n):
    """抱着左右轻轻晃，手拍拍同伴的背，尾巴开心地摇。"""
    w = TAU * k / n * 2; return add(EMBRACE, x=2.5 * S(w), lean=2.2 * S(w), hr=2.4 * S(w - .5), y=1.2 * C(2 * w) - 1.2, sq=.012 * S(2 * w), ny=-2 * S(w), fy=2 * S(w), na=10 * pulse(k / n, .3, .42) + 10 * pulse(k / n, .44, .56), er=4 * S(w - .6), el=-4 * S(w - .6), ah=5 * S(w - .9), tl=11 * S(2 * w), ha=1.2 * S(w - .5), sk=1.5 * S(w - .4))


def hug(stage, n):
    c0 = cuddle(0, LENGTH['working_loop'])
    if stage == 'working_loop': return pop([cuddle(k, n) for k in range(n)], (HEART, 4, 34, -30, -100, -14, -46, .95), (HEART, 28, 56, 26, -112, 12, -40, .75))
    if stage == 'working_pre':  # 眼睛一亮，张开双臂蹦两下，小跑两步扑过去
        big = {k: v for k, v in OPEN.items() if k in NUM}
        ps = play(n, [(1, {}), (5, dict(y=8., sq=.07, hy=4., er=-9., el=9.)), (9, dict(y=-15., air=12., sq=-.03, lean=-3., hr=-4., er=16., el=-16., tl=14., **big)), (13, dict(y=5., air=0., sq=.05, er=-4., el=4., tl=-8.)), (17, dict(y=-12., air=10., sq=-.02, er=14., el=-14., tl=14.)),
                      (21, dict(y=7., air=0., sq=.07, lean=-5., hr=-2., er=-6., el=6., tl=-6., x=-4., hold='nx ny fx fy')), (27, dict(x=26., y=-12., air=8., sq=-.03, lean=12., hr=-6., t1=30., t2=-26., h1=10., tl=24., er=14., el=-14., ha=12., nx=-78., ny=-124., nl=34., fx=138., fy=-168., hold='nu nb na fl fu fb fa')), (30, dict(nx=30., ny=-82., nl=36., nb=1.)),
                      (32, dict(x=62., y=4., air=0., sq=.07, lean=11., hr=6., hx=0., hy=6., t1=20., t2=2., h1=9., **{k: v for k, v in WRAP.items() if k in NUM}, er=-6., el=6., ah=9., tl=2., ha=15., hs=-.06)), (n - 1, {k: c0[k] for k in NUM})], S0)
        for k, p in enumerate(ps):
            p['nf'], p['ff'] = (S0['nf'], S0['ff']) if k < 5 else (2, 2) if k < 29 else (3, 3); p['fup'] = 0; p['ey'], p['mo'] = (0, 0) if k == 0 else (STAR, 6) if 3 <= k < 28 else (5, 6) if 28 <= k < 32 else (5, 8) if k >= 32 else (1, 1)
            p['f1'], p['f2'] = (2, 3) if 23 <= k < 29 else (2, 1) if k >= 29 else (1, 1) if 7 <= k < 19 else (S0['f1'], S0['f2'])
        return pop(ps, (HEART, 5, 28, -56, -92, -12, -40, .9), (HEART, 9, 31, 66, -96, 12, -38, .75))
    ps = play(n, [(3, dict(sq=.05, hy=6., x=61.)), (11, dict(x=18., y=-7., lean=-2., hr=-2., hy=0., sq=-.01, nx=6., ny=-128., nl=36., nu=40., nb=1., na=0., fx=40., fy=-126., fl=36., fu=40., fb=-1., fa=0., t1=-16., t2=20., h1=0., h2=9., er=8., el=-8., tl=8.)),
                  (17, {**{k: v for k, v in CLASP.items() if k in NUM}, 'na': 0., 'fa': 0., 'x': 0., 'y': 3., 'sq': .03, 'lean': 1., 'hr': 6., 'hy': 4., 't1': 14., 't2': -4., 'h2': 0., 'er': -4., 'el': 4., 'tl': -6.}), (23, dict(hr=-4., y=-2., sq=0., er=9., el=-9., tl=9.)), (28, dict(hr=4., y=1., er=0., el=0., tl=-6., hold='nx ny fx fy')),
                  (n - 1, {k: S0[k] for k in NUM})], c0)
    for k, p in enumerate(ps):
        p['nf'], p['ff'] = (3, 3) if k < 6 else (1, 1); p['fup'] = int(6 <= k < 31); p['ey'], p['mo'] = (5, 8) if k < 7 else (STAR, 1) if k < 15 else (5, 1) if k < 30 else (1, 1) if k < n - 1 else (0, 0); p['f1'], p['f2'] = (2, 1) if k < 5 else (1, 2) if k < 14 else (S0['f1'], S0['f2'])
    return pop(ps, (HEART, 13, 35, 34, -104, 8, -40, .85))


def poses():
    o = {(f, 'react_' + s): g(len(kanim.load_anim(f)['react_' + s][1]), s == 'r') for f, g in ((HIGH, high_five), (FIST, fist_bump)) for s in 'lr'}
    return {**o, **{(HUGS, k): hug(k, n) for k, n in LENGTH.items()}}


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    o = {}
    for (f, a), ps in poses().items():
        g, b = (PIP, STAGES[a]) if f == HUGS else (f, a); r = []  # 原版的拥抱里有两套挂点，所以挂点照树鼠那一份
        for i, p in enumerate(ps):
            e = behind(body(p), kanim.load_anim(PIP)[STAGES[a]][1][i]) if f == HUGS else body(p); e += [x for x in extras(g, b, i, len(ps), e) if x['sym'] != 'hit_fx' and not any(x['sym'] == y['sym'] for y in e)]; r.append(e)
        o[f, a] = r
    return o


if __name__ == '__main__':  # python pair.py 图.png [动作名]：和原版同伴画在一起，同伴在左边
    import sys
    import dupe
    from render import ORIG, Original, draw
    from PIL import Image, ImageDraw
    C, K, van, bg = clips(), dupe.HandDupe(), Original(ORIG), (225, 228, 232, 255); N, W, H, s = 10, 236, 236, .5
    J = [k for k in C if len(sys.argv) < 3 or sys.argv[2] in '.'.join(k)]; sh = Image.new('RGB', (N * W, len(J) * H))
    for y, (f, a) in enumerate(J):
        mate = kanim.load_anim(PIP)[STAGES[a]][1] if f == HUGS else kanim.load_anim(f)['react_' + ('l' if a.endswith('r') else 'r')][1]
        for x in range(N):
            i = round(x * (len(C[f, a]) - 1) / (N - 1)); im = draw(mate[i], van, size=(W, H), origin=(W / 2 - 100 * s, H - 14), scale=s, bg=bg)
            im.alpha_composite(draw([dict(e, m=(-e['m'][0], e['m'][1], -e['m'][2], e['m'][3], -e['m'][4], e['m'][5])) for e in C[f, a][i] if e['sym'].startswith('aidupe')], K, size=(W, H), origin=(W / 2 + 100 * s, H - 14), scale=s))
            ImageDraw.Draw(im).text((3, 3), f'{f[11:]} {a} {i}', fill=(200, 0, 0)); sh.paste(im.convert('RGB'), (x * W, y * H))
    sh.save(sys.argv[1])
