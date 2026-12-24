"""把 kanim 的一帧按游戏骨架画成图片，用来核对部件。"""
import os, struct
import numpy as np
from PIL import Image
import kanim

BACK = {}  # 部件缺失时的替代


def texture(name):
    """解码原版贴图（DXT5），只在内存里做参考。"""
    key = struct.pack('<i', len(name)) + name.encode()
    M = kanim.M; i = M.find(key)
    while i != -1:
        q = i + 4 + (len(name) + 3) // 4 * 4
        v = struct.unpack_from('<24i', M, q)
        if 0 < v[1] <= 4096 and 0 < v[2] <= 4096 and v[5] in (4, 12):
            size = v[1] * v[2] * (1 if v[5] == 12 else 4)
            with open(os.path.join(kanim.GAME, 'sharedassets0.assets.resS'), 'rb') as f:
                f.seek(v[23] & 0xffffffff); data = f.read(size)
            if v[5] == 12:
                im = Image.frombytes('RGBA', (v[1], v[2]), data, 'bcn', (3, 'DXT5'))
            else:
                im = Image.frombytes('RGBA', (v[1], v[2]), data)
            return im.transpose(Image.FLIP_TOP_BOTTOM)
        i = M.find(key, i + 4)
    raise KeyError(name)


class Original:
    """原版部件来源。swap: {骨架部件名: (build, 部件名)}"""
    def __init__(self, swap=None):
        self.b = {}; self.t = {}; self.swap = swap or {}

    def get(self, sym, frame):
        build, name = self.swap.get(sym, ('body_comp_default', sym))
        if build is None: return None
        if build not in self.b:
            self.b[build] = kanim.load_build(build); self.t[build] = texture(build + '_0')
        frs = self.b[build].get(name)
        if not frs: return None
        f = next((x for x in frs if x['num'] <= frame < x['num'] + max(1, x['dur'])), None)
        if f is None: return None
        t = self.t[build]; W, H = t.size; u = f['uv']
        im = t.crop((round(u[0] * W), round(u[1] * H), round(u[2] * W), round(u[3] * H)))
        return im, f['px'], f['py'], f['w'], f['h']


def draw(els, src, size=(420, 460), origin=(210, 420), scale=1.0, bg=(255, 255, 255, 0), skip=()):
    out = Image.new('RGBA', size, bg)
    for e in reversed(els):
        if e['sym'] in skip: continue
        g = src.get(e['sym'], e['frame'])
        if g is None: continue
        im, px, py, w, h = g
        a, b, c, d, tx, ty = e['m']
        # 部件像素 -> 部件坐标 -> 世界坐标 -> 画布
        sx, sy = w / im.width, h / im.height
        A = np.array([[a, c, tx], [b, d, ty], [0, 0, 1]]) @ np.array([[sx, 0, px - w / 2], [0, sy, py - h / 2], [0, 0, 1]])
        A = np.array([[scale, 0, origin[0]], [0, scale, origin[1]], [0, 0, 1]]) @ A
        if abs(np.linalg.det(A)) < 1e-9: continue
        I = np.linalg.inv(A)
        pm = im.convert('RGBa').transform(size, Image.AFFINE, tuple(I[:2].ravel()), Image.BICUBIC).convert('RGBA')
        al = e['abgr'][0]
        if al < .999: pm.putalpha(pm.getchannel('A').point(lambda x: int(x * al)))
        out.alpha_composite(pm)
    return out


ORIG = dict(snapto_hair=('hair_swap', 'hair_005'), snapto_eyes=('head_swap', 'eyes_001'), snapto_mouth=('head_swap', 'mouth_001'),
            snapto_headshape=('head_swap', 'headshape_001'), arm_sleeve=('body_swap', 'arm_sleeve_001'),
            arm_upper=('body_swap', 'arm_upper_001'), arm_lower=('body_swap', 'arm_lower_001'), torso=('body_swap', 'torso_001'),
            leg_skin=('body_swap', 'leg_skin_001'), arm_lower_sleeve=('body_swap', 'arm_lower_sleeve_001'),
            **{s: (None, None) for s in ('snapto_hat', 'snapto_hat_hair', 'snapto_goggles', 'snapto_headfx', 'snapto_chest', 'snapto_pivot',
                                          'snapto_rgthand', 'necklace', 'skirt', 'snapto_cheek', 'snapto_hair_always', 'snapto_prop', 'snapto_neck')})
