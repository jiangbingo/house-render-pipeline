"""Blender 无头入口共用：把 src 加入 sys.path、解析 `--` 之后的参数、定位仓库根。"""
import argparse
import json
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def bootstrap(description):
    sys.path.insert(0, os.path.join(ROOT, 'src'))
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument('--data', default=os.path.join(ROOT, 'data'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'output'))
    return ap


def load_json(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as fh:
        return json.load(fh)


def write_json(data, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)


def after_dashdash():
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def run_main(fn):
    """Blender 把脚本未捕获异常吞成退出码 0，统一转成非零退出，管线闸门才拦得住崩溃。"""
    try:
        fn()
    except SystemExit:
        raise
    except BaseException:
        traceback.print_exc()
        sys.exit(1)
