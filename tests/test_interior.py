"""interior.json 的结构自洽性与漫游路径净空；不依赖 Blender。"""
import json
import math
from pathlib import Path

import pytest

from hrp.config import load
from hrp.path import chaikin, cumulative, sample, walk_poses

DATA = Path(__file__).resolve().parent.parent / 'data'
CLEARANCE_M = 0.2
MAX_SPEED_MPS = 1.8
WALK = json.loads((DATA / 'sequences.json').read_text())['sequences']['walk_f1']


@pytest.fixture
def interior():
    return json.loads((DATA / 'interior.json').read_text())


def _distance_to_rect(x, z, rect):
    x0, z0, x1, z1 = rect
    return math.hypot(max(x0 - x, 0, x - x1), max(z0 - z, 0, z - z1))


def test_stair_rises_exactly_to_the_second_floor(interior):
    stair = interior['stair_summary']
    assert stair['risers'] == 19
    assert stair['risers'] * stair['riser_h'] == pytest.approx(3.2, abs=0.001)


def test_stair_boxes_form_a_continuous_168_mm_riser_chain(interior):
    tops = sorted(s['y1'] for s in interior['floors']['F1']['stair'] if s['code'] in ('tread', 'landing'))
    risers = [b - a for a, b in zip([0.0] + tops, tops + [3.2])]
    assert len(risers) == 19
    assert max(abs(r - 0.1684) for r in risers) < 0.001


def test_lintels_sit_above_door_heads_and_below_the_slab(interior):
    house = load(DATA / 'house.json')
    for level, floor in interior['floors'].items():
        for lintel in floor['lintels']:
            assert floor['floor'] + 2.2 - 1e-9 <= lintel['y0'] < house.slab_underside(level)


def test_rooms_do_not_overlap(interior):
    for floor in interior['floors'].values():
        rooms = floor['rooms']
        for i, a in enumerate(rooms):
            for b in rooms[i + 1:]:
                ax0, az0, ax1, az1 = a['rect']
                bx0, bz0, bx1, bz1 = b['rect']
                overlap_x, overlap_z = min(ax1, bx1) - max(ax0, bx0), min(az1, bz1) - max(az0, bz0)
                assert overlap_x <= 0 or overlap_z <= 0, f"{a['name']} overlaps {b['name']}"


def test_furniture_stays_on_its_floor_and_has_real_height(interior):
    for floor in interior['floors'].values():
        for part in floor['furniture']:
            assert part['y1'] > part['y0'] >= 0
            assert part['shells'] and all(len(shell[0]) >= 3 for shell in part['shells'])


def test_flush_corners_were_retreated(interior):
    assert interior['floors']['F1']['joints_retreated'] + interior['floors']['F2']['joints_retreated'] == 15


def test_walk_path_keeps_clear_of_interior_walls(interior):
    walls = interior['floors']['F1']['walls']
    for eye, _look, _ev in walk_poses([(x, 1.55 + g, z, ev) for x, z, g, ev in WALK['path']], WALK['frames']):
        clearance = min(_distance_to_rect(eye[0], eye[2], rect) for rect in walls)
        assert clearance >= CLEARANCE_M, f'path too close to a wall at x={eye[0]:.2f} z={eye[2]:.2f}'


def test_walk_speed_stays_human(interior):
    poses = walk_poses([(x, 1.55 + g, z, ev) for x, z, g, ev in WALK['path']], WALK['frames'])
    speeds = [math.dist(a[0], b[0]) * WALK['fps'] for a, b in zip(poses, poses[1:])]
    assert max(speeds) <= MAX_SPEED_MPS


def test_walk_ends_indoors_and_starts_at_the_gate():
    poses = walk_poses([(x, 1.55 + g, z, ev) for x, z, g, ev in WALK['path']], WALK['frames'])
    assert poses[0][0][2] > 14.0 and poses[-1][0][2] < 10.0
    assert poses[-1][2] == 0.0 and poses[0][2] < 0


def test_smoothing_keeps_endpoints_and_shortens_only_the_corners():
    points = chaikin([(0, 1, 0), (0, 1, 4), (4, 1, 4)])
    cum = cumulative(points)
    assert points[0] == (0, 1, 0) and points[-1] == (4, 1, 4)
    assert cum == sorted(cum) and 7.0 < cum[-1] < 8.0
    assert sample(points, cum, 0.0) == pytest.approx(points[0]) and sample(points, cum, 1.0) == pytest.approx(points[-1])
