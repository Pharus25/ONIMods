"""把动作画成一排排的图，每行一个动作、每个动作 10 帧。图存在 test/out/，含原版素材，不要提交。

python sheet.py 输出名 "ladder_dig_*" "floor_ladder_1_*"     画单独设计的动作，梯子和滑杆会画上背景，红线是地面
python sheet.py 输出名 --old anim_interacts_generatormanual.working_loop
                                                              对比原版（上）和现在自动转换的样子（下）；用 --old 文件名.* 看整个文件"""
import fnmatch, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw
import dupe, kanim
from render import ORIG, Original, draw

BG, GUN, N = (225, 228, 232, 255), ('excavator', 'snapto_rgthand'), 10
RAILS = dict(ladder=Original({'ladder_paint': ('ladder', 'ladder_paint')}), pole=Original({'firepole_paint': ('firepole', 'firepole_paint')}))


class Src:
    """AI 小人自己的部件，加上原版的工具枪。"""
    def __init__(s): s.d = dupe.HandDupe(); s.o = Original({**ORIG, 'snapto_rgthand': GUN})
    def get(s, sym, f): return s.d.get(sym, f) if sym.startswith('aidupe') else s.o.get(sym, f) if sym == 'snapto_rgthand' else None


def shot(els, kind, cells, size, origin, scale, src):
    """kind 是 ladder、pole 或 None，cells 是画梯子的格子。"""
    o = Image.new('RGBA', size, BG); a = kind and kanim.load_anim('firepole' if kind == 'pole' else 'ladder')['off'][1][3]
    for x, y in cells if kind else (): o.alpha_composite(draw([dict(e, m=(*e['m'][:4], e['m'][4] + x * 200, e['m'][5] - y * 200)) for e in a if 'paint' in e['sym']], RAILS[kind], size=size, origin=origin, scale=scale))
    o.alpha_composite(draw(els, src, size=size, origin=origin, scale=scale)); return o.convert('RGB')


def designed():
    import climb, daily, jump, life, moods, motion, operate, work
    return {**motion.clips(), **daily.clips(), **work.clips(), **climb.clips(), **jump.clips(), **operate.clips(), **moods.clips(), **life.clips()}


def row(a):
    (f, k), fr, old = a; W, H = 200, 230; q = k.split('_'); src = Src(); van = Original({**ORIG, 'snapto_rgthand': GUN}); s = Image.new('RGB', (N * W, H * (2 if old else 1))); t = ImageDraw.Draw(s)
    move = len(q) == 4 and q[0] in ('floor', 'ladder', 'pole') and q[1] in ('floor', 'ladder', 'pole') and not old
    kind = 'pole' if 'pole' in k else 'ladder' if 'ladder' in k else None
    for i in range(N):
        j = round(i * (len(fr) - 1) / (N - 1)); e = fr[j]
        if old:
            m = next((x['m'] for x in e if x['sym'] == 'torso'), (0, 0, 0, 0, 0, -62)); org = (100 - m[4] * .45, 155 - (m[5] + 62) * .45)
            for r, (x, d) in enumerate(((e, van), (dupe.pose(dupe.shown(f, e), dupe.rest_of(f + '_kanim', k)), src))): s.paste(shot(x, None, (), (W, H), org, .45, d), (i * W, r * H))
        elif move:
            dx, dy = int(q[2]), int(q[3]); kind = q[1] if q[0] == 'floor' else q[0]; m = next(x['m'] for x in e if x['sym'] == 'aidupe_torso'); org = (100 - m[4] * .45, 150 - (m[5] + 62) * .45)
            s.paste(shot(e, kind if kind != 'floor' else None, [(x, y) for x in ({dx} if q[0] == 'floor' else {0, dx} if q[0] == q[1] else {0}) for y in range(-2, 3)], (W, H), org, .45, src), (i * W, 0))
            for x, y in ((0, 0), (dx * 200, -dy * 200)):
                y = org[1] + y * .45; l, r = max(0, org[0] + (x - 90) * .45), min(W, org[0] + (x + 90) * .45)
                if l < r: t.line((i * W + l, y, i * W + r, y), fill=(200, 60, 60), width=2)
        else: s.paste(shot(e, kind, [(0, y) for y in range(-1, 3)], (W, H), (100, 175), .55, src), (i * W, 0))
        t.text((i * W + 4, 2), f'{f[5:]}.{k} {j}' if i == 0 else str(j), fill=(200, 0, 0))
    return s


if __name__ == '__main__':
    out, *ps = sys.argv[1:]; os.makedirs(OUT, exist_ok=True)
    if ps[0] == '--old': J = [((f, k), v[1], True) for p in ps[1:] for f in [p.split('.')[0]] for k, v in kanim.load_anim(f).items() if fnmatch.fnmatch(k, p.split('.')[1])]
    else: J = [(k, v, False) for k, v in designed().items() if any(fnmatch.fnmatch(k[1], p) for p in ps)]
    if not J: sys.exit('没有找到这样的动作')
    if len(J) > 14: print('一共', len(J), '个，只画前 14 个'); J = J[:14]
    with ProcessPoolExecutor(6) as p: R = list(p.map(row, J))
    s = Image.new('RGB', (R[0].width, sum(r.height for r in R))); y = 0
    for r in R: s.paste(r, (0, y)); y += r.height
    s.save(os.path.join(OUT, out + '.png')); print(os.path.join(OUT, out + '.png'))
