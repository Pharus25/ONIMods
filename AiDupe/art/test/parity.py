"""核对 Mod/AiPose.cs 和 tools/dupe.py 算出来的姿势一样。改了其中一个就要跑：python parity.py"""
import os, random, re, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import dupe, kanim
from pack import h

random.seed(4); out = []
def text(s): b = s.encode(); assert len(b) < 128; return bytes([len(b)]) + b
def pieces(els): return struct.pack('<i', len(els)) + b''.join(struct.pack('<2i7f', int(e['sym']) if re.fullmatch(r'-?\d+', e['sym']) else h(e['sym']), e['frame'], e['abgr'][0], *e['m']) for e in els)


for n in sorted(set(m.decode() for m in re.findall(rb'(anim_[a-z0-9_]*)_anim', kanim.M[:]))):
    try: a = kanim.load_anim(n)
    except Exception: continue
    for k, (_, fs) in a.items():
        for i in random.sample(range(len(fs)), min(3, len(fs))):
            sway = random.uniform(0, 20); els = fs[i]; f = n + '_kanim'
            if any(e['sym'] in dupe.BODY for e in els): out.append(text(f) + text(k) + struct.pack('<d', sway) + pieces(els) + pieces(dupe.fit(dupe.turn(dupe.pose(dupe.shown(f, els), dupe.rest_of(f, k), sway)))))
os.makedirs(OUT, exist_ok=True); p = os.path.join(OUT, 'poses.bin'); open(p, 'wb').write(struct.pack('<i', len(out)) + b''.join(out))
r = subprocess.run(['dotnet', 'run', '-c', 'Release', '--project', os.path.join(HERE, 'parity'), '--', p], capture_output=True, text=True, encoding='utf8', errors='replace')
print(r.stdout or r.stderr); sys.exit(' mismatches 0 ' not in r.stdout)
