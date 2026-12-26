"""单独设计的动作：穿喷气服飞行，和飞着用工具枪。只有喷气服用得到，所以预览时都穿着喷气服。

往哪边飞，身体就朝哪边，头抬起来看着前面，头发和尾巴拖在后面。原版的喷气火焰跟着 snapto_neck 走，jets() 把它放到她背包的喷口上。"""
import functools
import dupe
import work
from operate import trace
from swim import *
from tube import trail

F, D = 'anim_loco_hover', 'anim_construction_jetsuit'
HANG = dict(x=-10., y=-42., gnd=0, a1=14., a2=-14., f1=1, f2=2, l1=8., l2=-6., tl=2., hl=1.02, skh=-.02)  # 停在空中：脚离地，腿放松
IDLE = P(STAND, lean=2., hr=-1., nx=-74., ny=-112., nl=30., nu=50., fx=78., fy=-96., fl=30., fu=45.3, nf=2, ff=2, er=4., el=-4., **HANG)
FLY = P(STAND, gnd=0, f1=3, f2=3, nf=2, ff=2, nx=-96., ny=-114., nl=34., nu=50., nb=1., fx=102., fy=-104., fl=34., fu=48., fb=-1., a1=10., a2=-6., l1=4., skw=-.1, skh=.08, er=-22., el=22., ah=-24., ts=.95)
AIR = {  # 每个方向：位置、朝向、抬头，和手。两手像小飞机的翅膀一样张着
    '1_0': P(FLY, x=-46., y=-72., rot=70., hr=-36., hx=6., hy=-4., mo=1),
    '1_1': P(FLY, x=-4., y=-46., rot=40., hr=-20., hx=3., hy=-2., mo=1),
    '0_1': P(FLY, x=-6., y=-50., rot=2., hr=-6., hy=-2., nx=-82., ny=-88., fx=88., fy=-78., nf=3, ff=3, mo=1),
    '1_-1': P(FLY, x=-46., y=-62., rot=122., hr=-40., hx=8., hy=-4., mo=0),
    '0_-1': P(IDLE, x=-4., y=-40., lean=0., hr=5., hy=3., nx=-98., ny=-138., nl=34., fx=104., fy=-128., fl=34., a1=10., a2=-14., f1=1, f2=1, l1=10., hl=.8, skh=-.06, skw=.08, tl=18., er=16., el=-16., ah=10.)}
NOZZLE, FLAME = (0., -36.), (-12.5, 0.)  # 喷口在背包上的位置、原版两团火焰的正中间
SPREAD, LONG = .47, .8  # 她的两个喷口比原版的近，火焰跟着变窄，但不缩短太多，不然全被裙子挡住


def fly(way, k, n):
    """朝一个方向飞的循环。"""
    w = TAU * k / n; p = AIR[way]; b = S(w)
    if way == '0_-1':  # 慢慢降下来：张着手保持平衡，低头看脚下，左右轻轻晃
        return add(p, x=5 * b, rot=2.6 * S(w - .4), y=2.5 * S(2 * w), nx=-4 * S(w - .8), ny=9 * S(w - .8), fx=-4 * S(w - .8), fy=-9 * S(w - .8), hr=-2 * S(w - .8), a1=7 * S(w - 1), a2=7 * S(w - 1), tl=9 * S(w - 1.3), ha=3 * S(w - 1.2), er=5 * S(2 * w), el=-5 * S(2 * w), ah=5 * S(2 * w - 1))
    r = np.radians(p['rot']); p = add(p, x=3 * b * np.sin(r), y=-3 * b * np.cos(r), sq=.012 * S(w - .5), hr=1.6 * S(w - .6), a1=5 * S(w), a2=5 * S(w - .9), er=5 * S(w * 2), el=-5 * S(w * 2), ah=6 * S(w * 2 - .6), ny=5 * S(w * 2), fy=-5 * S(w * 2), hs=.05 * S(w * 2), hl=.03 * S(w - .8), skw=.03 * S(w * 2))
    return trail(p, 7 * S(w - .7))


def float_(k, n):
    """停在空中：一起一伏，腿和尾巴慢半拍。"""
    w = TAU * k / n; return add(IDLE, y=-4 * S(w), sq=.01 * S(w - .6), nx=-3 * S(w - .5), ny=5 * S(w - .5), fx=3 * S(w - .5), fy=5 * S(w - .5), hr=.8 * S(w - .5), a1=4 * S(w - .8), a2=-4 * S(w - .8), tl=8 * S(w - 1), er=3 * S(w - .6), el=-3 * S(w - .6), ah=5 * S(w - .9), skh=.02 * S(w - .6), ha=1.5 * S(w - 1))


def shift(p, x, y): return P(p, x=p['x'] + x, y=p['y'] + y)


def route(fs, a, b, d, ps):
    """身体走的路线照原版（火焰、地面都对得上），两头对齐到 a 和 b。"""
    c = torso_(fs); n = len(ps); end = (b['x'] + d[0], b['y'] + d[1]); o = []
    for k, p in enumerate(ps): u = ease(0, n - 1, k); o.append(P(p, x=a['x'] + c[k][0] - c[0][0] + (end[0] - a['x'] - c[-1][0] + c[0][0]) * u, y=a['y'] + c[k][1] - c[0][1] + (end[1] - a['y'] - c[-1][1] + c[0][1]) * u))
    return o


def torso_(fs): return [next(e['m'][4:] for e in f if e['sym'] == 'torso') for f in fs]


CROUCH = dict(sq=.13, lean=10., hr=3., hy=6., nx=-84., ny=-112., nl=34., nu=48., fx=34., fy=-92., fl=34., er=-14., el=14., ah=-14., skw=.08, skh=-.05, tl=-8.)
OPEN = dict(f1=1, f2=1, nf=2, ff=2)


def takeoff(n, goal, far=None):
    """起飞：蹲下蓄力，喷口一推，整个人被提起来，手忙脚乱一下再稳住（往旁边飞时直接冲出去）。"""
    m = n - 1; c = round(m * .24); u = c + 3; soft = {k: goal[k] for k in SOFT(goal) if k not in 'xy'}; keys = [(c, CROUCH), (c, dict(f1=1, f2=1, nf=2, ff=2)), (c + 1, dict(ey=4, mo=4)), (u, dict(gnd=0, ey=STAR, mo=6)), (u + 1, dict(sq=-.08, lean=2., hr=-7., hy=-3., nx=-86., ny=-150., nl=38., fx=100., fy=-140., fl=38., a1=20., a2=-16., er=18., el=-18., ah=16., skw=.1, skh=.1, tl=-40., hl=1.1))]
    if far is None: keys += [(round(m * .62), dict(sq=.03, hr=3., a1=30., a2=-28., nx=-96., ny=-170., fx=112., fy=-112., tl=-14., rot=-4., hl=.86)), (round(m * .8), dict(rot=3., nx=-88., ny=-110., fx=100., fy=-150., a1=2., a2=-4.)), (round(m * .7), dict(ey=0, mo=1))]
    else: keys += [(round(m * .5), dict(hold='hr lean nx ny fx fy')), (m - 2, dict(ey=0, mo=1, f1=goal['f1'], f2=goal['f2'], nf=goal['nf'], ff=goal['ff']))]
    return tracked(n, keys + [(m, soft), (m, {k: goal[k] for k in DISCRETE if k in goal and k != 'flr'})], STAND)


def touchdown(n, drop, side=False):
    """落地：收着腿往下降，脚尖先碰地，蹲一下、站直。"""
    m = n - 1; land = round(m * (.62 if side else .68)); keys = [(round(land * .55), dict(hr=6., hy=3., nx=-92., ny=-150., nl=36., fx=104., fy=-146., fl=36., a1=22., a2=-8., l1=12., er=16., el=-16., ah=12., hl=.82, skh=-.04, skw=.08, tl=12.)), (round(land * .5), dict(mo=8)),
            (land, dict(sq=0., a1=6., a2=-8., l1=0., l2=0.)), (land, dict(gnd=1, f1=1, f2=1, nf=1, ff=1, flr=drop, ey=2, mo=0)), (land + 2, dict(sq=.13, lean=7., hr=6., hy=7., nx=-62., ny=-96., nl=32., nu=50., fx=70., fy=-86., fl=32., fu=46., er=-16., el=16., ah=-16., skw=.1, skh=-.06, hl=1.04, tl=-10.)), (land + 3, dict(ey=5, mo=1)), (m - 2, dict(sq=-.02, lean=-1., hr=-2., hy=-1., er=5., el=-5., ah=8.))]
    return tracked(n, keys + [(m, {k: v for k, v in SOFT(STAND).items() if k not in 'xy'}), (m, {k: STAND[k] for k in DISCRETE if k != 'flr'})], IDLE)


def halt(way, n):
    """停下来：往后一仰刹住，再晃回停在空中的样子。"""
    m = n - 1; a = fly(way, 0, 14); s = round(m * .5); keys = [(s, dict(sq=.05, lean=0., rot=-8. if way != '0_-1' else 3., hr=6., hx=0., hy=4., nx=-90., ny=-134., nl=34., fx=104., fy=-132., fl=36., fu=46., fb=-1., a1=-22. if way != '0_-1' else 26., a2=-34. if way != '0_-1' else -24., l1=4., er=12., el=-12., ah=20., skw=.06, tl=-6., ha=-8., hl=1., hs=0.)), (round(m * .3), {**OPEN, 'mo': 8, 'ey': 0}), (m, dict(mo=0))]
    return tracked(n, keys + [(m, {k: v for k, v in SOFT(IDLE).items() if k not in 'xy'}), (m, {k: IDLE[k] for k in DISCRETE})], a)


def jets(e):
    """让原版的火焰正好从背包的喷口喷出来。"""
    T = next(x['m'] for x in e if x['sym'] == 'aidupe_torso'); m = mul(T, (SPREAD, 0, 0, LONG, NOZZLE[0] - FLAME[0] * SPREAD, NOZZLE[1])); return [dict(x, m=m) if x['sym'] == 'snapto_neck' else x for x in e]


def poses():
    """{(文件, 动作名): [每帧参数]}"""
    o = {}; T = lambda p: fly(p, 0, 10)
    for nm, (_, fs) in kanim.load_anim(F).items():
        n = len(fs); q = nm.split('_'); way = '_'.join(q[2:4])
        if nm == 'hover_idle': r = [float_(k, n) for k in range(n)]
        elif nm.endswith('_loop'): r = [fly(way, k, n) for k in range(n)]
        elif nm.endswith('_pst'): r = route(fs, T(way), IDLE, (0, 0), halt(way, n))
        elif nm == 'floor_hover_0_1': r = route(fs, STAND, IDLE, (0, -200), takeoff(n, IDLE))
        elif nm == 'floor_hover_1_0': r = route(fs, STAND, T('1_0'), (200, 0), takeoff(n, T('1_0'), True))
        elif nm == 'hover_floor_0_-1': r = route(fs, IDLE, STAND, (0, 200), touchdown(n, 200))
        else: r = route(fs, IDLE, STAND, (200, 0), touchdown(n, 0, True))
        o[F, nm] = r
    for nm, (_, fs) in kanim.load_anim(D).items():
        n = len(fs); aim, kind = nm[len('jetpack_dig_'):].rsplit('_', 1)
        if kind == 'loop': r = [add(work.beam(k, aim, 'hover'), a1=4 * S(TAU * k / n), a2=-4 * S(TAU * k / n - .6), tl=5 * S(TAU * k / n - 1)) for k in range(n)]
        else: r = work.draw_gun(n, aim, 'hover'); r = r[::-1] if kind == 'pst' else r
        o[D, nm] = r
    return o


work.STANCE['hover'] = HANG
work.RESTS['hover'] = IDLE


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    return {k: [jets(e + [x for x in extras(k[0], k[1], i, len(ps), e) if x['sym'] not in {y['sym'] for y in e}]) for i, e in enumerate(map(show, ps))] for k, ps in poses().items()}


if __name__ == '__main__':  # python hover.py 图.png "loco_hover.*_loop"：穿着喷气服，带上原版的火焰
    import fnmatch, sys
    import suit
    from render import Original, draw
    from PIL import Image, ImageDraw
    X = 'jetsuit_thruster_fx'; fx = Original({s: (X, s) for s in ('left_fire', 'right_fire', 'thruster_bloom')}); gun = Original({'snapto_rgthand': ('excavator', 'snapto_rgthand')}); K = suit.Suited('jet'); fire = [e for e in kanim.load_anim(X)['loop'][1][20] if e['sym'] in fx.swap]
    class Both:
        def get(s, sym, f): return K.get(sym, f) if sym.startswith('aidupe') else fx.get(sym, f) if sym in fx.swap else gun.get(sym, f) if sym in gun.swap else None
    J = [(k, v) for k, v in clips().items() if any(fnmatch.fnmatch(k[0][5:] + '.' + k[1], q) for q in sys.argv[2:])]; N, W, src = 8, 250, Both(); s = Image.new('RGB', (N * W, len(J) * W))
    for y, ((f, nm), r) in enumerate(J):
        for x in range(N):
            i = round(x * (len(r) - 1) / (N - 1)); e = r[i]; T = next(z['m'] for z in e if z['sym'] == 'aidupe_torso'); m = next(z['m'] for z in e if z['sym'] == 'snapto_neck'); hx, hy = at(T, (0, -80)); c = .54
            q = draw(dupe.fit(e) + [dict(z, m=mul(m, z['m'])) for z in fire], src, size=(W, W), origin=(W / 2 - hx * c, W / 2 - hy * c), scale=c, bg=(205, 222, 238, 255)); t = ImageDraw.Draw(q); t.line((0, W / 2 - hy * c, W, W / 2 - hy * c), fill=(150, 170, 190)); t.text((3, 2), (nm + ' ' if x == 0 else '') + str(i), fill=(200, 0, 0)); s.paste(q.convert('RGB'), (x * W, y * W))
    s.save(sys.argv[1])
