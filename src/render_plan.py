"""blender -b --python src/render_plan.py

每层出一张正射俯视平面校核图 → output/full/plans/plan_<层>.png。
做法：在剖切高度给每个与剖面相交的网格盖一片同材质薄片，相机贴在剖面之上，更高的部分全被裁掉。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl_common import after_dashdash, bootstrap, load_json, run_main  # noqa: E402

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from hrp import render, scene  # noqa: E402
from hrp.cameras import add_camera  # noqa: E402
from hrp.config import load  # noqa: E402

CUT_HEIGHT = 1.4
CAP_THICKNESS = 0.02
CAP_CLEARANCE = 0.03
MARGIN = 1.6


def cut_cap(ob, cut_y):
    """与剖面相交的对象 → 在剖面处盖一片同网格、同材质的薄片（按对象自己的变换缩到极薄）"""
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    if not pts[0].y < cut_y < max(p.y for p in pts):
        return None
    loc, rot, scale = ob.matrix_world.decompose()
    local = [Vector(c).y for c in ob.bound_box]
    span = max(local) - min(local)
    cap = bpy.data.objects.new(f'cut_{ob.name}', ob.data)
    cap.rotation_euler = rot.to_euler()
    cap.scale = (scale.x, CAP_THICKNESS / span, scale.z)
    middle = (max(local) + min(local)) / 2
    cap.location = (loc.x, cut_y + CAP_THICKNESS / 2 - middle * cap.scale.y, loc.z)
    bpy.context.scene.collection.objects.link(cap)
    return cap


def workbench(scn):
    scn.render.engine = 'BLENDER_WORKBENCH'
    shading = scn.display.shading
    shading.light, shading.color_type, shading.show_shadows = 'FLAT', 'MATERIAL', False
    shading.show_object_outline, shading.background_type = True, 'VIEWPORT'
    shading.background_color = (1, 1, 1)
    scn.view_settings.view_transform = 'Standard'


def main():
    ap = bootstrap('render orthographic floor plans')
    args = ap.parse_args(after_dashdash())
    H = load(os.path.join(args.data, 'house.json'))
    interior = load_json(args.data, 'interior.json')
    scn = scene.build(H, interior, interior=True)
    scn.render.resolution_x, scn.render.resolution_y = 1400, 1400
    x_mid, z_mid, span = H.W / 2, H.Z_FR / 2, max(H.W, H.Z_FR) + MARGIN
    workbench(scn)
    for level, floor in interior['floors'].items():
        caps = [c for c in (cut_cap(ob, floor['floor'] + CUT_HEIGHT) for ob in bpy.data.objects if ob.type == 'MESH') if c]
        camera_y = floor['floor'] + CUT_HEIGHT + CAP_CLEARANCE
        camera = add_camera(f'plan_{level}', (x_mid, camera_y, z_mid), (x_mid, camera_y - 1, z_mid), 50, up_hint=(0, 0, -1))
        camera.data.type, camera.data.ortho_scale, camera.data.clip_start = 'ORTHO', span, CAP_CLEARANCE - CAP_THICKNESS
        print('PLAN', level, len(caps), 'caps', round(render.still(scn, camera, os.path.join(args.out, 'full', 'plans', f'plan_{level}.png')), 2), 's')
        for cap in caps:
            bpy.data.objects.remove(cap, do_unlink=True)


if __name__ == '__main__':
    run_main(main)
