"""进游戏实拍：临时装一个测试模组，读一份存档副本，让 AI 小人照步骤做，截图后退出，再把游戏设置还原。

python game.py "column Ladder 0 0 4" "go 爬上去 0 4" "wait 停住 1" "work 发电轮 ManualGenerator 3"

坐标是相对她读档时站的格子，x 向右、y 向上。步骤的写法见 game/Shot.cs 的 Step()。截图在 out/shots/，每个标签抽 8 张拼成 out/shots.png。
先关掉游戏，并用 Mod 里的 dotnet build -p:Deploy=true 装好最新的模组。整个过程约 1 分钟。
存档默认找名字含 AiDupeTest 的，也可以设环境变量 AIDUPE_SAVE。只读取副本，原存档不动。"""
import copy, glob, json, os, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from kanim import GAME

HERE = Path(__file__).resolve().parent; OUT = HERE / 'out'; SHOTS = OUT / 'shots'; KLEI = Path.home() / 'Documents/Klei/OxygenNotIncluded'
MODS, PREFS, MOD, SAVE = KLEI / 'mods/mods.json', KLEI / 'kplayerprefs.yaml', KLEI / 'mods/Dev/AiDupeShot', KLEI / 'save_files/AiDupeLookTest'
CONFIG = KLEI / 'mods/config/AiDupe/config.json'  # 玩家的模组配置，测试时用默认的
LOG = Path.home() / 'AppData/LocalLow/Klei/Oxygen Not Included/Player.log'


DUPES = Path.home() / '.ai-dupe/dupes'


def memories(steps):
    """她真实的记忆文件。去过的地方由模组写，每次都放回原样；记忆只在 offline 时放回，不然会丢掉 dsh 正常记下的。"""
    return {p: p.read_bytes() for n in ['places.json'] + ['memory.json'] * ('offline' in steps) for p in DUPES.glob('*/' + n)}


def running(): return 'OxygenNotIncluded.exe' in subprocess.run(['tasklist', '/fi', 'imagename eq OxygenNotIncluded.exe'], capture_output=True, text=True, errors='replace').stdout


def play(steps):
    if running(): sys.exit('游戏正在运行，先关掉它')
    if MOD.exists() or SAVE.exists(): sys.exit(f'上次测试没有收拾干净，先看看这两个文件夹：{MOD}、{SAVE}')
    saves = [os.environ['AIDUPE_SAVE']] if os.environ.get('AIDUPE_SAVE') else sorted(glob.glob(str(KLEI / '*save_files/**/*AiDupeTest*.sav'), recursive=True), key=os.path.getmtime)
    if not saves: sys.exit('没有找到测试存档，用环境变量 AIDUPE_SAVE 指定一个有 AI 小人的存档')
    if subprocess.run(['dotnet', 'build', str(HERE / 'game'), '-c', 'Release', '--nologo', '-v', 'q']).returncode: sys.exit(1)
    shutil.rmtree(SHOTS, ignore_errors=True); SHOTS.mkdir(parents=True); keep = {p: p.read_bytes() for p in (MODS, PREFS, CONFIG) if p.exists()}
    for p, b in keep.items(): (OUT / (p.name + '.bak')).write_bytes(b)  # 万一中途断电，可以从这里手动还原
    mind, copies = memories(steps), set(DUPES.glob('*/saves/*'))
    game = None
    try:
        CONFIG.unlink(missing_ok=True); MOD.mkdir(); SAVE.mkdir(); shutil.copy(HERE / 'game/bin/Release/AiDupeShot.dll', MOD); shutil.copy(MOD.parent / 'AiDupe/mod_info.yaml', MOD)
        (MOD / 'mod.yaml').write_text('title: "AiDupeShot"\ndescription: "test"\nstaticID: "AiDupeShot"\n'); shutil.copy(saves[-1], SAVE / 'AiDupeLookTest.sav')
        m = json.loads(keep[MODS].decode('utf-8-sig')); q = copy.deepcopy(next(x for x in m['mods'] if x['staticID'] == 'AiDupe')); q['label'].update(id='AiDupeShot', title='AiDupeShot', version=0); q['staticID'] = 'AiDupeShot'
        m['mods'].append(q); MODS.write_text(json.dumps(m, indent=2, ensure_ascii=False), 'utf8')
        cfg = OUT / 'steps.txt'; cfg.write_text('\n'.join([str(SAVE / 'AiDupeLookTest.sav'), SHOTS.as_posix(), *steps]), 'utf8')
        root = Path(GAME).parent; game = subprocess.Popen([str(root / 'OxygenNotIncluded.exe'), '-screen-fullscreen', '0', '-screen-width', '1280', '-screen-height', '800'], cwd=root, env={**os.environ, 'SteamAppId': '457140', 'SteamGameId': '457140', 'AIDUPE_SHOT': str(cfg)})
        try: game.wait(200)
        except subprocess.TimeoutExpired: print('超时，关掉这次打开的游戏')
    finally:
        if game and game.poll() is None: game.kill(); game.wait(20)
        CONFIG.unlink(missing_ok=True)  # 测试里新存的
        for p, b in keep.items(): p.write_bytes(b)
        for p in memories(steps).keys() - mind.keys(): p.unlink()  # 测试里新写的
        for p, b in mind.items(): p.write_bytes(b)
        for p in set(DUPES.glob('*/saves/*')) - copies: p.unlink()  # 测试里存档留下的备份
        for p in (MOD, SAVE): shutil.rmtree(p, ignore_errors=True)
    print('记忆已还原：', memories(steps) == mind and set(DUPES.glob('*/saves/*')) == copies)
    print('设置已还原：', all(p.read_bytes() == b for p, b in keep.items()) and not MOD.exists() and not SAVE.exists())
    for l in LOG.read_text('utf8', 'replace').splitlines():
        if re.search(r'\[Shot\]|动作准备好了|\[ERROR', l): print(re.sub(r'^.*?\[(INFO|WARNING|ERROR)\] ', '', l)[:180])


def contact(per=8, size=260, near=.36):
    tags = {}
    for f in sorted(SHOTS.glob('*.png')): tags.setdefault(f.stem.rsplit('_', 1)[0], []).append(f)
    if not tags: return
    s = Image.new('RGB', (per * size, len(tags) * size)); font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 16)
    for y, (t, fs) in enumerate(sorted(tags.items(), key=lambda q: os.path.getmtime(q[1][0]))):
        for x in range(per):
            f = fs[round(x * (len(fs) - 1) / (per - 1))]; im = Image.open(f).convert('RGB'); w, h = im.size; r = h * near
            c = im.crop((int(w / 2 - r), int(h / 2 - r), int(w / 2 + r), int(h / 2 + r))).resize((size, size)); ImageDraw.Draw(c).text((4, 2), f.stem, font=font, fill=(255, 255, 0)); s.paste(c, (x * size, y * size))
    s.save(OUT / 'shots.png'); print(OUT / 'shots.png')


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    play(sys.argv[1:]); contact(near=.19 if any(s.startswith('pool') for s in sys.argv) else .36)  # 水里镜头拉得远，多放大一些
