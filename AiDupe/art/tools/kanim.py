"""读取游戏 kanim 数据（只读），供拆部件和预览使用。"""
import json, mmap, os, re, struct

GAME = r"D:/SteamLibrary/steamapps/common/OxygenNotIncluded/OxygenNotIncluded_Data"
_FILE = 'sharedassets0.assets'
_f = open(os.path.join(GAME, _FILE), 'rb')
M = mmap.mmap(_f.fileno(), 0, access=mmap.ACCESS_READ)


def find_text(name):
    key = struct.pack('<i', len(name)) + name.encode()
    i = M.find(key)
    while i != -1:
        q = i + 4 + (len(name) + 3) // 4 * 4
        n = struct.unpack_from('<i', M, q)[0]
        if M[q + 4:q + 8] in (b'ANIM', b'BILD'):
            return M[q + 4:q + 4 + n]
        i = M.find(key, i + 4)
    raise KeyError(name)


def _table(d, p):
    k = struct.unpack_from('<i', d, p)[0]; p += 4
    t = {}
    for _ in range(k):
        h, n = struct.unpack_from('<2i', d, p); p += 8
        t[h] = d[p:p + n].decode(); p += n
    return t


def load_build(name):
    """返回 {部件名: [frame...]}，frame 含 pivot、尺寸和贴图坐标。"""
    d = find_text(name + '_build'); p = 4
    ver, ns, nf = struct.unpack_from('<3i', d, p); p += 12
    n = struct.unpack_from('<i', d, p)[0]; p += 4 + n
    raw = []
    for _ in range(ns):
        h = struct.unpack_from('<i', d, p)[0]
        cnt = struct.unpack_from('<i', d, p + (16 if ver > 9 else 12))[0]
        p += 20 if ver > 9 else 16
        frames = []
        for _ in range(cnt):
            v = struct.unpack_from('<3i8f', d, p); p += 44
            frames.append(dict(num=v[0], dur=v[1], img=v[2], px=v[3], py=v[4], w=v[5], h=v[6], uv=v[7:11]))
        raw.append((h, frames))
    t = _table(d, p)
    return {t.get(h, str(h)).lower(): fr for h, fr in raw}


def load_anim(name):
    """返回 {动作名: (帧率, [[element...]...])}。"""
    d = find_text(name + '_anim'); p = 4
    ver, ne, nf, na = struct.unpack_from('<4i', d, p); p += 16
    out = []
    for _ in range(na):
        n = struct.unpack_from('<i', d, p)[0]; p += 4
        nm = d[p:p + n].decode(); p += n
        _, rate, cnt = struct.unpack_from('<ifi', d, p); p += 12
        frames = []
        for _ in range(cnt):
            c = struct.unpack_from('<i', d, p + 16)[0]; p += 20
            els = []
            for _ in range(c):
                els.append(struct.unpack_from('<4i4f6ff', d, p)); p += 60
            frames.append(els)
        out.append((nm, rate, frames))
    t = _table(d, p + 4)
    return {nm: (rate, [[dict(sym=t.get(e[0], str(e[0])).lower(), frame=e[1], folder=t.get(e[2], str(e[2])).lower(),
                              flags=e[3], abgr=e[4:8], m=e[8:14]) for e in fr] for fr in frs]) for nm, rate, frs in out}
