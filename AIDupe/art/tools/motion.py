"""单独设计的动作：待机、走路、跑步。都从同一个站姿出发，首尾能和别的动作接上。

python motion.py 输出文件夹    画出逐帧图和动图"""
import sys
import numpy as np
import kanim
from dupe import *

S = lambda x: float(np.sin(x)); C = lambda x: float(np.cos(x)); TAU = 2 * np.pi
HIP, NECK = (0, -63), (14, -165)
SHOULDER = {'near': (-13, -152), 'far': (36, -147)}


def about(p, deg=0., dx=0., dy=0., sx=1., sy=1., shear=0.):
    """绕世界坐标 p 旋转、拉伸、倾斜，再平移。"""
    return mul((1, 0, 0, 1, p[0] + dx, p[1] + dy), mul(mul(rot(deg), (sx, 0, shear, sy, 0, 0)), (1, 0, 0, 1, -p[0], -p[1])))


def stance():
    """站姿：把原版待机第一帧换成新部件，按身体部位分组。"""
    els = [e for e in pose(kanim.load_anim('anim_idles_default')['idle_default'][1][0]) if e['sym'].startswith('aidupe')]; g = {}; n = 0
    for i, e in enumerate(els):
        s = e['sym'][7:]
        if s == 'hand': e['frame'] = 1  # 自然放松的手
        if s in ('sleeve', 'cuff', 'hand'): k = 'near' if e['m'][4] < 0 else 'far'
        elif s == 'leg': k = ('leg_near', 'leg_far')[n]; n += 1
        else: k = s + str(e['frame']) if s == 'ear' else s
        g.setdefault(k, []).append(i)
    return els, g


BASE, GROUP = stance()


def leg(x, y, th, fr, lift=0.):
    """腿：挂在 (x, y)，前后摆 th 度（正数往后），鞋底贴地或抬高 lift。"""
    m = rot(th, x, y); ex, ey = SOLE[fr]; low = max(m[1] * (ex + u) + m[3] * (ey + 14) + y for u in (-10, 20)); return fr, (*m[:5], y - low + 1 - lift)


def rig(bob=0., lean=0., squash=0., head=0., head_y=0., near=0., far=0., near2=0., far2=0., skirt=0., skirt_w=0., tail=0., tail_s=0., hair=0., hair_s=0., hair_l=1., ah=0., ear_r=0., ear_l=0., legs=None, eyes=0, mouth=0):
    """由各部位的角度和位移摆出一帧。角度单位是度，y 向下为正。"""
    out = [dict(e) for e in BASE]; body = mul(about(HIP, lean, 0, bob), about(HIP, sy=1 - squash, sx=1 + squash * .6))
    def move(k, M):
        for i in GROUP[k]: out[i]['m'] = tuple(map(float, mul(M, out[i]['m'])))
    H = mul(body, about(NECK, head, 0, head_y))
    move('torso', body); move('skirt', mul(body, about(HIP, skirt, sx=1 + skirt_w))); move('tail', mul(about(HIP, lean * .5, 0, bob), about(HIP, tail, shear=tail_s)))
    for k, u, v in (('near', near, near2), ('far', far, far2)):
        M = mul(body, about(SHOULDER[k], u)); c = [i for i in GROUP[k] if out[i]['sym'] != 'aidupe_sleeve']; move(k, M)
        el = out[next(i for i in c if out[i]['sym'] == 'aidupe_cuff')]['m'][4:]
        for i in c: out[i]['m'] = tuple(map(float, mul(about(el, v), out[i]['m'])))
    for k in ('mouth', 'eyes', 'head'): move(k, H)
    for k, p, d in (('ahoge', AH, ah), ('ear0', ER, ear_r), ('ear1', EL, ear_l)): q = mul(BASE[GROUP['head'][0]]['m'], rot(0, *p))[4:]; move(k, mul(H, about(q, d)))
    pv = mul(H, (1, 0, 0, 1, *NECK))[4:]; move('hair', mul((1, 0, 0, 1, pv[0] - NECK[0], pv[1] - NECK[1]), about(NECK, head * .4 + hair, shear=hair_s, sy=hair_l)))
    if legs:
        for k, (fr, m) in zip(('leg_near', 'leg_far'), legs): out[GROUP[k][0]].update(frame=fr, m=tuple(map(float, m)))
    out[GROUP['eyes'][0]]['frame'] = eyes; out[GROUP['mouth'][0]]['frame'] = mouth
    return out


REST = {'near': (59., 10.), 'far': (37., -1.)}


def arms(w, near, far):
    """手臂：(上臂, 前臂) 离开竖直线的角度，0 是自然垂下，正数朝身体外侧。w=0 时回到站姿。"""
    o = {}
    for k, f, (up, low) in (('near', 1, near), ('far', -1, far)):
        a, b = REST[k]; o[k] = w * f * (up - a); o[k + '2'] = w * f * (low - b) - o[k]
    return o


def pulse(t, a, b):
    """a 到 b 之间鼓起一次，两头平滑归零。"""
    return float(np.sin(np.pi * np.clip((t - a) / (b - a), 0, 1)) ** 2)


# ---------- 待机：4 秒一圈，呼吸三次、尾巴摆两次，中途抖一下耳朵、歪一下头 ----------
def idle(k, n=120):
    t = k / n; br = (1 - C(3 * TAU * t)) / 2; w = S(2 * TAU * t); late = lambda f, d: S(f * TAU * t - d) + S(d)
    tilt = pulse(t, .42, .8); flick = pulse(t, .5, .56) - .6 * pulse(t, .56, .61) + .8 * pulse(t, .61, .67)
    return rig(bob=1.6 * br, squash=.018 * br, head=-1.2 * S(TAU * t) + 4.5 * tilt, head_y=1.4 * br + 1 * tilt, near=2.6 * br, far=-2.6 * br, near2=2 * br, far2=-2 * br, skirt=.8 * w, skirt_w=.012 * br,
               tail=7 * w, tail_s=.05 * late(2, .8), hair=.5 * w, hair_s=-.03 * late(2, .6) - .03 * tilt, ah=3.5 * late(3, .9) + 6 * tilt - 9 * pulse(t, .8, .92) + 4 * pulse(t, .92, 1), ear_r=2 * br + 13 * flick, ear_l=-2 * br - 13 * flick)


# ---------- 走路：小碎步，左右轻晃，裙摆和尾巴慢半拍 ----------
def step(ph, amp, bend):
    """一条腿：ph=0 时在身下往前迈，摆动相弯膝抬脚。返回 (角度, 弯曲帧, 抬高)。"""
    th = -amp * S(ph); sw = max(0., C(ph)); return th, (2 if sw > .72 else 1 if sw > .3 else 3), bend * sw


def walk(k, n=36, w=1.):
    ph = TAU * k / n; s, c2 = S(ph), C(2 * ph); up = (1 + c2) / 2
    a1, f1, l1 = step(ph + np.pi, 25 * w, 11 * w); a2, f2, l2 = step(ph, 25 * w, 11 * w); bob = w * (3.5 - 8 * up)
    legs = (leg(-25 + 14 * w, -63 + bob, 14 * (1 - w) + 6 * w + a1, f1 if w > .35 else 0, l1), leg(19 - 5 * w, -63 + bob, -4 * (1 - w) + 6 * w + a2, f2 if w > .35 else 0, l2))
    l = S(ph - .5)  # 近侧的腿往后时近侧的手往前，前臂比上臂慢一点
    return rig(bob=bob, lean=1.5 * w + 2 * s * w, squash=.02 * (1 - 2 * up) * w, head=w * (-3.2 * s), head_y=w * 2.2 * S(2 * ph - .8), **arms(w, (22 - 17 * s, 10 - 25 * l), (13 - 17 * s, 20 - 25 * l)),
               skirt=w * 4 * S(ph - .5), skirt_w=w * .03 * S(2 * ph - .9), tail=w * (5 + 10 * S(ph - 1.1)), tail_s=w * .1 * S(ph - 1.7), hair=w * (3 + 1.5 * S(ph - .8)), hair_s=w * (-.07 + .06 * S(2 * ph - 1.2)),
               ah=w * (-8 + 8 * S(2 * ph - 1.4)), ear_r=w * 7 * S(2 * ph - 1), ear_l=-w * 7 * S(2 * ph - 1), legs=legs)


# ---------- 跑步：身体前倾，两手握拳，长发和尾巴往后飘，两脚都有离地的瞬间 ----------
def run(k, n=16, w=1.):
    ph = TAU * k / n; c, hop = C(ph), abs(S(ph)); y = w * (3 - 18 * abs(c) ** 1.5)
    def one(p, x):  # p=0 在最前，pi 在最后，回摆时抬脚
        th = -52 * C(p); sw = max(0., -S(p)); fr = 2 if sw > .5 else 1 if sw > .12 else 3; air = abs(C(p)) ** 1.5 * 13; return leg(x, -63 + y, w * (4 + th), fr if w > .35 else 0, w * (16 * sw + air * .7))
    l = C(ph - .35)  # 手肘弯着，和同侧的腿反着摆
    o = rig(bob=y, lean=8 * w, squash=w * .035 * (hop * 2 - 1), head=w * (-5 - 2.5 * C(2 * ph - .5)), head_y=w * 3 * C(2 * ph - 2.4), **arms(w, (10 + 25 * c, -34 + 30 * l), (-2 + 22 * c, 30 + 28 * l)),
               skirt=w * (3 + 3 * C(ph - .6)), skirt_w=w * (.05 * C(2 * ph - 1) - .04), tail=w * (16 + 9 * C(2 * ph - 1.6)), tail_s=w * .1 * C(2 * ph - 2.4), hair=w * (15 + 3 * C(2 * ph - 1.4)), hair_l=1 - .1 * w, hair_s=w * (-.16 + .08 * C(2 * ph - 2)),
               ah=w * (-16 + 9 * C(2 * ph - 1.8)), ear_r=w * (-8 + 9 * C(2 * ph - 1.2)), ear_l=w * (-8 - 9 * C(2 * ph - 1.2)), legs=(one(ph, -25 + 17 * w), one(ph + np.pi, 19 - 5 * w)))
    for e in o:
        if e['sym'] == 'aidupe_hand' and w > .35: e['frame'] = 0  # 握拳；刚起跑和快停下时松开
    return o


def seq(f, n, pre, pst):
    e = lambda x: x * x * (3 - 2 * x)
    return [f(k - pre, n, e((k + 1) / (pre + 1))) for k in range(pre)], [f(k, n) for k in range(n)], [f(k, n, e(1 - (k + 1) / pst)) for k in range(pst)]


def extras(file, anim, k, n, els):
    """原版这一帧里不属于身体的挂点：搬着的东西、手里的工具、头上的特效都靠它们定位。"""
    fs = VANILLA.setdefault(file, None) or VANILLA.update({file: kanim.load_anim(file.lower())}) or VANILLA[file]; fs = fs[anim][1]; have = {e['sym'] for e in els} | {'nose', 'saltshaker', 'salt_particle'}
    if file.startswith(('anim_sleep', 'anim_eat')): have.add('snapto_chest')  # 睡觉和吃饭时，没拿在手上的食物不显示
    if file.startswith('anim_construction'): have.add('snapto_rgthand')  # 工具枪的位置由动作自己定，没拿出来时不画
    o = [dict(e) for e in fs[round(k * (len(fs) - 1) / max(1, n - 1))] if e['sym'] not in BODY and e['sym'] not in have]
    for e in o:
        if e['sym'] == 'snapto_headfx': e['m'] = next(x['m'] for x in els if x['sym'] == 'aidupe_head')
    return o


VANILLA = {}


def clips():
    """{(原版文件, 动作名): 每帧元素}。走路和跑步的长度与原版一致，脚步声才对得上。"""
    o = {('anim_idles_default', 'idle_default'): [idle(k) for k in range(120)]}
    for f, file, n, a, b in ((walk, 'anim_loco_walk', 36, 6, 13), (run, 'anim_loco_new', 16, 4, 11)):
        for nm, fr in zip(('pre', 'loop', 'pst'), seq(f, n, a, b)): o[file, 'floor_floor_1_0_' + nm] = fr
    return {k: [e + extras(*k, i, len(fr), e) for i, e in enumerate(fr)] for k, fr in o.items()}


if __name__ == '__main__':
    from render import draw
    from PIL import Image, ImageDraw
    d = HandDupe(); D = sys.argv[1]; bg = (225, 228, 232, 255); c = clips()
    def im(e, s=.8): p = draw(e, d, size=(int(330 * s), int(390 * s)), origin=(int(160 * s), int(355 * s)), scale=s, bg=bg); ImageDraw.Draw(p).line((0, 355 * s, 330 * s, 355 * s), fill=(150, 156, 170)); return p.convert('RGB')
    for name, key, ks in (('idle', ('anim_idles_default', 'idle_default'), range(0, 120, 10)), ('walk', ('anim_loco_walk', 'floor_floor_1_0_loop'), range(0, 36, 3)), ('run', ('anim_loco_new', 'floor_floor_1_0_loop'), [0, 1, 2, 3, 4, 6, 8, 9, 10, 11, 12, 14])):
        sh = Image.new('RGB', (264 * 6, 312 * 2)); [sh.paste(im(c[key][k]), (i % 6 * 264, i // 6 * 312)) for i, k in enumerate(ks)]; sh.save(f'{D}/{name}.png')
