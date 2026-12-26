"""沸水器的动作。每一帧的部件从前往后排，矩阵是 (a, b, c, d, x, y)。动作名和 Boiler.cs 里播放的一致。"""
import numpy as np
from design import CX, DIAL, GLASS, LEVELS, LID, SPOUT

RATE, LOOP, RAMP = 30, 60, 12
TARGET = (CX, GLASS[3])  # 水位表的挂点


def el(sym, frame=0, x=0., y=0., s=1., rot=0., a=1., sy=None):
    t = np.radians(rot); c, d = np.cos(t), np.sin(t); sy = s if sy is None else sy
    return dict(sym=sym, frame=frame, a=max(0., min(1., a)), m=(c * s, d * s, -d * sy, c * sy, x, y))


def fade(u, i=.2, o=.45): return min(1, u / i, (1 - u) / o)


def frame(heat=0., on=True, t=None):
    """heat 是炉子的热度，t 是循环里的第几帧；t 为空时没有气泡和蒸汽。"""
    fx = []; w = 0 if t is None else 2 * np.pi * t / LOOP
    if t is not None:
        for j in range(5):  # 喷出来的蒸汽：先往下冲一点，再往外飘着上升
            u = (t / LOOP + j / 5) % 1
            fx.append(el('puff', j % 3, SPOUT[0] + 4 + 26 * u ** .8, SPOUT[1] + 12 * np.sin(np.pi * min(1, u * 1.9)) - 108 * u ** 1.7, .32 + .72 * u ** .7, 30 * (j % 2 * 2 - 1) * u, .92 * fade(u, .1, .55)))
        fx.sort(key=lambda e: -e['m'][5])
    hop = 0 if t is None else 5 * max(0, np.sin(w * 4)) * (.55 + .45 * np.sin(w)); tilt = 0 if t is None else 5 * np.sin(w * 4 + .6) * (.55 + .45 * np.sin(w))
    ang = -118 + 178 * heat + (0 if t is None else 6 * np.sin(w * 3) + 3 * np.sin(w * 7)); out = [*fx, el('lid', 0, LID[0], LID[1] - hop, 1, tilt)]
    if on: out += [el('lamp_bloom', a=.85), el('lamp')]
    if heat: k = heat * (1 if t is None else .88 + .12 * np.sin(w * 2)); out += [el('fire_bloom', a=k), el('fire', a=heat)]
    out += [el('needle', 0, *DIAL, 1, ang), el('glass')]
    if t is not None:
        for j, (x, n, s) in enumerate(((-16, 2, .8), (-6, 1, 1.1), (5, 2, .65), (13, 1, .9), (0, 2, .5), (-11, 1, .6))):  # 水里的气泡，升到最低水位附近就破
            u = (t / LOOP * n + j * .37) % 1; out.append(el('bubble', 0, CX + x + 2.5 * np.sin(u * 9 + j), GLASS[3] - 12 - 44 * u, s * (.6 + .5 * u), 0, fade(u, .12, .12)))
        for j in range(3):  # 水面上的热气
            u = (t / LOOP + j / 3) % 1; out.append(el('mist', 0, CX + (-9, 8, -1)[j], GLASS[3] - 70 - 88 * u, .7 + .3 * u, 0, .8 * fade(u, .3, .45)))
    return out + [el('meter_target', 0, *TARGET), el('body')]


def clips():
    level = [[el('glass_back')]] + [[el('water', k), el('glass_back')] for k in range(LEVELS)]
    for f in level:  # 水位表以挂点为原点
        for e in f: e['m'] = (*e['m'][:4], -TARGET[0], -TARGET[1])
    warm = [frame((i / (RAMP - 1)) ** 1.4) for i in range(RAMP)]
    return {'off': [frame(on=False)] * 3, 'on': [frame()] * 3, 'working_pre': warm, 'working_loop': [frame(1, t=t) for t in range(LOOP)], 'working_pst': warm[::-1], 'meter': level, 'place': [[el('place')]] * 4, 'ui': [[el('ui')]] * 2}
