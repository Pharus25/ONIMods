"""所有单独设计的动作。每个脚本开一个进程同时算，约 10 秒；一个一个算要半分钟。新加的动作脚本写进 ALL。"""
import importlib
from concurrent.futures import ProcessPoolExecutor

ALL = 'motion daily work climb jump operate moods life swim tube emotes medic play stress ranch rest'.split()


def one(name): return importlib.import_module(name).clips()


def clips():
    """{(文件, 动作名): [每帧元素]}。调用它的脚本要有 if __name__ == '__main__'。"""
    with ProcessPoolExecutor(len(ALL)) as ex: return {k: v for d in ex.map(one, ALL) for k, v in d.items()}
