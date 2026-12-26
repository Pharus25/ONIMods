"""手绘版预览：python preview.py 输出文件夹 [cmp]"""
import sys
import kanim
from render import *
from dupe import *
from PIL import ImageDraw, ImageFont

WANT = [('站立', 'anim_idles_default', 'idle_default', 0), ('跑步 1', 'anim_loco_new', 'floor_floor_1_0_loop', 0), ('跑步 2', 'anim_loco_new', 'floor_floor_1_0_loop', 6), ('挖掘', 'anim_construction_default', 'dig_fwd_pre', 5),
        ('爬梯子', 'anim_idles_default', 'ladder_idle', 0), ('坐着吃饭', 'anim_eat_floor', 'working_loop', 10), ('睡觉', 'anim_sleep_floor', 'working_loop', 0)]
if __name__ == '__main__':
    S = sys.argv[1]; d = HandDupe(); bg = (225, 228, 232, 255); c = len(sys.argv) > 2; font = ImageFont.truetype('msyh.ttc', 22)
    F = {n: kanim.load_anim(f)[a][1][k] for n, f, a, k in WANT}
    draw(turn(pose(F['站立'])), d, size=(900, 1100), origin=(480, 1030), scale=2.7, bg=bg).convert('RGB').save(S + '/stand.png')
    W = 440; sh = Image.new('RGBA', (W * 4, 1040), bg); t = ImageDraw.Draw(sh); o = Original(ORIG)
    for i, (n, fr) in enumerate(F.items()):
        x, y = i % 4 * W, i // 4 * 520; lie = n == '睡觉'
        sh.alpha_composite(draw(turn(pose(fr, rest_of(WANT[i][1]))), d, size=(W, 520), origin=(262 if lie else 225, 480), scale=.98 if lie else 1.15), (x, y)); t.text((x + W // 2, y + 22), n, fill=(60, 60, 80), font=font, anchor='mm')
        t.line((x + 30, y + 482, x + W - 30, y + 482), fill=(170, 176, 186), width=2)
    if c: sh.alpha_composite(draw(F['站立'], o, size=(W, 520), origin=(225, 480), scale=1.15), (3 * W, 520))
    sh.convert('RGB').save(S + '/poses.png')
