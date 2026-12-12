"""blender -b --python src/audit_model.py -- [--out output]

对建好的场景实测尺寸并逐条比对设计值；写 output/audit.json，任一 FAIL 以退出码 1 结束，管线据此止步。"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl_common import after_dashdash, bootstrap, load_json, run_main, write_json  # noqa: E402

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from hrp import geom, scene  # noqa: E402
from hrp.config import SLAB_BOTTOM, load  # noqa: E402
from hrp.exterior import AC_WALL_END  # noqa: E402

TOL = 0.01


def bounds(objs):
    pts = [ob.matrix_world @ Vector(corner) for ob in objs for corner in ob.bound_box]
    return tuple(min(p[i] for p in pts) for i in range(3)), tuple(max(p[i] for p in pts) for i in range(3))


def extent(objs, axis):
    lo, hi = bounds(objs)
    return hi[axis] - lo[axis]


def top_of(ob):
    return bounds([ob])[1][1]


def axis_range(objs, axis):
    lo, hi = bounds(objs)
    return round(lo[axis], 3), round(hi[axis], 3)


def walls(level):
    return [ob for ob in geom.layer('House/Envelope/Walls').objects if ob.get('level') == level]


def opening_codes():
    codes = {ob['op_id']: ob['code'] for ob in scene.objects(role='glass') + scene.objects(role='door')}
    return dict(Counter(codes.values()))


def stair_checks(interior):
    stair = interior['stair_summary']
    floor = interior['floors']['F1']['floor']
    treads = scene.objects(role='tread')
    tops = sorted(round(top_of(ob), 4) for ob in treads + scene.objects(role='landing'))
    risers = [b - a for a, b in zip([floor] + tops, tops + [3.2])]
    deviation = max(abs(r - stair['riser_h']) for r in risers)
    return [
        ('楼梯踏步数 = 级数 − 2（首末级落在地面/楼面）', stair['risers'] - 2, len(treads), 0),
        ('楼梯顶踏步标高 ≈ 二层地面 − 一个踢面', round(3.2 - stair['riser_h'], 4), tops[-1] if tops else None, TOL),
        ('各级踢面与名义踢面高的最大偏差', 0.0, round(deviation, 4), 0.001),
        ('首级踢面高', round(stair['riser_h'], 4), round(tops[0] - floor, 4) if tops else None, 0.001),
    ]


def checks_for(H, interior):
    base = scene.objects(role='plinth')
    slabs = scene.objects(role='slab')
    roof = scene.objects(role='roof')
    f1_walls, f2_walls = walls('F1'), walls('F2')
    sw = [ob for ob in f1_walls if ob.get('part') == 'sw']
    ac = H.raw['ac_platform']
    schedule = {k: v for k, v in H.raw['schedule'].items() if k != 'note'}
    built = opening_codes()
    rows = [
        ('面宽 = 外墙外皮东西向', H.W, extent(f1_walls + f2_walls, 0), TOL),
        ('北墙外皮 z = 0', 0.0, bounds(f1_walls)[0][2], TOL),
        ('弓形窗前沿（条带居中于设计线，外皮 = 前沿 + 半厚）', round(H.BOW_FRONT + (H.T_EXT - 0.10) / 2, 3),
         bounds(f1_walls + f2_walls)[1][2], TOL),
        ('主脊标高', H.Y_RIDGE, bounds(roof)[1][1], TOL),
        ('檐口标高', H.Y_EAVE, bounds(roof)[0][1], TOL),
        ('室外地坪', H.Y_GROUND, bounds(base)[0][1], TOL),
        ('一层墙顶 = 二层板底', H.Y_F2 + SLAB_BOTTOM, bounds(f1_walls)[1][1], TOL),
        ('二层墙顶 = 阁楼板底', H.Y_ATT + SLAB_BOTTOM, bounds(f2_walls)[1][1], TOL),
        ('入户门洞宽 DM1824', H.raw['openings']['f1_sp'][0]['w'], extent(scene.objects(role='door'), 0), TOL),
        ('一层西南段南墙 x 范围（0 → 中段西界）', [0.0, H.MID_X0], list(axis_range(sw, 0)), TOL),
        ('一层西南段南墙 Ⓑ 线埋深', [round(H.ZS - H.T_EXT / 2, 3), round(H.ZS + H.T_EXT / 2, 3)], list(axis_range(sw, 2)), TOL),
        ('阳台板进深（轴 Ⓒ → 前沿）', [H.Z_C, H.Z_FR], list(axis_range(scene.objects(role='balcony_slab'), 2)), TOL),
        ('空调板板顶', ac['top'], max(top_of(ob) for ob in scene.objects(role='ac_slab')), TOL),
        ('空调板挑出范围', [ac['z0'], -AC_WALL_END], list(axis_range(scene.objects(role='ac_slab'), 2)), TOL),
    ]
    rows.append(('楼板板底标高（两层）', sorted([round(H.Y_F2 + SLAB_BOTTOM, 2), round(H.Y_ATT + SLAB_BOTTOM, 2)]),
                 sorted({round(bounds([s])[0][1], 2) for s in slabs}), 0))
    rows.append(('外门窗逐樘编号计数 = 洞口表汇总', schedule, dict(sorted(built.items())), 0))
    rows += stair_checks(interior)
    for level, floor in interior['floors'].items():
        floors = scene.objects(role='floor', level=level)
        rows.append((f'{level} 房间地面数', len(floor['rooms']), len(floors), 0))
        parts = scene.objects(role='partition', level=level)
        lo, hi = bounds(parts)
        inside = lo[0] >= -TOL and hi[0] <= H.W + TOL and lo[2] >= -TOL and hi[2] <= H.ZS_OUT + TOL
        rows.append((f'{level} 内墙落在建筑外皮以内', True, inside, 0))
    return rows


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def matches(expected, measured, tol):
    if is_number(expected) and is_number(measured):
        return abs(expected - measured) <= tol
    if isinstance(expected, list) and isinstance(measured, list) and expected and is_number(expected[0]):
        return len(expected) == len(measured) and all(abs(a - b) <= tol for a, b in zip(expected, measured))
    return expected == measured


def evaluate(rows):
    return [{'name': name, 'expected': expected, 'measured': measured, 'tol': tol,
             'pass': bool(matches(expected, measured, tol))} for name, expected, measured, tol in rows]


def main():
    ap = bootstrap('audit built scene')
    args = ap.parse_args(after_dashdash())
    H = load(os.path.join(args.data, 'house.json'))
    interior = load_json(args.data, 'interior.json')
    scene.build(H, interior, interior=True)
    results = evaluate(checks_for(H, interior))
    write_json({'pass': all(r['pass'] for r in results), 'objects': len(bpy.data.objects), 'checks': results},
               os.path.join(args.out, 'audit.json'))
    for r in results:
        print(f"  [{'PASS' if r['pass'] else 'FAIL'}] {r['name']}: 期望 {r['expected']} 实测 {r['measured']}")
    print('AUDIT', 'PASS' if all(r['pass'] for r in results) else 'FAIL')
    if not all(r['pass'] for r in results):
        raise SystemExit(1)


if __name__ == '__main__':
    run_main(main)
