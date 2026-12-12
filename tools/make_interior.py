#!/usr/bin/env python3
"""从室内口径与 CAD 白模数据生成 data/interior.json（世界系：x 东 / y 上 / z 南，单位 m）。

用法：
  python3 tools/make_interior.py --spec interior_spec.json --white white.json --out data/interior.json

两份输入同为「轴线原点、mm/m」坐标，世界系 = 输入 + 0.07（见 spec.frame.to_v2_world）。
"""
import argparse
import json
import math
from pathlib import Path

WORLD_OFFSET_M = 0.07
BRICK_WALL_MIN_MM = 290
BAY_PIER_MIN_Y_MM = 10900
ADJACENT_GAP_MM = 40
BAY_AREA_MM = [4052, 10504, 8414, 11490]  # 弓形窗区在口径里无矩形：Ⓑ 线到轴 Ⓐ 墙内皮，随大厅铺木地板
FLUSH_TOL_MM = 1
SIMPLIFY_TOL_M = 0.004

FLOOR_TILE_KEYWORDS = ('浴', '卫', '马桶', '盥洗', '厨房', '阳台', '玄关', '过道')
BEDDING_KEYWORDS = ('pillow', 'mattress')
FABRIC_KEYWORDS = ('bolster', 'seat', 'back', 'sectional', 'bench', 'lounge')
CERAMIC_KEYWORDS = ('rim', 'bowl', 'shell', 'toilet', 'basin', 'sink', 'vanity top', 'countertop')
DARK_KEYWORDS = ('tv', 'washer', 'washing', 'appliance', 'shower')


def furniture_class(name):
    lowered = name.lower()
    if 'support' in lowered and 'table' not in lowered:
        return 'dark'
    if any(k in lowered for k in BEDDING_KEYWORDS):
        return 'bedding'
    if any(k in lowered for k in FABRIC_KEYWORDS):
        return 'fabric'
    if any(k in lowered for k in CERAMIC_KEYWORDS):
        return 'ceramic'
    if any(k in lowered for k in DARK_KEYWORDS):
        return 'dark'
    return 'wood'


def to_world_rect(rect_mm):
    return [round(v / 1000 + WORLD_OFFSET_M, 4) for v in rect_mm]


def is_shell_wall(box):
    x0, y0, x1, y1 = box
    is_brick = min(x1 - x0, y1 - y0) >= BRICK_WALL_MIN_MM
    is_bay_pier = y0 >= BAY_PIER_MIN_Y_MM
    return is_brick or is_bay_pier


def _overlap_retreat(a, b):
    """A 的某端面与 B 的远侧面共面、A 的该端整段落在 B 的跨度内并伸进 B 体 → (A 的该端下标, B 近侧面坐标)"""
    along, across = ((0, 2), (1, 3)) if a[2] - a[0] >= a[3] - a[1] else ((1, 3), (0, 2))
    a_lo, a_hi, c_lo, c_hi = a[along[0]], a[along[1]], a[across[0]], a[across[1]]
    b_lo, b_hi, d_lo, d_hi = b[along[0]], b[along[1]], b[across[0]], b[across[1]]
    if not (d_hi >= c_hi and c_lo >= d_lo):
        return None
    if abs(a_hi - b_hi) <= FLUSH_TOL_MM and b_lo < a_hi:
        return along[1], b_lo
    if abs(a_lo - b_lo) <= FLUSH_TOL_MM and b_hi > a_lo:
        return along[0], b_hi
    return None


def retreat_flush_ends(walls):
    """齐平端头回缩：共面重叠的两个墙盒互相自遮挡，正对看是纯黑竖条；回缩到相邻墙的近侧面即闭合转角。"""
    walls = [list(w) for w in walls]
    retreats = 0
    for a in walls:
        for b in walls:
            if a is b:
                continue
            hit = _overlap_retreat(a, b)
            if hit:
                a[hit[0]] = hit[1]
                retreats += 1
    return [w for w in walls if min(w[2] - w[0], w[3] - w[1]) > 0], retreats


def _adjacent(a, b):
    across = a[1] < b[3] and b[1] < a[3]
    along = min(abs(a[2] - b[0]), abs(b[2] - a[0])) <= ADJACENT_GAP_MM or a[0] < b[2] and b[0] < a[2]
    across_t = a[0] < b[2] and b[0] < a[2]
    along_t = min(abs(a[3] - b[1]), abs(b[3] - a[1])) <= ADJACENT_GAP_MM or a[1] < b[3] and b[1] < a[3]
    return across and along or across_t and along_t


def lintels(walls, openings):
    """落地洞口（门/推拉门/垭口）在墙盒表里是留空，需补上方过梁到板底；外墙门由外壳构建，不补。"""
    out = []
    for op in openings:
        is_internal = op['kind'] == 'opening' or any(_adjacent(op['rect'], w) for w in walls)
        if op['kind'] != 'window' and is_internal:
            out.append({'rect': to_world_rect(op['rect']), 'y0': op['sill'] + op['height'], 'code': op['id']})
    return out


def _step(x_range, z0, z1, top_mm, bottom_mm):
    return {'rect': to_world_rect([x_range[0], z0, x_range[1], z1]),
            'y0': round(bottom_mm / 1000, 4), 'y1': round(top_mm / 1000, 4), 'code': 'tread'}


def stair_boxes(stair, ceiling_m):
    tread, riser = stair['tread'], stair['riser']
    steps = []
    west, east = stair['flight_west'], stair['flight_east']
    for i in range(west['treads']):
        steps.append(_step(west['x'], west['y_start'] - tread * (i + 1), west['y_start'] - tread * i, riser * (i + 1), riser * i))
    for j in range(east['treads']):
        base = east['from'] * 1000
        steps.append(_step(east['x'], east['y_start'] + tread * j, east['y_start'] + tread * (j + 1),
                           base + riser * (j + 1), base + riser * j))
    landing = stair['landing_mid']
    steps.append({'rect': to_world_rect(landing['rect']), 'y0': landing['structural_level'], 'y1': landing['level'], 'code': 'landing'})
    steps.append({'rect': to_world_rect(stair['divider']), 'y0': 0.0, 'y1': ceiling_m, 'code': 'divider'})
    return steps


def perp_dist(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    if dx == 0 and dz == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    return abs(dz * p[0] - dx * p[1] + b[0] * a[1] - b[1] * a[0]) / math.hypot(dx, dz)


def rdp(points, tol):
    if len(points) < 3:
        return points
    dists = [perp_dist(p, points[0], points[-1]) for p in points]
    far = max(range(1, len(points) - 1), key=lambda i: dists[i])
    if dists[far] <= tol:
        return [points[0], points[-1]]
    return rdp(points[:far + 1], tol)[:-1] + rdp(points[far:], tol)


def simplify_ring(ring, tol=SIMPLIFY_TOL_M):
    pts = [(p[0] + WORLD_OFFSET_M, p[1] + WORLD_OFFSET_M) for p in ring]
    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < tol:
        pts = pts[:-1]
    if len(pts) < 5:
        return [[round(x, 3), round(z, 3)] for x, z in pts]
    i0 = min(range(len(pts)), key=lambda i: pts[i][0])
    i1 = max(range(len(pts)), key=lambda i: pts[i][0])
    lo, hi = min(i0, i1), max(i0, i1)
    simplified = rdp(pts[lo:hi + 1], tol)[:-1] + rdp(pts[hi:] + pts[:lo + 1], tol)[:-1]
    return [[round(x, 3), round(z, 3)] for x, z in simplified]


def point_in_ring(p, ring):
    inside = False
    for (x0, z0), (x1, z1) in zip(ring, ring[1:] + ring[:1]):
        if (z0 > p[1]) != (z1 > p[1]) and p[0] < (x1 - x0) * (p[1] - z0) / (z1 - z0) + x0:
            inside = not inside
    return inside


def group_shells(rings):
    """按奇偶包含深度分壳：偶数层为外环，其内一层为洞（L 形沙发 = 多个独立外壳）。"""
    depth = [sum(point_in_ring(r[0], o) for j, o in enumerate(rings) if j != i) for i, r in enumerate(rings)]
    shells = []
    for i, ring in enumerate(rings):
        if depth[i] % 2 == 0:
            shells.append([ring] + [rings[j] for j in range(len(rings)) if depth[j] == depth[i] + 1 and point_in_ring(rings[j][0], ring)])
    return shells


def furniture(parts):
    return [{'name': p['name'], 'class': furniture_class(p['name']),
             'shells': [[simplify_ring(ring) for ring in shell] for shell in group_shells(p['loops'])],
             'y0': round(p['y0'], 3), 'y1': round(p['y1'], 3)}
            for p in parts]


def _area(rect):
    return max(rect[2] - rect[0], 0) * max(rect[3] - rect[1], 0)


def _clip(a, b):
    """a 裁掉与 b 的重叠：保留 a 在 b 某一侧的非重叠条，四侧取面积最大者；被完全盖住返回 None。"""
    ix0, iy0, ix1, iy1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return a
    strips = ([a[0], a[1], ix0, a[3]], [ix1, a[1], a[2], a[3]], [a[0], a[1], a[2], iy0], [a[0], iy1, a[2], a[3]])
    best = max(strips, key=_area)
    return best if _area(best) > 0 else None


def clip_rooms(rooms):
    """口径里的开放区会互相压盖（茶台区/过厅、起居室/走廊）：后出现的房间裁掉与前面房间的重叠，
    免得两块地面共面闪烁。"""
    out = []
    for room in rooms:
        rect = list(room['rect'])
        for other in out:
            rect = _clip(rect, other['rect'])
            if rect is None:
                break
        if rect:
            out.append(dict(room, rect=rect))
    return out


def build_floor(spec_floor, white_floor):
    walls, retreats = retreat_flush_ends([b for b in spec_floor['wall_boxes'] if not is_shell_wall(b)])
    declared = [dict(r, rect=BAY_AREA_MM) if r['name'] == '弓形窗区' else r for r in spec_floor['rooms'] if r.get('rect') or r['name'] == '弓形窗区']
    rooms = clip_rooms(declared)
    return {
        'walls': [to_world_rect(b) for b in walls],
        'joints_retreated': retreats,
        'lintels': lintels(walls, spec_floor['openings']),
        'rooms': [{'name': r['name'], 'rect': to_world_rect(r['rect']),
                   'floor': 'tile' if any(k in r['name'] for k in FLOOR_TILE_KEYWORDS) else 'wood'} for r in rooms],
        'furniture': furniture(white_floor['cadFurnitureParts']),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--spec', required=True, type=Path)
    ap.add_argument('--white', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--f1-ceiling', type=float, default=3.05, help='一层板底（楼梯隔墙到板底）')
    args = ap.parse_args()
    spec = json.loads(args.spec.read_text())
    white = json.loads(args.white.read_text())
    stair = spec['stair']
    data = {
        'schema': 'hrp-interior/1',
        'meta': {'caliber': '2026-11-20 发图版施工图确定性提取（室内口径）', 'units': 'm',
                 'note': '墙盒/洞口/楼梯取自室内口径 spec；家具为 CAD 块级轮廓挤出，属方案级布置'},
        'floors': {
            'F1': {'floor': spec['levels']['F1_floor'], **build_floor(spec['floors']['F1'], white['floors']['1F']),
                   'stair': stair_boxes(stair, args.f1_ceiling)},
            'F2': {'floor': spec['levels']['F2_floor'], **build_floor(spec['floors']['F2'], white['floors']['2F'])},
        },
        'axes': {'x': [round(v / 1000 + WORLD_OFFSET_M, 4) for v in spec['axes']['x']], 'x_labels': spec['axes']['x_labels'],
                 'z': [round(v / 1000 + WORLD_OFFSET_M, 4) for v in spec['axes']['y']], 'z_labels': spec['axes']['y_labels']},
        'stair_summary': {'risers': stair['flight_west']['risers'] + stair['flight_east']['risers'],
                          'riser_h': stair['riser'] / 1000, 'tread': stair['tread'] / 1000},
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')))
    counts = {f: (len(d['walls']), len(d['lintels']), len(d['rooms']), len(d['furniture'])) for f, d in data['floors'].items()}
    print(f'written {args.out} ({args.out.stat().st_size // 1024} KB); floors(walls,lintels,rooms,furniture)={counts}')


if __name__ == '__main__':
    main()
