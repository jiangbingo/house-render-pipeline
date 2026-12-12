"""blender -b --python src/render_stills.py -- [--group day|night|interior|all] [--quality draft|preview|final] [--only a,b]

按 cameras.json 出静帧到 output/full/stills/<机位>.png，并记录单张耗时。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl_common import after_dashdash, bootstrap, load_json, run_main, write_json  # noqa: E402

import bpy  # noqa: E402

from hrp import geom, lighting, render, scene  # noqa: E402
from hrp.cameras import add_camera, resolve  # noqa: E402
from hrp.config import load  # noqa: E402

GROUP_ORDER = ('day', 'interior', 'night')  # 夜景会换玻璃材质，必须最后出


def set_hidden(paths, hidden):
    for path in paths:
        geom.layer(path).hide_render = hidden


def room_index(interior):
    return {room['name']: (floor['floor'], room['rect'])
            for floor in interior['floors'].values() for room in floor['rooms']}


def main():
    ap = bootstrap('render stills from cameras.json')
    ap.add_argument('--group', default='all')
    ap.add_argument('--quality', default='preview', choices=sorted(render.QUALITY))
    ap.add_argument('--only', default='')
    ap.add_argument('--engine', default='CYCLES', choices=['CYCLES', 'EEVEE'])
    args = ap.parse_args(after_dashdash())
    H = load(os.path.join(args.data, 'house.json'))
    interior = load_json(args.data, 'interior.json')
    cameras = load_json(args.data, 'cameras.json')['cameras']
    groups = GROUP_ORDER if args.group == 'all' else (args.group,)
    only = set(filter(None, args.only.split(',')))
    timing, out_dir = {}, os.path.join(args.out, 'full', 'stills')
    for needs_interior in (False, True):
        scene.build(H, interior, interior=needs_interior)
        bpy.context.scene.render.resolution_percentage = 100
        for group in (g for g in groups if (g == 'interior') == needs_interior):
            _render_group(group, cameras, only, interior, out_dir, timing, args)
    write_json(timing, os.path.join(out_dir, f'_timing_{args.quality}.json'))


def _render_group(group, cameras, only, interior, out_dir, timing, args):
    todo = [(name, cam) for name, cam in cameras.items() if cam['group'] == group and (not only or name in only)]
    if not todo:
        return
    lighting.apply(group, interior)
    for name, cam in todo:
        engine = render.setup(bpy.context.scene, args.quality, args.engine)
        eye, look, lens, extra = resolve(cam, room_index(interior))
        set_hidden(extra['hide'], True)
        camera = add_camera(name, eye, look, lens, shift_y=extra['shift_y'])
        seconds = round(render.still(bpy.context.scene, camera, os.path.join(out_dir, f'{name}.png')), 2)
        set_hidden(extra['hide'], False)
        timing[name] = {'group': group, 'seconds': seconds, 'engine': engine, 'label': cam['label']}
        print('STILL', name, timing[name])


if __name__ == '__main__':
    run_main(main)
