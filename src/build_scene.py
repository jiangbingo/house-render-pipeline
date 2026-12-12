"""blender -b --python src/build_scene.py -- [--interior on|off] [--save output/scene.blend]

从 data/ 重建整场景并打印各集合对象数；可存 .blend 供交互检查。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl_common import after_dashdash, bootstrap, load_json, run_main  # noqa: E402

import bpy  # noqa: E402

from hrp import geom, scene  # noqa: E402
from hrp.config import load  # noqa: E402


def collection_counts():
    rows = []
    for col in sorted(bpy.data.collections, key=lambda c: c.name):
        if col.name.startswith('House'):
            rows.append((col.name, len(col.all_objects)))
    return rows


def main():
    ap = bootstrap('build scene from data')
    ap.add_argument('--interior', choices=['on', 'off'], default='on')
    ap.add_argument('--walls', choices=['on', 'off'], default='on')
    ap.add_argument('--save', default='')
    args = ap.parse_args(after_dashdash())
    H = load(os.path.join(args.data, 'house.json'))
    data = load_json(args.data, 'interior.json') if args.interior == 'on' else None
    scene.build(H, data, interior=data is not None, walls=args.walls == 'on')
    for name, count in collection_counts():
        print(f'  {name:<34} {count:>5}')
    print('OBJECTS', len(bpy.data.objects))
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save), compress=True)
        print('SAVED', args.save)


if __name__ == '__main__':
    run_main(main)
