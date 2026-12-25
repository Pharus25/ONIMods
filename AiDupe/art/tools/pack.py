"""把部件和动作打包成游戏的 kanim 文件：python pack.py [输出文件夹]（默认 Mod/anim）"""
import functools, os, struct, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from concurrent.futures import ProcessPoolExecutor
import designed, suit
from dupe import PARTS, fit, part

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Mod', 'anim')
RES, PAD, WIDE = 2.0, 4, 2048  # 每单位像素、部件间距、图集宽度
SHADE = .85  # 游戏的光照会提亮所有小人，她的脸和围裙本来就近白，不压暗会发白
PORTRAIT = 1.  # 界面没有光照，头像用原色


@functools.lru_cache(None)
def h(s):
    x = 0
    for c in s.lower(): x = (ord(c) + (x << 6) + (x << 16) - x) & 0xffffffff
    return x - (1 << 32) if x >> 31 else x


def text(s): b = s.encode(); return struct.pack('<i', len(b)) + b
def table(names): return struct.pack('<i', len(names)) + b''.join(struct.pack('<i', h(n)) + text(n) for n in names)


def bleed(im):
    """透明处填上旁边的颜色，缩放时边缘不会发灰。"""
    a = np.asarray(im).copy(); _, i = ndi.distance_transform_edt(a[..., 3] < 8, return_indices=True); a[..., :3] = a[..., :3][tuple(i)]; return Image.fromarray(a)


def shade(im, k):
    """只压暗颜色，透明度不变。"""
    a = np.asarray(im).copy(); a[..., :3] = np.rint(a[..., :3] * k); return Image.fromarray(a)


def atlas(parts=PARTS, part=part):
    """所有部件排进一张图，返回 (图, {(部件, 帧): (中心x, 中心y, 宽, 高, u0, v0, u1, v1)})。"""
    it = []
    for s, fs in parts.items():
        for f in range(len(fs)):
            im, cx, cy, w, hh = part(s, f); im = im.convert('RGBa').resize((max(1, round(w * RES)), max(1, round(hh * RES))), Image.LANCZOS).convert('RGBA'); it.append((im, s, f, cx, cy, w, hh))
    it.sort(key=lambda q: -q[0].height); x = y = PAD; row = 0; at = []
    for q in it:
        if x + q[0].width + PAD > WIDE: x = PAD; y += row + PAD; row = 0
        at.append((x, y)); x += q[0].width + PAD; row = max(row, q[0].height)
    H = 256
    while H < y + row + PAD: H *= 2
    sheet = Image.new('RGBA', (WIDE, H)); uv = {}
    for (im, s, f, cx, cy, w, hh), (x, y) in zip(it, at): sheet.paste(im, (x, y)); uv[s, f] = (cx, cy, w, hh, x / WIDE, y / H, (x + im.width) / WIDE, (y + im.height) / H)
    return bleed(sheet), uv


def build(name, uv, parts=PARTS):
    n = sum(map(len, parts.values())); o = b'BILD' + struct.pack('<3i', 10, len(parts), n) + text(name)
    for s, fs in parts.items():
        o += struct.pack('<5i', h(s), h(s), 0, 0, len(fs))
        for f in range(len(fs)): o += struct.pack('<3i8f', f, 1, 0, *uv[s, f])
    return o + table(list(parts))


def anim(clips):
    """clips: [(动作名, 帧率, [元素列表])]"""
    names = set(); el = sum(len(e) for _, _, fr in clips for e in fr); top = max((len(e) for _, _, fr in clips for e in fr), default=1)
    o = bytearray(b'ANIM' + struct.pack('<4i', 5, el, sum(len(fr) for _, _, fr in clips), len(clips)))
    for nm, rate, frames in clips:
        o += text(nm) + struct.pack('<ifi', h(nm), rate, len(frames))
        for els in frames:
            o += struct.pack('<4fi', 0, -150, 420, 420, len(els))
            for e in els: names.add(e['sym']); al = e['abgr'][0]; o += struct.pack('<4i4f6ff', h(e['sym']), e['frame'], 0, 0, al, 1, 1, 1, *e['m'], 0)
    return bytes(o + struct.pack('<i', top) + table(sorted(names)))


def save(name, **files):
    d = os.path.join(OUT, 'aidupe', name); os.makedirs(d, exist_ok=True)
    for k, v in files.items():
        p = os.path.join(d, f'{name}_{k}.bytes')
        if k == 'png': v.save(os.path.join(d, name + '_0.png'), optimize=True)
        else: open(p, 'wb').write(v)


def suit_atlas(kind):
    parts = suit.symbols(kind); return (parts, *atlas(parts, lambda s, f: parts[s][f]()))


def suits():
    """每种太空服一份，只有换掉的部件，名字和 aidupe_art 里的一样。"""
    kinds = [*suit.KINDS, 'mask']
    with ProcessPoolExecutor(len(kinds)) as ex:
        for k, (parts, sheet, uv) in zip(kinds, ex.map(suit_atlas, kinds)): n = 'aidupe_suit_' + k; save(n, png=shade(sheet, SHADE), build=build(n, uv, {s: [0] * len(f) for s, f in parts.items()}), anim=anim([(k, 30, [[dict(sym=next(iter(parts)), frame=0, abgr=(1, 1, 1, 1), m=(1, 0, 0, 1, 0, 0))]])])); print(n, sheet.size)


def art():
    """贴图存两份：aidupe_art 是游戏里的她，aidupe_portrait 是界面上的头像，只有亮度不同。"""
    sheet, uv = atlas()
    for name, k in (('aidupe_art', SHADE), ('aidupe_portrait', PORTRAIT)):
        save(name, png=shade(sheet, k), build=build(name, uv), anim=anim([('art', 30, [[dict(sym='aidupe_head', frame=0, abgr=(1, 1, 1, 1), m=(1, 0, 0, 1, 0, 0))]])]))
    return sheet, uv


if __name__ == '__main__':
    sheet, uv = art(); suits()
    clips = [(f'{f}_kanim.{a}', 30, [fit(e) for e in fr]) for (f, a), fr in designed.clips().items()]; save('aidupe_moves', anim=anim(clips))
    print('图集', sheet.size, '部件', len(uv), '动作', len(clips), '帧', sum(len(c[2]) for c in clips))
