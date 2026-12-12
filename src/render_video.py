"""blender -b --python src/render_video.py -- --seq orbit360|walk_f1|all [--engine CYCLES|EEVEE]

按 sequences.json 逐帧摆相机与曝光 → 渲染帧序列（可续渲）→ ffmpeg 合成 output/video/<序列>.mp4。"""
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl_common import after_dashdash, bootstrap, load_json, run_main, write_json  # noqa: E402

import bpy  # noqa: E402

from hrp import lighting, render, scene  # noqa: E402
from hrp.cameras import add_camera, place  # noqa: E402
from hrp.config import load  # noqa: E402
from hrp.path import orbit_pose, walk_poses  # noqa: E402

EYE_HEIGHT = 1.55


def poses_for(seq, interior):
    if seq['kind'] == 'orbit':
        step = 2 * math.pi / seq['frames']
        return [orbit_pose(seq['target'], seq['radius'], seq['height'], i * step) + (None,) for i in range(seq['frames'])]
    floor = interior['floors'][seq['level']]['floor']
    waypoints = [(x, floor + EYE_HEIGHT + ground, z, ev) for x, z, ground, ev in seq['path']]
    return walk_poses(waypoints, seq['frames'], seq.get('pitch', -3))


def render_sequence(name, seq, interior, args):
    needs_interior = seq['lighting'] == 'interior'
    scn = scene.build(HOUSE, interior, interior=needs_interior)
    lighting.apply(seq['lighting'], interior)
    engine = render.setup(scn, 'draft', args.engine, size=seq['size'])
    scn.cycles.samples = seq['samples']
    poses = poses_for(seq, interior)
    camera = add_camera(name, poses[0][0], poses[0][1], seq['lens'])
    scn.camera = camera
    base_ev = scn.view_settings.exposure

    def place_frame(f):
        eye, look, ev = poses[f - 1]
        place(camera, eye, look)
        scn.view_settings.exposure = base_ev + (ev or 0.0)

    frame_dir = os.path.join(args.out, 'full', 'frames', name)
    # 几何数据一并入指纹：改数据后旧帧整体作废，杜绝新旧几何混剪
    geo = hashlib.sha1()
    for data_file in ('house.json', 'interior.json'):
        geo.update(open(os.path.join(args.data, data_file), 'rb').read())
    signature = hashlib.sha1(json.dumps([name, seq, args.engine, geo.hexdigest()], sort_keys=True).encode()).hexdigest()
    resume = render.prepare_frame_dir(frame_dir, signature)
    scn.frame_end = seq['frames']
    only = {int(f) for f in args.frames.split(',')} if args.frames else None
    seconds, rendered, skipped = render.animation(scn, frame_dir, place_frame, only)
    info = {'seconds': round(seconds, 1), 'rendered': rendered, 'skipped': skipped, 'resumed': resume,
            'per_frame': round(seconds / rendered, 2) if rendered else 0, 'frames': seq['frames'],
            'fps': seq['fps'], 'engine': engine, 'samples': seq['samples']}
    if only or args.skip_encode:
        return info
    mp4 = os.path.join(args.out, 'video', f'{name}.mp4')
    render.encode(frame_dir, mp4, seq['fps'])
    return dict(info, file=os.path.relpath(mp4, args.out))


def main():
    global HOUSE
    ap = bootstrap('render video sequences')
    ap.add_argument('--seq', default='all')
    ap.add_argument('--engine', default='CYCLES', choices=['CYCLES', 'EEVEE'])
    ap.add_argument('--frames', default='', help='只渲指定帧（逗号分隔，校准用；不合成视频）')
    ap.add_argument('--skip-encode', action='store_true')
    args = ap.parse_args(after_dashdash())
    HOUSE = load(os.path.join(args.data, 'house.json'))
    interior = load_json(args.data, 'interior.json')
    sequences = load_json(args.data, 'sequences.json')['sequences']
    timing = {}
    for name in (list(sequences) if args.seq == 'all' else args.seq.split(',')):
        timing[name] = render_sequence(name, sequences[name], interior, args)
        print('VIDEO', name, timing[name])
    write_json(timing, os.path.join(args.out, 'full', '_timing_video.json'))


if __name__ == '__main__':
    run_main(main)
