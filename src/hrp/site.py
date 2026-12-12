"""场地：地坪 / 院坝 / 步道台阶 / 围墙院门 / 杂物间。"""
from . import geom
from .exterior import COLUMN, PORCH_LEVEL, STEP_COUNT
from .geom import box

STEP_TREAD = 0.30
CAP_W = 0.04
CAP_H = 0.07


def build_site(H, M, show_walls):
    s = H.raw['site']
    geom.TARGET.set('House/Site')
    g = H.Y_GROUND
    box('ground', -30, 46, g - 0.25, g, -28, 22, M['ground'])
    box('yard', s['wall_west_x'], s['wall_east_x'], g - 0.02, g + 0.06, s['wall_north_z'], s['wall_south_z'], M['path'])
    _paths(H, M, s)
    if show_walls:
        _walls(H, M, s)
        _annex(H, M, s)


def _paths(H, M, s):
    """院门→门廊步道 + 门前 3 台阶 + 西侧门联窗外 3 步；院内 -0.45 与房 ±0 差三台阶"""
    g = H.Y_GROUND
    px0, px1 = s['path_x']
    box('path', px0, px1, g - 0.01, g + 0.07, s['wall_south_z'], H.Z_FR + 0.60, M['stone'])
    rise = (PORCH_LEVEL - g) / STEP_COUNT
    for i in range(STEP_COUNT - 1):
        top = PORCH_LEVEL - rise * (i + 1)
        z0 = H.Z_FR + 0.60 + STEP_TREAD * i
        box('s-step', H.MID_X1 + COLUMN, H.W - COLUMN, g, top, z0, z0 + STEP_TREAD, M['stone'])
        box('w-step', -0.10 - 0.32 * (i + 1), -0.10 - 0.32 * i, g, top, 9.90, 11.10, M['stone'])


def _walls(H, M, s):
    """围墙：东西通长 + 北段 + 南段（南留院门）+ 压顶"""
    g = H.Y_GROUND
    xw, xe, zn, zs = s['wall_west_x'], s['wall_east_x'], s['wall_north_z'], s['wall_south_z']
    wh, wt = s['wall_h'], s['wall_t']
    top, gx0, gx1 = g + wh, s['gate_x'][0], s['gate_x'][1]
    geom.TARGET.set('House/Site/Walls')
    for x0, x1, z0, z1 in ((xw - wt, xw, zn - wt, zs + wt), (xe, xe + wt, zn - wt, zs + wt), (xw, xe, zn - wt, zn),
                           (xw, gx0, zs, zs + wt), (gx1, xe, zs, zs + wt)):
        box('wall', x0, x1, g, top, z0, z1, M['stucco'])
    for x in (gx0, gx1 - 0.12):
        box('gate', x, x + 0.12, g, top, zs, zs + wt, M['frame'])
    for x0, x1, z0, z1 in ((xw - wt - CAP_W, xw + CAP_W, zn - wt - CAP_W, zs + wt + CAP_W),
                           (xe - CAP_W, xe + wt + CAP_W, zn - wt - CAP_W, zs + wt + CAP_W),
                           (xw - CAP_W, xe + CAP_W, zn - wt - CAP_W, zn + CAP_W),
                           (xw - CAP_W, gx0 - CAP_W, zs - CAP_W, zs + wt + CAP_W),
                           (gx1 + CAP_W, xe + CAP_W, zs - CAP_W, zs + wt + CAP_W)):
        box('wall-cap', x0, x1, top, top + CAP_H, z0, z1, M['stone'])


def _annex(H, M, s):
    """杂物间：后院北侧，单坡雨棚 + 门"""
    g, a = H.Y_GROUND, s['annex']
    geom.TARGET.set('House/Site/Annex')
    x0, x1, z0, z1 = a['x'][0], a['x'][1], a['z'][0], a['z'][1]
    box('annex', x0, x1, g, g + a['h'], z0, z1, M['annex'])
    box('annex-r', x0 - 0.14, x1 + 0.14, g + a['h'], g + a['h'] + 0.12, z0 - 0.16, z1 + 0.16, M['frame'])
    box('annex-d', a['door_x'][0], a['door_x'][1], g, g + 2.05, z1 - 0.02, z1 + 0.04, M['door'])
