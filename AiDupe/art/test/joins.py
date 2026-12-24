"""检查单独设计的动作：长度和原版一致（普通待机例外，特意做长了）、挂点不缺不重、开始/循环/结束接得上。有问题会列出来，并以 1 退出。

接不上的程度用头、上身、手、尾巴、头发、裙子移动的最大距离表示（200 = 一格）。爬梯子的手本来就动得快，所以衔接处只和它自己循环里最大的一步比；操作机器的动作还和原版同一处的跳动比。"""
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools')]
import numpy as np
import climb, daily, kanim, life, operate
from sheet import designed

PARTS = ('aidupe_head', 'aidupe_torso', 'aidupe_hand', 'aidupe_tail', 'aidupe_hair', 'aidupe_skirt')


def pos(e):
    o = {}
    for x in e:
        if x['sym'] in PARTS: o.setdefault(x['sym'], []).append(np.array(x['m'][4:]))
    return o


def gap(a, b): a, b = pos(a), pos(b); return max((min(np.hypot(*(p - q)) for q in b[s]) for s in a if s in b for p in a[s]), default=0.)
def moved(e, x, y): return [dict(q, m=(*q['m'][:4], q['m'][4] + x, q['m'][5] + y)) for q in e]


def jump(a, b):
    """原版这两帧之间头、身体、手移动的最大距离。"""
    q = lambda e, s: [np.array(x['m'][4:]) for x in e if x['sym'] == s]
    return max((min(np.hypot(*(p - r)) for r in q(b, s)) for s in ('snapto_headshape', 'torso', 'hand_paint') if q(b, s) for p in q(a, s)), default=0.)


bad = []; c = designed(); van = {}; END = {k: daily.fig(v) for k, v in climb.END.items()}; joins = 0; LIFE = {operate.file_of(n) for n in life.NAMES}
for (f, k), fr in c.items():
    v = van.setdefault(f, None) or van.update({f: kanim.load_anim(f.lower())}) or van[f]
    if len(fr) != len(v[k][1]) and k != 'idle_default': bad.append(f'{f}.{k} 长度 {len(fr)}，原版 {len(v[k][1])}')
    for i, e in enumerate(fr):
        n = [x['sym'] for x in e if x['sym'].startswith('snapto')]
        if len(set(n)) < len(n): bad.append(f'{f}.{k} 第 {i} 帧挂点重复 {n}'); break
        if 'snapto_pivot' not in n and any(x['sym'] == 'snapto_pivot' for x in v[k][1][i * len(v[k][1]) // len(fr)]): bad.append(f'{f}.{k} 第 {i} 帧缺 snapto_pivot'); break
    if k.endswith('_loop'):
        own = max([gap(fr[i], fr[i + 1]) for i in range(len(fr) - 1)] + [0]); lim = max(4., own * 1.2)
        for name, a, b in (('首尾', fr[-1:], fr[:1]), ('开始到循环', c.get((f, k[:-4] + 'pre'), [])[-1:], fr[:1]), ('循环到结束', fr[-1:], c.get((f, k[:-4] + 'pst'), [])[:1])):
            if a and b:
                joins += 1; g = gap(a[0], b[0])
                if f.startswith('anim_interacts') or f in LIFE: o = v[{'首尾': k, '开始到循环': k[:-4] + 'pre', '循环到结束': k}[name]][1][-1], v[k[:-4] + 'pst' if name == '循环到结束' else k][1][0]; lim = max(4., own * 1.2, jump(*o) * 1.15 + 4)  # 机器的动作要跟着原版走，原版自己就跳的地方也允许跳
                if g > lim: bad.append(f'{f}.{k} {name}差 {g:.1f}（循环里最大一步 {own:.1f}）')
    q = k.split('_')
    if len(q) == 4 and q[0] in END and q[1] in END and q[0] + q[1] != 'floorfloor':
        joins += 1; g = max(gap(END[q[0]], fr[0]), gap(fr[-1], moved(END[q[1]], 200 * int(q[2]), -200 * int(q[3]))))
        if g > 1.5: bad.append(f'{f}.{k} 和停住的姿势差 {g:.1f}')
print(len(c), '个动作，', sum(map(len, c.values())), '帧，', joins, '处衔接，', len(bad), '个问题'); print('\n'.join(bad)); sys.exit(bool(bad))
