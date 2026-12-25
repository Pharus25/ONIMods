"""把操作机器的动作和机器画在一起，看手有没有碰到机器。图存在 test/out/，含原版素材，不要提交。

python stage.py 输出名 generatormanual            上面一行是原版，下面一行是单独设计的；没设计的画自动转换的样子
python stage.py 输出名 --old cookstation compost  只画原版
python stage.py 输出名 --new "smelter.working_*"   只画新的
另外可以加 --n 12（每行几帧）、--s .5（大小）、--from 10 --to 40（只看这几帧）
python stage.py 输出名 --gif cookstation icefan ...  几台机器一起动的动图"""
import fnmatch, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'tools')]
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw
import dupe, kanim
from render import ORIG, Original, draw

file_of = lambda name: name if name.startswith('anim_') else 'anim_interacts_' + name

# 动作文件 -> 机器自己的动画；没写的同名，None 是游戏文件里没有
MACHINE = {'algae_terarrium': 'algaefarm', 'bottle_emptier': 'bottle_emptier_liquid_conduit', 'bottler': 'liquid_bottler', 'chemistrylab': 'chemistry_lab', 'cookstation_gourtmet': 'cookstation_gourmet', 'dumpable': None, 'icefan': 'fanice', 'liquidfan': 'fanliquid', 'musher': 'microbemusher',
           'washbasin': 'wash_basin', 'ore_scrubber': 'orescrubber', 'research2': 'research_center2', 'neuralvacillator': 'vacillator_charge', 'hqbase_skill_upgrade': 'hqbase', 'research_unlock': None, 'anim_mop_dirtywater': None, 'anim_skills_upgrade': None, 'anim_hat': None,
           'oil_cap': 'geyser_oil_cap', 'plywoodpress': None, 'suit_fabricator': 'suit_maker', 'suitrecharger': None,
           'med_cot_doctor': 'medical_cot', 'med_cot_sick': 'medical_cot', 'anim_healing_bed': 'medical_cot', 'medical_bed': 'bed_medical', 'medical_bed_doctor': 'bed_medical', 'treatment_chair_doctor': 'treatment_chair', 'treatment_chair_sick': 'treatment_chair',
           'arcade_cabinet_playerone': 'arcade_cabinet', 'arcade_cabinet_playertwo': 'arcade_cabinet', 'mechanical_surfboard2': 'mechanical_surfboard', 'mechanical_surfboard3': 'mechanical_surfboard', 'phonobox_danceone': None, 'phonobox_dancetwo': None, 'phonobox_dancethree': None,
           'windtunnel_left': 'wind_tunnel', 'windtunnel_center': 'wind_tunnel', 'windtunnel_right': 'wind_tunnel', 'balloon_artist': None, 'balloon_receiver': None, 'shearingstation': 'shearing_station', 'locker': 'setpiece_locker', 'portal': 'hqbase', 'doorknock': None, 'fossils_small': None}
SHIFT = dict.fromkeys(('medical_bed', 'medical_bed_doctor', 'masseur', 'masseur_balloon'), 100)  # 宽两格的床，游戏里机器比小人站的格子靠右半格
BG = (225, 228, 232, 255); PROPS = {}


class Props:
    """小人动作文件里自带的道具（锤子、铲子、书……）。"""
    def __init__(s, build): s.b, s.o = build, Original()
    def get(s, sym, f): s.o.swap.setdefault(sym, (s.b, sym)); return s.o.get(sym, f)


class Both:
    """依次从几个来源里找部件。"""
    def __init__(s, *a): s.a = a
    def get(s, sym, f):
        for x in s.a:
            try: g = x.get(sym, f)
            except KeyError: g = None
            if g is not None: return g


def machine(name, clip, k):
    m = MACHINE.get(name, None if name.startswith('anim_') else name)
    if m is None: return [], [], None
    a = kanim.load_anim(m); c = a.get(clip) or a.get('working_loop' if clip not in ('salt_pre', 'salt_loop', 'salt_pst') else 'off') or next(iter(a.values())); els = c[1][k % len(c[1])] if len(c[1]) > 1 else c[1][0]; dx = SHIFT.get(name, 0); els = [dict(e, m=(*e['m'][:4], e['m'][4] + dx, e['m'][5])) for e in els] if dx else els; fg = lambda e: e['sym'].endswith('_fg')
    return [e for e in els if not fg(e)], [e for e in els if fg(e)], Original({e['sym']: (m, e['sym']) for e in els})


def row(a):
    name, clip, new, n, sc, lo, hi, designed = a; W, H = int(560 * sc), int(520 * sc); f = file_of(name); van = kanim.load_anim(f)[clip][1]; hi = len(van) - 1 if hi is None else min(hi, len(van) - 1)
    s = Image.new('RGB', (n * W, H)); t = ImageDraw.Draw(s); src = Both(dupe.HandDupe(), Props(f)) if new else Both(Original({**ORIG}), Props(f)); mine = designed is not None
    X = [next((e['m'][4] for e in x if e['sym'] == 'torso'), 0) for x in van]; ox = (min(X) + max(X)) / 2 if max(X) - min(X) < 260 else None
    for i in range(n):
        k = round(lo + i * (hi - lo) / max(1, n - 1)); e = van[k]; b, g, ms = machine(name, clip, k); x = X[k] if ox is None else ox; m = next((e_['m'] for e_ in e if e_['sym'] == 'torso'), (0,) * 6)
        org = (W / 2 - x * sc, H - 40 * sc + max(0, -m[5] - 230) * sc)
        if new: e = designed[k] if mine else dupe.pose(e, None)
        o = Image.new('RGBA', (W, H), BG)
        for els, sr in ((b, ms), (e, src), (g, ms)):
            if els: o.alpha_composite(draw(els, sr, size=(W, H), origin=org, scale=sc))
        s.paste(o.convert('RGB'), (i * W, 0)); t.line((i * W, org[1], i * W + W, org[1]), fill=(200, 60, 60)); t.text((i * W + 4, 2), (f'{name}.{clip} ' + ('' if not new else '新 ' if mine else '自动 ') if i == 0 else '') + str(k), fill=(200, 0, 0), font=FONT)
    return s


def cell(a):
    """动图里的一格：开始、循环（至少约 3 秒）、结束连着放，每 2 帧画一张。"""
    name, D, size, total = a; f = file_of(name); van = kanim.load_anim(f); src = Both(dupe.HandDupe(), Props(f)); sc = size / 480; seq_ = []
    loop = next((k for k in van if k.endswith('_loop')), None); pre, pst = (loop[:-4] + 'pre', loop[:-4] + 'pst') if loop else (next(iter(van)), None); pst = pst if pst in van else next((k for k in van if '_pst' in k), None)
    for k, r in ((pre, 1), (loop, max(1, round(90 / len(van[loop][1])))) if loop else (None, 0), (pst, 1)): seq_ += [(k, i) for _ in range(r) for i in range(len(van[k][1]))] if k in van else []
    X = [next((e['m'][4] for e in van[k][1][i] if e['sym'] == 'torso'), 0) for k, i in seq_]; ox = (min(X) + max(X)) / 2; org = (size / 2 - ox * sc, size - 45 * sc); im = []
    for t in range(0, total, 2):
        k, i = seq_[t % len(seq_)]; b, g, ms = machine(name, k, i); o = Image.new('RGBA', (size, size), BG)
        for els, sr in ((b, ms), (D[f, k][i], src), (g, ms)):
            if els: o.alpha_composite(draw(els, sr, size=(size, size), origin=org, scale=sc))
        im.append(o.convert('RGB'))
    return im


def gif(out, names, size=220, cols=4, total=240):
    """python stage.py 输出名 --gif 机器 机器 ...：几台机器一起动的动图，给用户看效果用。"""
    import life, medic, operate; D = {**operate.clips([n for n in names if n not in medic.NAMES]), **life.clips(), **medic.clips()}
    with ProcessPoolExecutor(8) as q: R = list(q.map(cell, [(n, {k: v for k, v in D.items() if k[0] == file_of(n)}, size, total) for n in names]))
    fr = []
    for t in range(len(R[0])):
        s = Image.new('RGB', (cols * size, -(-len(R) // cols) * size), BG[:3]); [s.paste(r[t], (i % cols * size, i // cols * size)) for i, r in enumerate(R)]; fr.append(s)
    pal = fr[len(fr) // 3].quantize(255, dither=0); fr = [x.quantize(palette=pal, dither=0) for x in fr]; p = os.path.join(OUT, out + '.gif'); fr[0].save(p, save_all=True, append_images=fr[1:], duration=67, loop=0); print(p, os.path.getsize(p) // 1024, 'KB')


from PIL import ImageFont
FONT = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 12)


def main(argv):
    if '--gif' in argv: argv.remove('--gif'); return gif(argv[0], argv[1:])
    opt = {'--n': 9, '--s': .42, '--from': 0, '--to': None}; ps = []; old = new = True; it = iter(argv)
    for x in it:
        if x in opt: opt[x] = float(next(it)) if x == '--s' else int(next(it))
        elif x == '--old': new = False
        elif x == '--new': old = False
        else: ps.append(x)
    out, *ps = ps; D = {}
    if new:
        import life, medic, operate; ns = [p.split('.')[0] for p in ps]; D = {**operate.clips([x for x in ns if x not in medic.NAMES]), **(life.clips() if any(x in life.NAMES for x in ns) else {})}
        for x in ns: D.update({(file_of(x), k): v for k, v in medic.build(x).items()} if x in medic.NAMES else {})
        import play, stress, ranch, rest
        for m in (play, stress, ranch, rest):
            for x in ns: D.update({(file_of(x), k): v for k, v in m.build(x).items()} if x in m.NAMES else {})
    J = []
    for p in ps:
        name, _, pat = p.partition('.'); a = kanim.load_anim(file_of(name))
        for k, (_, fs) in a.items():
            if fnmatch.fnmatch(k, pat or '*') and any(e['sym'] == 'torso' for x in fs for e in x): J += [(name, k, z, opt['--n'], opt['--s'], opt['--from'], opt['--to'], D.get((file_of(name), k)) if z else None) for z, on in ((False, old), (True, new)) if on]
    with ProcessPoolExecutor(8) as q: R = list(q.map(row, J))
    s = Image.new('RGB', (max(r.width for r in R), sum(r.height for r in R))); y = 0
    for r in R: s.paste(r, (0, y)); y += r.height
    os.makedirs(OUT, exist_ok=True); s.save(os.path.join(OUT, out + '.png')); print(os.path.join(OUT, out + '.png'), s.size)


if __name__ == '__main__': main(sys.argv[1:])
