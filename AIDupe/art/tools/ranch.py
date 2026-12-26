"""单独设计的动作：畜牧（梳理、剪毛、挤奶、孵蛋、放生鱼、布置陷阱、装袋搬运）和其他互动（换衣服、开遗迹门、敲门、翻柜子、遗迹容器、培养罐、从打印舱里出来）。

游戏代码里找不到的没做：钓鱼、兽医、套索、穿脱装备；挤奶的 MISC 也是没用上的草稿。拼装流程见 play.py 的 make()。"""
import functools
from play import *

CALL = dict(fx=74., fy=-160., fl=38., fu=38., fb=1., ff=2)  # 手拢在嘴边喊
LUG = chain_(look((0, 200, FIERCE, TEETH)), add_(er=-6., el=6.))
def rancher(): return {
    'interacts': chain_(look((0, 12, 5, 6)), perk(0, 6, A, A)), 'calling_loop': chain_(look((0, 38, 5, SCREAM), (38, 75, 5, 6), (56, 60, 2, 1)), hold(CALL, 0, 1, 37, 44, 'f'), perk(0, 0, A, A), notes(4, 20), add_(wob=lambda k: dict(tl=13 * S(TAU * k / 75 * 5)))),
    'working_pre': look((0, 5, 5, 6)), 'working_loop': chain_(groove(12, 1.5, 2., 11.)), 'working_pst': look((0, 17, 5, 6)), 'wipe_brow': chain_(look((0, 6, 1, 5), (6, 20, 4, WAVY), (20, 33, 6, 6), (33, 38, 5, 1)), sigh(20, .9), sweat(4))}


def dazed(hit, up_, wake):
    """从打印舱里滚出来：闭着眼翻跟头，落地时眼冒金星，爬起来甩甩头，再眯眼笑。"""
    return lambda q, n: chain_(look((0, hit, 4, WAVY), (hit, up_, DIZZY, WAVY), (up_, wake, 4, 5), (wake, n - 8, STAR, 6), (n - 8, n, 5, 1)), startle(hit), shake(up_, wake, 5., 1.5), perk(wake, wake + 5, n - 10, n - 2), hearts(wake + 2))(q, n)


LEFT = dict(nx=-68., ny=-92., nl=36., nu=42., nb=1., nf=0)  # 背对着时闲着的那只手垂在左边，三段接得上
RUMMAGE = dict(fx=96., fy=-112., fl=40., fu=46., fb=-1., ff=0)  # 右手伸进柜子里翻
ACTS = {
    'rancherstation': {**rancher(), 'working_loop': chain_(groove(12, 1.5, 2., 11.), hold(LEFT, 0, 0, 4, 14, 'n'), hold(LEFT, 350, 361, sides='n'))}, 'rancherstation_aquatic': rancher(),
    'shearingstation': {'working_pre': look((0, 10, 5, 6)), 'working_loop': chain_(groove(4, 1.5, 2.5, 12.), startle(12, 34)), 'working_pst': look((40, 49, 5, 6))},
    'milking_station': {'working_pre': look((0, 8, 1, 1), (22, 37, 5, 1)), 'working_loop': chain_(look((0, 48, 5, 6), (24, 48, 5, WHISTLE)), groove(2, 1.5, 3., 12.), notes(6)), 'working_pst': look((0, 20, 5, 1))},
    'incubator': {'working_pre': chain_(look((0, 6, 1, 1), (6, 22, STAR, 1), (22, 38, 5, 6)), hearts(8)), 'working_loop': chain_(look((0, 60, 5, 1), (18, 42, 2, 1)), sway(2, 3., 12.), hearts(6, 28)), 'working_pst': look((0, 7, 5, 1), (7, 22, 5, 6), (22, 25, 5, 1))},
    'fishrelocator': {'working_pre': chain_(look((0, 8, 1, 1), (70, 92, 5, 6)), startle(62))},
    'critter_trap_air': {'working_pre': look((0, 11, 5, 6), (11, 18, 1, 5)), 'working_loop': chain_(look((0, 40, FIERCE, 5), (12, 34, 4, TEETH), (40, 66, 1, 1), (66, 92, STAR, 6), (92, 107, 5, 1)), startle(38), sweat(14), add_(wob=lambda k: dict(tl=8 * S(TAU * k / 107 * 6)))), 'working_pst': look((0, 20, 5, 1))},
    'critter_trap_ground': {'working_pre': look((0, 6, 5, 6), (70, 82, 5, 6)), 'working_loop': chain_(look((0, 43, 5, 6), (14, 34, 5, 1)), groove(2, 1., 3., 13.)), 'working_pst': look((0, 10, 5, 1), (10, 15, 5, 6))},
    'critter_trap_water': {'working_pre': look((0, 12, 1, 1), (12, 36, 5, 6), (36, 62, 1, 5)), 'working_loop': chain_(look((0, 84, 4, 5), (20, 56, 1, 7)), add_(wob=lambda k: dict(tl=9 * S(TAU * k / 84 * 4)))), 'working_pst': look((0, 26, FIERCE, 5), (26, 44, 4, TEETH), (44, 59, 5, 1))},
    'anim_restrain_creature': {'capture': chain_(look((0, 10, 1, 1), (10, 40, 5, 1), (64, 79, 5, 6)), startle(50), add_(10, 16, 34, 40, wob=lambda k: dict(tl=12 * S(k * .5)))), 'pickup': look((0, 4, 1, 5), (4, 15, 4, TEETH)), 'floor_floor_1_0_loop': chain_(LUG, sweat(2)), 'idle_default': chain_(LUG, look((22, 34, 4, WAVY)), sweat(4), shake(0, 41, 1., TAU / 41 * 9)),
                               'place': chain_(look((0, 4, 4, TEETH), (4, 13, 6, 6)), sigh(4, .8)), 'release': chain_(look((0, 7, 1, 1), (32, 45, 5, 6)), startle(9, 24), hearts(34))},
    'anim_equip_clothing': {'working_pre': look((0, 12, 1, 1)), 'working_loop': look((0, 1, 5, 1)), 'working_pst': chain_(look((4, 28, 5, SCREAM), (28, 39, 5, 6)), perk(4, 9, 28, 36), hearts(8, 14))},
    'door_poi': {'working_pre': look((0, 12, 1, 5), (12, 37, 4, TEETH)), 'working_loop': chain_(look((0, 75, 4, TEETH)), effort(3, 0., .6, False)), 'working_pst': look((0, 20, 5, 6), (20, 51, 5, 1))},
    'doorknock': {'knocking_pre': look((0, 19, 1, 1)), 'knocking_loop': chain_(look((0, 26, 1, 8)), add_(wob=lambda k: dict(tl=9 * S(TAU * k / 26 * 2)))), 'knocking_pst': look((0, 18, 5, 1)), 'answer': chain_(look((4, 38, 1, 8), (18, 22, 2, 8), (38, 104, 5, 6), (104, 114, 5, 1)), perk(36, 44, 98, 108), hearts(48), add_(38, 46, 96, 106, wob=lambda k: dict(tl=11 * S(k * .4))))},
    'locker': {'working_pre': look((0, 6, STAR, 6)), 'working_loop': groove(2, 0., 3., 16.), 'working_pst': look((0, 19, 5, 1))},
    'zipper_locker': {'working_pre': chain_(look((0, 2, STAR, 6)), hold(RUMMAGE, 16, 23, sides='f')), 'working_loop': chain_(groove(2, 0., 3., 16.), hold(RUMMAGE, sides='f', wob=lambda k: dict(fy=14 * S(TAU * k / 32 * 4), fx=5 * S(TAU * k / 32 * 4 + 1.2) - 4.7))), 'working_pst': chain_(look((14, 19, 5, 1)), hold(RUMMAGE, 0, 0, 1, 7, 'f'))},
    'gravitas_container': {'working_pre': look((0, 5, STAR, 6)), 'working_loop': chain_(sway(18, 2.5, 9.), peek((70, 100), (180, 214), (270, 296), (800, 830)), look((330, 420, STAR, 6), (420, 500, 5, 1), (500, 580, STAR, 1), (580, 660, 5, 6), (660, 760, STAR, 6)), hearts(350, 520, 700)),
                           'working_pst': chain_(look((9, 22, STAR, 6), (22, 48, 5, 7), (48, 62, 4, 5), (62, 92, 5, 6)), hearts(66))},
    'gravitas_morb_tank': {'reveal_working_pre': look((0, 12, 1, 5)), 'reveal_working_loop': groove(2, 0., 3., 13.), 'reveal_working_pst': chain_(look((10, 24, STAR, 6), (24, 66, 1, 1), (66, 94, 5, 1))), 'working_pre': look((0, 14, 1, 1), (14, 52, 5, 1), (24, 30, 2, 8)), 'working_loop': chain_(sway(4, 2.5, 10.), peek((60, 84), (160, 182))), 'working_pst': chain_(peek((108, 130)), look((178, 204, STAR, 6), (204, 211, 5, 1)), hearts(182))},
    'portal': {'portalbirth': dazed(74, 100, 112), 'portalbirth_1': dazed(46, 57, 62), 'portalbirth_2': dazed(32, 50, 58), 'portalbirth_3': dazed(46, 56, 66)}}
W, R = 'working_loop', 'reveal_working_loop'
LINKS = {**{n: {'interacts': ('stand', 'calling_loop'), 'working_pre': ('stand', W), 'working_pst': (W, 'stand'), 'wipe_brow': STILL_} for n in ('rancherstation', 'rancherstation_aquatic')}, 'milking_station': {'MISC': None}, 'fishrelocator': {'working_pre': STILL_},
         'anim_restrain_creature': {'capture': STILL_, 'pickup': ('stand', 'floor_floor_1_0_loop'), 'place': ('idle_default', 'stand'), 'release': STILL_}, 'anim_equip_clothing': {'working_pre': ('stand', W), W: OWN, 'working_pst': (W, 'stand')},
         'doorknock': {'knocking_pre': ('stand', 'knocking_loop'), 'knocking_pst': ('knocking_loop', 'stand'), 'answer': STILL_}, 'gravitas_morb_tank': {'reveal_working_pre': ('stand', R), 'reveal_working_pst': (R, 'stand'), 'working_pre': ('stand', W), 'working_pst': (W, 'stand')},
         'portal': {k: ('own', 'stand') for k in ('portalbirth', 'portalbirth_1', 'portalbirth_2', 'portalbirth_3')}}
FREE = ('anim_restrain_creature', 'anim_equip_clothing', 'doorknock')
NAMES = list(ACTS)


@functools.lru_cache(None)
def build(name): return make(name, ACTS[name], LINKS.get(name), name in FREE)


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    return {(file_of(n), k): v for n in NAMES for k, v in build(n).items()}
