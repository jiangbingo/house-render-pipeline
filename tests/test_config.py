"""house.json 的尺寸闭合与洞口表自洽性；不依赖 Blender。"""
import json
from pathlib import Path

import pytest

from hrp.config import check, load, opening_counts, wall_extent

DATA = Path(__file__).resolve().parent.parent / 'data'


@pytest.fixture
def house():
    return load(DATA / 'house.json')


def test_envelope_dimensions_close_on_their_own_axes(house):
    assert check(house.raw) == []


def test_derived_constants_match_drawing_dimension_chains(house):
    assert house.RIDGE_Z == pytest.approx(5.5, abs=1e-9)
    assert house.XR_Z0 == pytest.approx(8.088, abs=1e-3)
    assert house.Y_BOWR_N == pytest.approx(8.215, abs=1e-3)
    assert house.slab_underside('F1') == pytest.approx(3.05)
    assert house.slab_underside('F2') == pytest.approx(6.05)


def test_floor_to_floor_is_3_2_and_level_chain_is_legal(house):
    assert house.Y_F2 - house.Y_F1 == pytest.approx(3.2)
    assert house.Y_ATT - house.Y_F2 < 3.2


def test_wall_thickness_is_300_brick_plus_70_insulation(house):
    assert house.T_EXT == pytest.approx(0.37)
    assert house.XW - house.T_EXT / 2 == pytest.approx(0.0)
    assert house.XE + house.T_EXT / 2 == pytest.approx(house.W)


def test_every_opening_is_counted_exactly_like_the_schedule(house):
    counts = opening_counts(house.raw)
    declared = {k: v for k, v in house.raw['schedule'].items() if k != 'note'}
    assert counts == declared
    assert sum(v for k, v in counts.items() if k.startswith('C') or k == 'GDC1506') == 29
    assert counts['DM1824'] == 1 and counts['TLM2024'] == 2 and counts['TLM1824'] == 1


def test_porch_wall_openings_are_measured_from_the_middle_bay(house):
    entry = house.raw['openings']['f1_sp'][0]
    assert entry['at'] + entry['w'] <= wall_extent(house.raw, 'sp')
    assert house.MID_X1 + entry['at'] == pytest.approx(8.99)


def test_stacked_openings_share_position_but_not_height(house):
    north = [op for op in house.raw['openings']['f1_n'] if op['at'] == 6.35]
    assert [op['code'] for op in north] == ['C1506', 'GDC1506']
    assert north[0]['y1'] <= north[1]['y0']


def test_check_reports_a_broken_chain(house):
    broken = json.loads(json.dumps(house.raw))
    broken['envelope']['width'] = 12.5
    assert any('east skin' in problem for problem in check(broken))
