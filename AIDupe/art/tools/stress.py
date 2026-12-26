"""单独设计的动作：压力和崩溃（尖叫、大哭、暴怒、砸东西、排泄、自私、各种崩溃的前兆、够不着东西时急得跳脚）。

只做游戏会播放的：anim_pyro、anim_restrain_attacker、anim_restrain_victim 和三个前兆的水里版本在游戏代码里找不到。
anim_interacts_lonely_dupe 是遗迹里那位隐士专用的，她不会用到。拼装流程见 play.py 的 make()。"""
import functools
from play import *

MOUTH_SHUT = dict(nx=26., ny=-150., nl=38., nu=40., nb=1., nf=1, fx=44., fy=-146., fl=36., fu=38., fb=-1., ff=1)  # 两手捂着嘴
STUFF = dict(nx=8., ny=-140., nl=36., nu=42., nb=1., nf=0, fx=44., fy=-138., fl=34., fu=38., fb=-1., ff=0)  # 两手往嘴里塞东西
RUBS = {**CHEEKS, 'nf': 0, 'ff': 0, 'ny': -184., 'fy': -183.}
CLAWS = dict(nx=-86., ny=-150., nl=42., nu=44., nb=-1., nf=2, fx=110., fy=-148., fl=42., fu=42., fb=1., ff=2)  # 张牙舞爪
NO_TEARS = without('crying_fx', 'crying_fx_splash', 'drips_fx')
RAGE = lambda n, a=0: chain_(look((a, n, FIERCE, TEETH)), add_(er=9., el=-9., wob=lambda k: dict(tl=14 * S(TAU * k / 16))))
FUME = lambda k: dict(ny=4 * S(TAU * k / 8), fy=-4 * S(TAU * k / 8))


def rub_(rate, amp=5.): return lambda k: dict(nx=amp * S(k * rate), ny=amp * C(k * rate), fx=-amp * S(k * rate), fy=amp * C(k * rate))


def sob(beats, amp=1.):
    """一抽一抽地哭：肩膀耸，头跟着点。"""
    def f(q, n):
        for k, p in enumerate(q): u = max(0., S(TAU * k / n * beats)); bump(p, sq=-.025 * u * amp, hy=-3 * u * amp, hr=2.5 * S(TAU * k / n * beats / 2) * amp if beats % 2 == 0 else 0., ah=6 * u * amp)
    return f


def fountain(n, every=7, a=0):
    """大哭：两股眼泪一直往两边洒。"""
    return fx(*[(TEAR, t, t + 18, (-44, 50)[i % 2], -14, (-30, 30)[i % 2], 26, 1., (24, -24)[i % 2]) for i, t in enumerate(range(a, n, every))])


def out_of_reach(kick): return {  # 高处用拳头捶，低处用脚踢，只有手脚的位置不同，跟着原版走
    'working_pre': chain_(look((0, 12, FIERCE, TEETH), (12, 40, FIERCE, SCREAM), (40, 48, 4, TEETH), (48, 66, 4, TEETH)), anger(12, 44), startle(14), shake(24, 46, 2.), calm(.75)),
    'working_loop': chain_(look((108, 132, 4, TEETH)), startle(*kick), sweat(110)), 'working_pst': chain_(look((14, 20, FIERCE, TEETH)))}


LAP = dict(fx=34., fy=-78., fl=36., fu=42., fb=-1., ff=1, fup=1)  # 坐着生闷气，一只手搭在腿上
ACTS = {
    'anim_banshee': {'working_pre': chain_(calm(.55), look((3, 9, 1, WAVY), (9, 32, FIERCE, TEETH), (32, 42, TEARY, WAVY), (42, 51, 4, 7), (47, 51, 4, SCREAM)), hold(CHEEKS, 34, 43), shake(10, 50, 2.), perk(40, 48, A, A), sweat(12, 28)),
                     'working_loop': chain_(calm(.5), look((0, 32, 4, SCREAM)), hold(CHEEKS, wob=lambda k: dict(ny=3 * S(TAU * k / 8), fy=-3 * S(TAU * k / 8))), perk(0, 0, A, A), shake(0, 32, 2.4, TAU / 32 * 9), add_(wob=lambda k: dict(sq=.03 * S(TAU * k / 32 * 3), tl=20 + 12 * S(TAU * k / 32 * 3), hs=.05 * S(TAU * k / 32 * 6))), at_mouth(0, 'fx_circle', 'fx_line_paint')),
                     'working_pst': chain_(calm(.5), look((0, 4, 4, SCREAM), (4, 12, TEARY, 6), (12, 21, 6, 5)), hold(CHEEKS, 0, 0, 4, 12), perk(0, 0, 3, 10), sigh(6, .9))},
    'anim_break': {'working_pre': RAGE(6), 'working_loop': chain_(startle(16, 47, 79), add_(wob=lambda k: dict(tl=10 * S(TAU * k / 88 * 6)))), 'working_pst': RAGE(7)},
    'anim_cry': {'working_pre': chain_(NO_TEARS, calm(.8), look((8, 26, 6, WAVY), (26, 57, TEARY, WAVY), (34, 37, 2, WAVY)), droop(10, 26, A, A), shake(36, 57, 1.2), tears(36, 44)),
                 'working_loop': chain_(NO_TEARS, look((0, 56, 4, SCREAM), (22, 34, TEARY, WAVY)), droop(0, 0, A, A), sob(4), fountain(56, 7)),
                 'working_pst': chain_(NO_TEARS, calm(.6), look((0, 6, TEARY, WAVY), (6, 30, 4, WAVY), (30, 44, TEARY, 5), (44, 52, 2, 5), (52, 61, 6, 5)), hold(RUBS, 4, 11, 26, 36, wob=rub_(.55)), droop(0, 0, 44, 58), tears(0, 6), sigh(38, .9))},
    'anim_rage': {'idle_pre': look((0, 7, 4, TEETH), (7, 10, FIERCE, TEETH)), 'idle_default': chain_(RAGE(16), anger(0, 17)), 'idle_pst': chain_(look((0, 2, FIERCE, TEETH), (2, 9, 4, TEETH), (9, 17, 6, 5)), sigh(4, .8)),
                  'rage_pre': chain_(calm(.6), look((0, 12, FIERCE, TEETH), (12, 30, 4, SCREAM)), shake(3, 30, 1.8), perk(10, 14, A, A), on_head('yell_lines', dx=8.)), 'rage_loop': chain_(calm(.6), look((0, 9, 4, SCREAM)), perk(0, 0, A, A), shake(0, 9, 2., TAU / 9 * 3), on_head('yell_lines', dx=8.)), 'rage_pst': chain_(calm(.6), look((0, 5, 4, SCREAM), (5, 7, FIERCE, TEETH)), on_head('yell_lines', dx=8.)),
                  'walk_pre': RAGE(4), 'walk_loop': RAGE(16), 'walk_pst': RAGE(11)},
    'anim_expel': {'working_pre': look((0, 6, 1, 5), (6, 12, TEARY, TEETH)), 'working_loop': chain_(look((0, 48, 4, WAVY), (18, 30, TEARY, TEETH)), shake(0, 48, 1.8, TAU / 48 * 12), sweat(4, 26), droop(0, 0, A, A)), 'working_pst': chain_(look((0, 7, 4, WAVY), (7, 26, 5, 8), (26, 42, 5, 6), (42, 45, 5, 1)), sigh(9, 1.), droop(0, 0, 4, 12), perk(24, 30, 38, 44))},
    'anim_expel_swim': {'working_pre': look((0, 11, 1, 8), (11, 14, TEARY, TEETH)), 'working_loop': chain_(look((0, 48, 4, WAVY), (18, 30, TEARY, TEETH)), shake(0, 48, 1.8, TAU / 48 * 12), droop(0, 0, A, A)), 'working_pst': chain_(look((0, 5, 4, WAVY), (5, 26, 5, 8), (26, 38, 5, 6), (38, 62, 5, 1)), bubble_up(8, 14, 20))},
    'anim_selfish': {'working_pre': chain_(look((0, 10, 1, 5), (10, 23, 6, 7)), droop(8, 18, A, A), hold(LAP, 10, 20, sides='f')), 'working_loop': chain_(look((0, 90, 6, 7), (28, 31, 2, 7), (58, 74, 2, 7)), add_(er=-10., el=10., wob=lambda k: dict(tl=9 * max(0., S(TAU * k / 90 * 5)), hr=2 * S(TAU * k / 90))), hold(LAP, sides='f')), 'working_pst': chain_(look((0, 5, 6, 7), (5, 16, 2, 5), (16, 32, 6, 5)), droop(0, 0, 14, 26), sigh(6, .8), hold(LAP, 0, 0, 3, 13, 'f'))},
    'anim_interrupt_banshee': {'interrupt_banshee': chain_(calm(.6), look((0, 117, 1, SCREAM), (24, 36, DIZZY, WAVY), (60, 74, DIZZY, WAVY), (106, 112, 4, WAVY), (112, 117, 6, 5)), hold(CHEEKS, 4, 14, 100, 110), sway(3, 4., 12.), shake(8, 104, 1.6), sweat(18, 48, 78))},
    'anim_interrupt_binge_eat': {'interrupt_binge_eat': chain_(calm(.6), hold(STUFF, 3, 10, 58, 66, wob=lambda k: dict(ny=-7 * max(0., S(k * .55)), fy=-7 * max(0., S(k * .55 + 3.14)))), hold(BELLY, 60, 70, 100, 107), look((0, 6, 1, 6), (6, 62, 5, 7), (12, 17, 5, 6), (24, 29, 5, 6), (36, 41, 5, 6), (48, 53, 5, 6), (62, 84, DIZZY, 7), (84, 102, 4, WAVY), (102, 109, TEARY, 5)), gulp(5, 6, 60), droop(62, 72, 98, 107), sweat(66, 82))},
    'anim_interrupt_destructive': {'interrupt_destruct': chain_(calm(.6), look((4, 50, FIERCE, TEETH), (50, 60, FIERCE, SCREAM), (60, 102, 4, TEETH), (102, 144, 2, 8), (124, 144, 5, 1)), anger(8, 58), hold(FISTS, 6, 14, 46, 54, wob=lambda k: dict(ny=3 * S(k * 1.6), fy=-3 * S(k * 1.6))), hold(TEMPLES, 54, 62, 96, 106), shake(10, 98, 1.8), hold(CHEST, 100, 110, 136, 147), add_(106, 116, 126, 136, sq=-.03, hy=-2.), sigh(124, 1.), perk(8, 14, 56, 64), droop(62, 70, 96, 106))},
    'anim_interrupt_vomiter': {'interrupt_vomiter': chain_(calm(.6), hold(MOUTH_SHUT, 5, 12, 74, 80), look((3, 30, DIZZY, 7), (30, 76, 4, 7), (48, 54, TEARY, 7), (76, 84, 4, 7), (84, 118, 4, SCREAM), (118, 128, 5, 1)), sweat(10, 34, 58), shake(30, 82, 2.), droop(6, 14, 76, 84), at_mouth(84, 'burplinefx', 'burpbubble', src=(110, -250)))},
    'anim_out_of_reach_binge_eat': {'working_pre': look((0, 7, 1, 6), (7, 14, TEARY, WAVY)), 'working_loop': chain_(calm(.65, 44, 52, 136, 146), look((0, 46, TEARY, WAVY), (12, 24, TEARY, 6), (46, 140, 4, SCREAM), (76, 90, TEARY, WAVY), (140, 149, TEARY, WAVY)), droop(0, 0, A, A), shake(48, 138, 1.6), tears(50, 62, 74, 92, 104, 116), sob(8, .7)), 'work_pst': chain_(look((0, 7, TEARY, WAVY), (7, 17, 6, 5)), droop(0, 0, 8, 15))},
    'anim_out_of_reach_destructive_high': out_of_reach((44, 78, 90)), 'anim_out_of_reach_destructive_low': out_of_reach((44, 78, 90))}
I_ = 'idle_default'
LINKS = {'anim_break': {'working_pre': ('own', 'working_loop'), 'working_pst': ('working_loop', 'own')}, 'anim_out_of_reach_binge_eat': {'work_pst': ('working_loop', 'stand')}, 'anim_out_of_reach_destructive_high': {'working_pre': ('own', 'working_loop'), 'working_pst': ('working_loop', 'own')},
         'anim_rage': {'idle_pre': ('stand', I_), 'idle_pst': (I_, 'stand'), 'rage_pre': (I_, 'rage_loop'), 'rage_pst': ('rage_loop', I_), 'walk_pre': (I_, 'walk_loop'), 'walk_pst': ('walk_loop', I_)},
         **{f'anim_interrupt_{a}': {f'interrupt_{b}': STILL_} for a, b in (('banshee', 'banshee'), ('binge_eat', 'binge_eat'), ('destructive', 'destruct'), ('vomiter', 'vomiter'))}}
LINKS['anim_out_of_reach_destructive_low'] = LINKS['anim_out_of_reach_destructive_high']
NAMES = list(ACTS)


@functools.lru_cache(None)
def build(name): return make(name, ACTS[name], LINKS.get(name), True)


@functools.lru_cache(None)
def clips():
    """{(文件, 动作名): [每帧元素]}"""
    return {(file_of(n), k): v for n in NAMES for k, v in build(n).items()}
