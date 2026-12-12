"""结构级室内：墙盒 / 过梁 / 房间地面 / 楼梯 / CAD 块级家具（数据见 data/interior.json）。"""
from . import geom
from .geom import box, box_sized, extrude_rings

FLOOR_RAISE = 0.01


def build_interior(data, H, M):
    for level, floor in data['floors'].items():
        ceiling = H.slab_underside(level)
        _walls(level, floor, ceiling, M)
        _floors(level, floor, H, M)
        _stair(level, floor, M)
        _furniture(level, floor, M)


def _walls(level, floor, ceiling, M):
    geom.TARGET.set(f'House/Interior/{level}/Walls', role='partition', level=level)
    y0 = floor['floor']
    for x0, z0, x1, z1 in floor['walls']:
        box('wall', x0, x1, y0, ceiling, z0, z1, M['paint'])
    for lintel in floor['lintels']:
        x0, z0, x1, z1 = lintel['rect']
        box('lintel', x0, x1, lintel['y0'], ceiling, z0, z1, M['paint'])


def _floors(level, floor, H, M):
    geom.TARGET.set(f'House/Interior/{level}/Floors', role='floor', level=level)
    base = H.floor_base(level)
    for room in floor['rooms']:
        x0, z0, x1, z1 = room['rect']
        box_sized('floor', x0, x1, base, base + FLOOR_RAISE, z0, z1, M[f"floor_{room['floor']}"])
    if level == 'F1':
        geom.TARGET.tags['role'] = 'floor_bay'  # 一层弓形窗区内没有勒脚，地面填到地坪
        box_sized('floor', H.BOW_X0, H.BOW_X1, H.Y_GROUND, base + FLOOR_RAISE,
                  H.ZSA - H.T_EXT / 2, H.BOW_FRONT, M['floor_wood'])
        geom.TARGET.tags['role'] = 'threshold'  # 入户门槛石：盖住门洞下勒脚顶的深色带
        x0 = H.MID_X1 + H.raw['openings']['f1_sp'][0]['at']
        box_sized('threshold', x0, x0 + H.raw['openings']['f1_sp'][0]['w'], base - 0.05, base + FLOOR_RAISE,
                  H.ZSP - H.T_EXT / 2, H.ZSP + H.T_EXT / 2, M['stone'])


def _stair(level, floor, M):
    for part in floor.get('stair', ()):
        geom.TARGET.set(f'House/Interior/{level}/Stair', role=part['code'])
        x0, z0, x1, z1 = part['rect']
        box(part['code'], x0, x1, part['y0'], part['y1'], z0, z1, M['stair'])


def _furniture(level, floor, M):
    geom.TARGET.set(f'House/Interior/{level}/Furniture', role='furniture')
    for part in floor['furniture']:
        geom.TARGET.tags['cls'] = part['class']
        for shell in part['shells']:
            extrude_rings(part['name'], shell, floor['floor'] + part['y0'], floor['floor'] + part['y1'], M[part['class']])
