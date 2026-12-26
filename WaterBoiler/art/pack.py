"""画出沸水器并打包成游戏的 kanim 文件：python pack.py，结果在 ../Mod Configs/anim/assets/water_boiler/。加 --preview 只重画预览图。
只需要 numpy、scipy、Pillow，不读游戏文件。"""
import os, struct, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import design as D, motion
from ink import Pen

HERE = os.path.dirname(os.path.abspath(__file__)); NAME = 'water_boiler'; OUT = os.path.join(HERE, '..', 'Mod Configs', 'anim', 'assets', NAME); PAD = 3
WATER = (92, 158, 226)  # 预览用的水色，游戏里按液体种类染


def one(f, area=D.AREA, seed=1, scale=1., bp=False, **k): p = Pen(*area, seed, bp); f(p, **k); return p.done(scale)


def parts():
    P = {'body': [one(D.body)], 'lid': [one(D.lid, D.SMALL)], 'needle': [one(D.needle, D.SMALL)], 'fire': [one(D.hot)], 'fire_bloom': [one(D.glow)], 'lamp': [one(D.lamp)], 'lamp_bloom': [one(D.lamp_glow)], 'glass': [one(D.glass)], 'glass_back': [one(D.pane)],
         'water': [one(D.water, k=k + 1) for k in range(D.LEVELS)], 'bubble': [one(D.bubble, D.SMALL)], 'mist': [one(D.mist, D.SMALL)], 'puff': [one(D.puff, D.SMALL, k=k) for k in range(3)]}

    def outline(p):
        D.body(p); q = Pen(*D.SMALL, 1, True); D.lid(q); from ink import K; p.im.alpha_composite(q.im, tuple(int(v) for v in (np.array(D.LID) + D.SMALL[0] - p.o) * K))
    P['place'] = [one(outline, bp=True)]
    im, cx, cy, w, h = P['glass_back'][0]; P['meter_target'] = [(Image.new('RGBA', (4, 4), (255, 255, 255, 255)), 0, 0, 4, 4)]
    P['ui'] = [icon(P)]; return P


def icon(P):
    """建造菜单里的图标：装着水的样子，脚下一片影子。"""
    from PIL import ImageDraw, ImageFilter
    S = 2; big = render(P, icon_frame(), 6, scale=S, size=(260, 620), origin=(130, 606)); k = 232 / 612; im = big.resize((round(260 * k), round(620 * k)), Image.LANCZOS)
    o = Image.new('RGBA', (170, 246)); ImageDraw.Draw(o).ellipse((22, 222, 148, 242), fill=(0, 0, 0, 90)); o.alpha_composite(im, ((170 - im.width) // 2, 1)); return o, 0, -115, 170, 246


def icon_frame(): return motion.frame(1)


def render(P, els, level=None, scale=1., size=(300, 700), origin=(130, 660), tint=WATER, bg=(0, 0, 0, 0)):
    """按游戏的方式把一帧拼起来。level 是水位，None 就不画水位表。"""
    out = Image.new('RGBA', tuple(round(v * scale) for v in size), bg); els = list(els)
    if level is not None:
        for e in motion.clips()['meter'][level]: m = e['m']; els.append(dict(e, m=(*m[:4], m[4] + motion.TARGET[0], m[5] + motion.TARGET[1]), tint=e['sym'] == 'water'))
    for e in reversed(els):
        if e['sym'] == 'meter_target' or e['a'] <= 0: continue
        im, cx, cy, w, h = P[e['sym']][e['frame']]; a, b, c, d, x, y = e['m']
        A = np.array([[scale, 0, origin[0] * scale], [0, scale, origin[1] * scale], [0, 0, 1]]) @ np.array([[a, c, x], [b, d, y], [0, 0, 1]]) @ np.array([[w / im.width, 0, cx - w / 2], [0, h / im.height, cy - h / 2], [0, 0, 1]])
        q = im.convert('RGBa').transform(out.size, Image.AFFINE, tuple(np.linalg.inv(A)[:2].ravel()), Image.BICUBIC).convert('RGBA'); v = np.asarray(q).astype(float); v[..., 3] *= e['a']
        if e.get('tint'): v[..., :3] *= np.array(tint) / 255
        out.alpha_composite(Image.fromarray(v.round().astype('uint8')))
    return out


def h(s):
    x = 0
    for c in s.lower(): x = (ord(c) + (x << 6) + (x << 16) - x) & 0xffffffff
    return x - (1 << 32) if x >> 31 else x


def text(s): b = s.encode(); return struct.pack('<i', len(b)) + b
def table(names): return struct.pack('<i', len(names)) + b''.join(struct.pack('<i', h(n)) + text(n) for n in names)


def bleed(im):
    """透明处填上旁边的颜色，缩放时边缘不会发灰。"""
    a = np.asarray(im).copy(); i = ndi.distance_transform_edt(a[..., 3] < 8, return_distances=False, return_indices=True); a[..., :3] = a[..., :3][tuple(i)]; return Image.fromarray(a)


def atlas(P):
    it = sorted(((im, s, f, g) for s, fs in P.items() for f, (im, *g) in enumerate(fs)), key=lambda q: -q[0].height); W, H = 1024, 1024; x = y = PAD; row = 0; sheet = Image.new('RGBA', (W, H)); uv = {}
    for im, s, f, g in it:
        if x + im.width + PAD > W: x = PAD; y += row + PAD; row = 0
        assert y + im.height + PAD <= H, '图集放不下了'
        sheet.paste(im, (x, y)); uv[s, f] = (*g, x / W, y / H, (x + im.width) / W, (y + im.height) / H); x += im.width + PAD; row = max(row, im.height)
    return bleed(sheet), uv


def build(P, uv):
    o = b'BILD' + struct.pack('<3i', 10, len(P), sum(map(len, P.values()))) + text(NAME)
    for s, fs in P.items():
        o += struct.pack('<5i', h(s), h(s), 0, int(s.endswith('_bloom')), len(fs))  # 第 4 个数是 1 时游戏会给它加泛光
        for f in range(len(fs)): o += struct.pack('<3i8f', f, 1, 0, *uv[s, f])
    return o + table(list(P))


def bounds(P, els):
    """这一帧的范围：中心和宽高。"""
    q = []
    for e in els:
        _, cx, cy, w, hh = P[e['sym']][e['frame']]; a, b, c, d, x, y = e['m']; q += [(a * u + c * v + x, b * u + d * v + y) for u in (cx - w / 2, cx + w / 2) for v in (cy - hh / 2, cy + hh / 2)]
    lo, hi = np.min(q, 0), np.max(q, 0); return (*((lo + hi) / 2), *(hi - lo))


def anim(P, clips):
    fr = [x for v in clips.values() for x in v]; o = b'ANIM' + struct.pack('<4i', 5, sum(map(len, fr)), len(fr), len(clips))
    for n, frames in clips.items():
        o += text(n) + struct.pack('<ifi', h(n), motion.RATE, len(frames))
        for els in frames:
            o += struct.pack('<4fi', *bounds(P, els), len(els))
            for e in els: o += struct.pack('<4i4f6ff', h(e['sym']), e['frame'], 0, 0, e['a'], 1, 1, 1, *e['m'], 0)
    return o + struct.pack('<i', max(map(len, fr))) + table(sorted({e['sym'] for x in fr for e in x}))


def preview(P):
    d = os.path.join(HERE, 'preview'); os.makedirs(d, exist_ok=True); C = motion.clips(); bg = (120, 130, 140, 255)
    shots = [(C['off'][0], 0), (C['on'][0], 24), (C['working_loop'][10], 14), (C['working_loop'][40], 8), (C['place'][0], None), (C['ui'][0], None)]; s = Image.new('RGBA', (300 * len(shots), 700), bg)
    for i, (e, l) in enumerate(shots): s.alpha_composite(render(P, e, l), (300 * i, 0))
    s.convert('RGB').save(os.path.join(d, 'poses.png')); seq = C['working_loop']; fr = [render(P, seq[t], 13, .6, bg=bg).convert('RGB') for t in range(0, len(seq), 2)]
    pal = fr[0].quantize(255, dither=0); fr = [f.quantize(palette=pal, dither=0) for f in fr]; fr[0].save(os.path.join(d, 'working.gif'), save_all=True, append_images=fr[1:], duration=67, loop=0)


if __name__ == '__main__':
    P = parts(); preview(P)
    if '--preview' not in sys.argv:
        os.makedirs(OUT, exist_ok=True); sheet, uv = atlas(P); C = motion.clips(); sheet.save(os.path.join(OUT, NAME + '_0.png'), optimize=True)
        for k, v in (('build', build(P, uv)), ('anim', anim(P, C))): open(os.path.join(OUT, f'{NAME}_{k}.bytes'), 'wb').write(v)
        print('图集', sheet.size, '部件', len(uv), '动作', {k: len(v) for k, v in C.items()})
