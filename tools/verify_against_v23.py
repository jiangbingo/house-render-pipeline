"""移植等价性校验：把 v2.3 场景脚本的建造函数与 hrp.scene.build（关室内）各建一遍，逐对象比对世界包围盒。

用法：
  blender -b --python tools/verify_against_v23.py -- --legacy <路径>/house_scene_v2.py [--out output/equivalence.json]

v2.3 脚本属个人产线、不入本仓库；本工具只在校验机上需要它。包围盒按 1 cm 量化后比较多重集。
"""
import argparse
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from hrp import scene  # noqa: E402
from hrp.config import load  # noqa: E402

QUANTUM = 100
LEGACY_ONLY = ('core-f1', 'core-f2')  # v2.3 的占位内核，本管线以真实室内替代


def snapshot(exclude=()):
    bpy.context.view_layer.update()
    rows = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.name in exclude:
            continue
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        lo = [round(min(p[i] for p in pts) * QUANTUM) for i in range(3)]
        hi = [round(max(p[i] for p in pts) * QUANTUM) for i in range(3)]
        rows.append(tuple(lo + hi))
    return sorted(rows)


def build_legacy(path):
    spec = importlib.util.spec_from_file_location('house_scene_v2', path)
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    legacy.FINISH, legacy.SHOW_WALLS = 'eps', True
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    legacy.build_materials()
    for step in ('build_site', 'build_plinth_floors', 'build_ext_walls', 'build_attic_band', 'build_roof', 'build_finish_bands',
                 'build_porch', 'build_balconies', 'build_east_access', 'build_doors_pipes', 'build_ac_platform'):
        getattr(legacy, step)()
    return snapshot(LEGACY_ONLY)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--legacy', required=True)
    ap.add_argument('--out', default=os.path.join(ROOT, 'output', 'equivalence.json'))
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    legacy = build_legacy(args.legacy)
    scene.build(load(os.path.join(ROOT, 'data', 'house.json')), None, interior=False)
    mine = snapshot()
    only_legacy, only_mine = sorted(set(legacy) - set(mine)), sorted(set(mine) - set(legacy))
    report = {'legacy_objects': len(legacy), 'pipeline_objects': len(mine), 'quantum_m': 1 / QUANTUM,
              'identical': legacy == mine, 'legacy_only': only_legacy[:10], 'pipeline_only': only_mine[:10]}
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"EQUIVALENCE objects legacy={len(legacy)} pipeline={len(mine)} identical={legacy == mine}")
    for row in only_legacy[:6]:
        print('  legacy only ', [round(v / QUANTUM, 3) for v in row])
    for row in only_mine[:6]:
        print('  pipeline only', [round(v / QUANTUM, 3) for v in row])


if __name__ == '__main__':
    main()
