"""检查单独设计的动作：长度和原版一致（普通待机例外，特意做长了）、挂点不缺不重、开始/循环/结束接得上。有问题会列出来，并以 1 退出。

接不上的程度用头、上身、手、尾巴、头发、裙子移动的最大距离表示（200 = 一格）。爬梯子的手本来就动得快，所以衔接处只和它自己循环里最大的一步比；操作机器的动作还和原版同一处的跳动比。"""
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools')]
import numpy as np
import climb, daily, emotes, hover, kanim, life, medic, operate, pair, play, ranch, rest, stress, swim, tube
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


I, DR = 'anim_incapacitated', 'anim_drowning'  # 医疗里前后相连的两段：前一段的最后一帧 -> 后一段的第一帧
SICK = {**{(f, a): (f, b) for f in (I, I + '_drowning') for a, b in (('incapacitate_pre', 'incapacitate_loop'), ('fall_incapacitate_pre', 'incapacitate_loop'), ('pickup', 'carry_loop'), ('place', 'incapacitate_loop'))}, (I, 'incapacitate_death'): ('anim_dead_carried', 'pickup'), ('anim_dead_carried', 'pickup'): ('anim_dead_carried', 'carry_loop'),
        (DR, 'drowning_pst'): (DR, 'resuscitate_pre'), (DR, 'resuscitate_pre'): (DR, 'resuscitate_loop'), **{(f, a): (f, b) for f in ('anim_sneeze', 'anim_sneeze_swim') for a, b in (('sneeze', 'sneeze_pst'), ('sneeze_short', 'sneeze_short_pst'))}}


def main():
    bad = []; c = designed(); van = {}; END = {**{k: daily.fig(v) for k, v in climb.END.items()}, 'swim': swim.show(swim.T0)}; joins = 0; LIFE = {operate.file_of(n) for n in life.NAMES} | {'anim_' + n for n in emotes.NAMES} | {operate.file_of(n) for m in (medic, play, stress, ranch) for n in m.NAMES}
    for (f, k), fr in c.items():
        v = van.setdefault(f, None) or van.update({f: kanim.load_anim(f.lower())}) or van[f]
        if len(fr) != (pair.LENGTH[k] if f == pair.HUGS else len(v[k][1])) and k != 'idle_default':  # 拥抱的长度跟着同伴的动作
             bad.append(f'{f}.{k} 长度 {len(fr)}，原版 {len(v[k][1])}')
        for i, e in enumerate(fr):
            n = [x['sym'] for x in e if x['sym'].startswith('snapto')]
            if len(set(n)) < len(n): bad.append(f'{f}.{k} 第 {i} 帧挂点重复 {n}'); break
            if 'snapto_pivot' not in n and any(x['sym'] == 'snapto_pivot' for x in v[k][1][i * len(v[k][1]) // len(fr)]): bad.append(f'{f}.{k} 第 {i} 帧缺 snapto_pivot'); break
        if k.endswith('_loop'):
            own = max([gap(fr[i], fr[i + 1]) for i in range(len(fr) - 1)] + [0]); lim = max(4., own * 1.2)
            go = (200, -200 * int(k.split('_')[3])) if k in ('swim_swim_1_1_loop', 'swim_swim_1_-1_loop') else (0, 0)  # 斜着游的循环里带着位移
            for name, a, b in (('首尾', fr[-1:], [moved(fr[0], *go)]), ('开始到循环', c.get((f, k[:-4] + 'pre'), [])[-1:], fr[:1]), ('循环到结束', fr[-1:], c.get((f, k[:-4] + 'pst'), [])[:1])):
                if a and b:
                    joins += 1; g = gap(a[0], b[0])
                    if f.startswith('anim_interacts') or f in LIFE: o = v[{'首尾': k, '开始到循环': k[:-4] + 'pre', '循环到结束': k}[name]][1][-1], v[k[:-4] + 'pst' if name == '循环到结束' else k][1][0]; lim = max(4., own * 1.2, jump(*o) * 1.15 + 4)  # 机器的动作要跟着原版走，原版自己就跳的地方也允许跳
                    if g > lim: bad.append(f'{f}.{k} {name}差 {g:.1f}（循环里最大一步 {own:.1f}）')
        q = k.split('_')
        if '_trans_' in k:
            joins += 1; a, b = k.split('_trans_'); st = {**{s: c[swim.F, f'swim_swim_{w}_loop'][0] for s, w in (('horizontal', '1_0'), ('up', '0_1'), ('down', '0_-1'), ('up_diagonal', '1_1'), ('down_diagonal', '1_-1'))}, 'treading': c[swim.F, 'treading_loop'][0], 'shallow': c[swim.F, 'shallow_swim_1_0_loop'][0]}
            g = max(gap(st[a], fr[0]), gap(fr[-1], st[swim.WAY[b]]))
            if g > 1.5: bad.append(f'{f}.{k} 和前后的游法差 {g:.1f}')
        if q[0] == 'tube' and len(q) >= 4 and q[-1] != 'loop' and q[1] != 'idle':
            joins += 1; way = q[-1] if q[-1] in 'xy' else 'y' if q[2] == '0' or q[2][0] == '-' or int(q[3]) > 0 else 'x'; loop = c[tube.F, 'tube_tube_1_0_loop' if way == 'x' else 'tube_tube_0_1_loop' if int(q[3]) > 0 else 'tube_tube_0_-1_loop']
            g = gap(loop[0], fr[0]); g = max(g, gap(fr[-1], moved(END[q[1]], 200 * int(q[2]), -200 * int(q[3])))) if q[1] in END else g
            if g > 1.5: bad.append(f'{f}.{k} 和管子里、出来后的姿势差 {g:.1f}')
        if f[5:] in emotes.NAMES and not k.startswith(('death_', 'dead_', 'entombed_', 'ladder_')) and not k.endswith('_loop') and k != 'idle':
            home = END['swim' if f.endswith('_swim') else 'floor']; joins += 1; g = max(0. if k.endswith('_pst') else gap(home, fr[0]), 0. if k.endswith('_pre') else gap(fr[-1], home))
            if g > 1.5: bad.append(f'{f}.{k} 和站着（踩水）的姿势差 {g:.1f}')
        if f in (pair.HIGH, pair.FIST, pair.HUGS) and not k.endswith('_loop'):
            joins += 1; g = max(gap(END['floor'], fr[0]) if not k.endswith('_pst') else 0., gap(fr[-1], END['floor']) if not k.endswith('_pre') else 0.)
            if g > 1.5: bad.append(f'{f}.{k} 和站着的姿势差 {g:.1f}')
        if f == emotes.D and k == 'death_suffocation': joins += 1; g = gap(fr[-1], c[f, 'dead_on_back'][0]); g > 1.5 and bad.append(f'{f}.{k} 和躺倒的姿势差 {g:.1f}')
        if (f, k) in SICK:
            joins += 1; g = gap(fr[-1], c[SICK[f, k]][0]); lim = 1.5 if k != 'pickup' else jump(v[k][1][-1], v['carry_loop'][1][0]) * 1.15 + 4  # 抬起来的最后一帧，原版还在往上升
            if g > lim: bad.append(f'{f}.{k} 接到 {SICK[f, k][1]} 差 {g:.1f}')
        if f in ('anim_vomit', 'anim_vomit_positive', 'anim_sneeze', 'anim_sneeze_swim', 'anim_slimelungcough', 'anim_slimelungcough_swim', 'anim_irritated_eyes', 'anim_irritated_eyes_swim', 'anim_warmup'):
            home = END['swim' if f.endswith('_swim') else 'floor']; joins += 1; g = max(gap(home, fr[0]) if k.endswith('_pre') or not k.endswith(('_pst', '_loop')) else 0., gap(fr[-1], home) if k.endswith('_pst') or k.startswith(('react', 'irritated')) else 0.)
            if g > 1.5: bad.append(f'{f}.{k} 和站着（踩水）的姿势差 {g:.1f}')
        if len(q) == 4 and q[0] in END and q[1] in END and q[0] + q[1] != 'floorfloor' and k not in ('floor_swim_1_0', 'swim_floor_1_0', 'floor_swim_0_1', 'swim_floor_0_1'):  # 这四段在同一格里、或者接的是往前游
            dy = 200 if k == 'ladder_swim_0_1' else -200 * int(q[3])  # 这段的名字写反了，原版其实是往下跳进水里
            joins += 1; g = max(gap(END[q[0]], fr[0]), gap(fr[-1], moved(END[q[1]], 200 * int(q[2]), dy)))
            if g > 1.5: bad.append(f'{f}.{k} 和停住的姿势差 {g:.1f}')
    for m in (play, stress, ranch, rest):  # 按脚本里写的衔接表查：站着、循环、前后相连的两段
        for n in m.NAMES:
            f = operate.file_of(n); names = [k for g, k in c if g == f]; v = van[f]; home = END['swim' if n.endswith('_swim') else 'floor']
            for k, ab in {**play.loop_links(names), **(play.tunnel_links(names) if n.startswith('windtunnel') else m.LINKS.get(n) or {})}.items():
                if not ab or k not in names or (ab == play.CYC and k.endswith('_loop')): continue
                fr = c[f, k]; own = max([gap(fr[i], fr[i + 1]) for i in range(len(fr) - 1)] + [0])
                for i, t in enumerate(ab):
                    if t == 'own': continue
                    t2 = (k, -1 if i == 0 else 0) if t == 'cyc' else t if isinstance(t, tuple) else (t, -1 if i == 0 else 0); joins += 1; e = fr[0 if i == 0 else -1]
                    if t == 'stand': g, lim = gap(home, e), 1.5
                    else: g = gap(c[f, t2[0]][t2[1]], e); lim = max(4., own * 1.2, jump(v[t2[0]][1][t2[1]], v[k][1][0 if i == 0 else -1]) * 1.15 + 4)
                    if g > lim: bad.append(f'{f}.{k} {"开头接" if i == 0 else "结尾接"} {t} 差 {g:.1f}（允许 {lim:.1f}）')
    L = 'working_loop'; SL, SP, SK, D = 'anim_sleep_ladder', 'anim_sleep_pole', 'anim_slip', emotes.D  # rest.py 里从头摆的：(文件, 动作, 开头接哪一帧, 结尾接哪一帧)
    for f, k, a, b in [*[x for f, h in ((SL, 'ladder'), (SP, 'pole')) for x in ((f, 'working_pre', END[h], c[f, L][0]), (f, 'working_pst', c[f, L][0], END[h]), (f, 'interrupt', c[f, L][0], c[f, L][0]))],
                       (D, 'ladder_breathe_pre', END['ladder'], c[D, 'ladder_breathe_loop'][0]), (D, 'ladder_breathe_pst', c[D, 'ladder_breathe_loop'][0], END['ladder']), (SK, 'slip_pre', END['floor'], None), (SK, 'slip_pst', c[SK, 'slip_loop'][0], END['floor'])]:
        joins += 1; g = max(gap(a, c[f, k][0]), gap(c[f, k][-1], b) if b else 0.)
        if g > 1.5: bad.append(f'{f}.{k} 和前后的姿势差 {g:.1f}')
    H, G, go = hover.F, hover.D, {w: c[hover.F, f'hover_hover_{w}_loop'][0] for w in hover.AIR}; still = daily.fig(hover.IDLE)  # 喷气飞行：(文件, 动作, 开头, 结尾)
    for f, k, a, b in [(H, 'floor_hover_0_1', END['floor'], moved(still, 0, -200)), (H, 'floor_hover_1_0', END['floor'], moved(go['1_0'], 200, 0)), (H, 'hover_floor_0_-1', still, moved(END['floor'], 0, 200)), (H, 'hover_floor_1_0', still, moved(END['floor'], 200, 0)),
                       *((H, f'hover_hover_{w}_pst', go[w], still) for w in go), *((G, k, still if k.endswith('_pre') else None, still if k.endswith('_pst') else None) for g, k in c if g == G and not k.endswith('_loop'))]:
        joins += 1; g = max(gap(a, c[f, k][0]) if a else 0., gap(c[f, k][-1], b) if b else 0.)
        if g > 4: bad.append(f'{f}.{k} 和前后的姿势差 {g:.1f}')
    print(len(c), '个动作，', sum(map(len, c.values())), '帧，', joins, '处衔接，', len(bad), '个问题'); print('\n'.join(bad)); sys.exit(bool(bad))


if __name__ == '__main__': main()
