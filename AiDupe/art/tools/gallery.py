"""生成动作图鉴网页，可以播放小人现在的全部动作：python gallery.py 输出.html
只画小人自己的部件，不含原版的机器和工具。"""
import base64, io, json, os, re, sys, zlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import kanim

HERE = os.path.dirname(os.path.abspath(__file__)); STEP = 2


def names():
    """{动作文件: (分类, 中文名)}"""
    o = {}; cat = ''
    for l in open(os.path.join(HERE, 'gallery_names.txt'), encoding='utf8'):
        if l.startswith('#'): cat = l[1:].strip(); continue
        for x in filter(None, map(str.strip, l.split('|'))): k, v = x.split(' ', 1); o[k] = cat, v
    return o


OWN = {}


def convert(file):
    """一个动作文件里的全部动作：[(动作名, 帧率, 是否单独设计, [帧])]，帧里是 (部件, 帧号, 透明度, 矩阵)。"""
    import climb, daily, dupe, jump, life, moods, motion, operate, work
    try: a = kanim.load_anim(file)
    except Exception: return file, []
    if not OWN: OWN.update({(f.lower(), a): v for (f, a), v in {**motion.clips(), **daily.clips(), **work.clips(), **climb.clips(), **jump.clips(), **operate.clips(), **moods.clips(), **life.clips()}.items()})
    o = []
    for nm, (rate, fs) in a.items():
        if not any(e['sym'] in dupe.BODY for f in fs for e in f): continue
        n = len(fs); mine = next((m for f in (file, climb.same_as(file, nm), *jump.same_as(file, nm)) for m in [OWN.get((f, nm))] if m and (len(m) == n or f == file)), None); rest = dupe.rest_of(file + '_kanim', nm); turns = round(n / 60)
        if mine: fr, step = mine, 1
        else: step = STEP if n > 3 else 1; fr = [dupe.pose(dupe.shown(file, fs[i]), rest, 2 * np.pi * turns * i / n) for i in range(0, n, step)]
        o.append((nm, rate / step, bool(mine), [[(e['sym'], e['frame'], e['abgr'][0], *e['m']) for e in f if e['sym'].startswith('aidupe')] for f in fr]))
    return file, o


def main(out):
    from PIL import Image
    import pack
    label = names(); files = sorted(set(m.decode() for m in re.findall(rb'(anim_[a-z0-9_]*)_anim', kanim.M[:])))
    with ProcessPoolExecutor(6) as ex: got = [g for g in ex.map(convert, files, chunksize=6) if g[1]]
    sheet, uv = pack.atlas(); keys = list(uv); at = {k: i for i, k in enumerate(keys)}; W, H = sheet.size
    parts = [[round(v, 3) for v in (cx - w / 2, cy - h / 2, w, h, u0 * W, v0 * H, (u1 - u0) * W, (v1 - v0) * H)] for cx, cy, w, h, u0, v0, u1, v1 in (uv[k] for k in keys)]
    P, A, M, L, G = [], [], [], [], []; miss = []
    for file, clips in got:
        k = file[5:]; swim = k.endswith('_swim') and k not in label; c = label.get(k) or label.get(k[:-5] if swim else '')
        if not c: miss.append(k); c = ('其他互动', k)
        xy = np.array([e[7:9] for q in clips for f in q[3] for e in f if e[0] in ('aidupe_head', 'aidupe_torso')]); lo, hi = np.percentile(xy, 2, 0), np.percentile(xy, 98, 0)
        g = dict(k=k, n=c[1] + ('（水中）' if swim else ''), c=c[0], v=[round(float(x)) for x in (*lo, *hi)], q=[])
        for nm, rate, mine, fr in clips:
            g['q'].append([nm, round(rate, 2), int(mine), len(L), len(fr)])
            for f in fr:
                L.append(len(f))
                for e in f: P.append(at[e[0], e[1]]); A.append(round(255 * min(1, max(0, e[2])))); M.append(e[3:])
        G.append(g)
    print('单独设计', sum(q[2] for g in G for q in g['q']), '个')
    m = np.array(M); q = np.clip(np.round(m * np.array([8192, 8192, 8192, 8192, 16, 16])), -32768, 32767).astype('<i2')
    raw = np.array(P, 'u1').tobytes() + np.array(A, 'u1').tobytes() + np.array(L, 'u1').tobytes(); raw += b'\0' * (-len(raw) % 2) + q.T.tobytes()
    b = io.BytesIO(); sheet.save(b, 'WEBP', quality=88, method=4); e64 = lambda x: base64.b64encode(x).decode()
    page = open(os.path.join(HERE, 'gallery.html'), encoding='utf8').read()
    cats = [l[1:].strip() for l in open(os.path.join(HERE, 'gallery_names.txt'), encoding='utf8') if l.startswith('#')]
    info = json.dumps(dict(parts=parts, groups=G, cats=cats, els=len(P), frames=len(L)), ensure_ascii=False, separators=(',', ':'))
    page = page.replace('/*INFO*/', info).replace('/*DATA*/', e64(zlib.compress(raw, 9))).replace('/*ATLAS*/', e64(b.getvalue()))
    open(out, 'w', encoding='utf8').write(page)
    print(f'{len(G)} 组，{sum(len(g["q"]) for g in G)} 个动作，{len(L)} 帧，{len(page) / 1e6:.1f} MB', '没有中文名：', miss, '多余：', sorted(set(label) - {f[5:] for f, _ in got}))


if __name__ == '__main__': main(sys.argv[1])
