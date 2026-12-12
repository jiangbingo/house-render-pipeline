"""外壳：勒脚楼板 / 外墙与洞口 / 通风阁楼带 / 屋面 / 线脚 / 门廊 / 阳台 / 东侧入口 / 空调板 / 雨水管。

建造配方移植自 v2.3 场景脚本（11-27 调整版对图口径），设计数值全部取自 house.json。"""
import math

from . import geom, shape
from .config import PLINTH_RISE, SLAB_BOTTOM, SLAB_TOP
from .geom import box, polygon, prism_x, wall, wall_box

ENVELOPE = 'House/Envelope'
FRAME_W = 0.05
PORCH_WALL_T = 0.24
RAIL_PITCH = 0.13
RAIL_BAR = 0.012
PORCH_LEVEL = -0.02
STEP_COUNT = 3
EAST_STEP_RISE = 0.133  # 东侧平台 3 步 300×133
COLUMN = 0.6
BAND_INSET = {'eps': -0.035, 'brick': -0.015}  # 线脚外皮相对墙外皮的内缩
AC_WALL_END = 0.035  # 空调板止于 EPS 线脚外皮（线脚顶与板顶 3.000 共面，不再重叠）
SKIN = 0.185  # = T_EXT / 2，墙中心线到外皮


def face_strip(name, p0, p1, s0, s1, y0, y1, t, mat):
    """弓形折面上的条带：沿 p0→p1 量 s，厚度 t（居中）"""
    if s1 - s0 < 1e-4 or y1 - y0 < 1e-4:
        return None
    dx, dz = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dz)
    mid = (s0 + s1) / 2
    return geom.rot_box_y(name, s1 - s0, y0, y1, t, p0[0] + dx / length * mid, p0[1] + dz / length * mid,
                          -math.atan2(dz, dx), mat)


def bow_wall(faces, band0, band1, side, center, t, gmat, M, prefix='bow', level=None, glass_role='glass'):
    """弓形折面墙：每折面居中开一樘窗，两侧留垛；side/center = {w, sill, head, transoms, mullions, code}"""
    F = M['frame']
    tags = {'level': level} if level else {}
    for n, (p0, p1, kind) in enumerate(faces):
        spec = side if kind == 'side' else center
        oid = f'{prefix}-{n}'
        length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        a = (length - spec['w']) / 2
        sill, head = spec['sill'], spec['head']
        geom.TARGET.set(f'{ENVELOPE}/Walls', part='bow', **tags)
        for args in ((0, a, band0, band1), (length - a, length, band0, band1),
                     (a, length - a, band0, sill), (a, length - a, head, band1)):
            face_strip('bow-p', p0, p1, *args, t, M['stucco'])
        geom.TARGET.set(f'{ENVELOPE}/Openings', role='frame', code=spec['code'], op_id=oid, **tags)
        for args in ((a, length - a, sill, sill + FRAME_W), (a, length - a, head - FRAME_W, head),
                     (a, a + FRAME_W, sill, head), (length - a - FRAME_W, length - a, sill, head)):
            face_strip('bwf', p0, p1, *args, 0.10, F)
        for m in spec.get('mullions', ()):
            face_strip('bwm', p0, p1, a + m - 0.025, a + m + 0.025, sill, head, 0.11, F)
        for h in spec['transoms']:
            face_strip('bwt', p0, p1, a + FRAME_W, length - a - FRAME_W, sill + h - 0.025, sill + h + 0.025, 0.11, F)
        geom.TARGET.set(f'{ENVELOPE}/Openings', role=glass_role, code=spec['code'], op_id=oid, **tags)
        face_strip('bwg', p0, p1, a + FRAME_W, length - a - FRAME_W, sill + FRAME_W, head - FRAME_W, 0.04, gmat)


def window_insert(axis, c, k, M, oid, depth=0.31):
    """窗：四周框 + 中梃/横梃 + 玻璃；k['at'] 为沿墙绝对位置"""
    fw, sill, head = FRAME_W, k['y0'], k['y1']
    b0, b1, d = k['at'], k['at'] + k['w'], depth / 2
    F = M['frame']
    geom.TARGET.set(f'{ENVELOPE}/Openings', role='frame', code=k['code'], op_id=oid)
    for args in ((b0, b1, sill, sill + fw), (b0, b1, head - fw, head), (b0, b0 + fw, sill, head), (b1 - fw, b1, sill, head)):
        wall_box(axis, c, *args, -d, d, F)
    for m in k.get('mullions', ()):
        wall_box(axis, c, b0 + m - 0.025, b0 + m + 0.025, sill, head, -d - 0.01, d + 0.01, F)
    for h in k.get('transoms', ()):
        wall_box(axis, c, b0, b1, sill + h - 0.025, sill + h + 0.025, -d - 0.01, d + 0.01, F)
    geom.TARGET.set(f'{ENVELOPE}/Openings', role='glass', code=k['code'], op_id=oid)
    wall_box(axis, c, b0 + fw, b1 - fw, sill + fw, head - fw, -0.012, 0.012, M['glass'])


def build_slide_door(axis, c, a0, w, yf, M, code, oid, h=2.4):
    """推拉门（TLM）：两扇错轨玻璃"""
    fw, y0, y1 = FRAME_W, yf + 0.02, yf + h
    a1, mid, F = a0 + w, a0 + w / 2, M['frame']
    geom.TARGET.set(f'{ENVELOPE}/Openings', role='frame', code=code, op_id=oid)
    for args in ((a0, a1, y1 - fw, y1), (a0, a0 + fw, y0, y1), (a1 - fw, a1, y0, y1)):
        wall_box(axis, c, *args, -0.12, 0.12, F)
    wall_box(axis, c, mid - 0.03, mid + 0.03, y0, y1 - fw, -0.03, 0.05, F)
    geom.TARGET.set(f'{ENVELOPE}/Openings', role='glass', code=code, op_id=oid)
    wall_box(axis, c, a0 + fw, mid - 0.01, y0, y1 - fw, -0.03, 0.03, M['glass'])
    wall_box(axis, c, mid + 0.01, a1 - fw, y0, y1 - fw, -0.01, 0.05, M['glass'])


def build_entry(x0, w, H, M):
    """入户子母门：300 | 80 | 1040 | 80 | 300，门廊门墙在 Ⓒ"""
    c, fw, F = H.ZSP, FRAME_W, M['frame']
    geom.TARGET.set(f'{ENVELOPE}/Openings', role='door', code='DM1824', op_id='f1-entry')
    wall_box('x', c, x0, x0 + w, 2.4 - fw, 2.4, -0.14, 0.02, F)
    for xa in (x0, x0 + w - fw):
        wall_box('x', c, xa, xa + fw, 0.0, 2.4, -0.14, 0.02, F)
    for xa in (x0 + 0.05, x0 + w - 0.30):
        wall_box('x', c, xa, xa + 0.25, 0.05, 2.35, -0.11, -0.09, M['glass'])
        for yy in (0.6, 1.2, 1.8):
            wall_box('x', c, xa, xa + 0.25, yy - 0.02, yy + 0.02, -0.12, -0.08, F)
    wall_box('x', c, x0 + 0.38, x0 + w - 0.38, 0.02, 2.35, -0.12, 0.0, M['door'])
    wall_box('x', c, x0 + 0.58, x0 + w - 0.58, 0.30, 2.10, -0.13, -0.11, M['glass'])


def build_plinth_floors(H, M):
    """勒脚分三段随墙线（Ⓑ 段 / Ⓐ 段 / 门廊段留雨廊凹口）；楼板盒 0.12 厚兼作下层天花"""
    geom.TARGET.set(f'{ENVELOPE}/Base', role='plinth')
    g, top = H.Y_GROUND, H.Y_F1 + PLINTH_RISE
    for args in ((-0.10, H.MID_X0 + 0.20, -0.10, H.ZS_OUT), (H.MID_X0 + 0.10, H.MID_X1 + 0.10, H.ZSA - 0.28, H.ZS_OUT + 0.10),
                 (H.MID_X1 - 0.10, H.W + 0.10, -0.10, H.ZSP - 0.12), (H.XE - 0.19, H.XE + 0.10, H.ZSP - 0.12, H.ZSA - SKIN),
                 (H.MID_X0 + 0.20, H.MID_X1 - 0.10, -0.10, H.ZSA - 0.28)):
        box('plinth', args[0], args[1], g, top, args[2], args[3], M['brickbase'])
    for p0, p1, _ in shape.bow_faces(H):
        face_strip('bow-pl', p0, p1, 0, math.hypot(p1[0] - p0[0], p1[1] - p0[1]), g, top, H.T_EXT + 0.2, M['brickbase'])
    geom.TARGET.set(f'{ENVELOPE}/Base', role='slab')
    for level in (H.Y_F2, H.Y_ATT):
        box('slab', -0.08, H.W + 0.08, level + SLAB_BOTTOM, level + SLAB_TOP, -0.08, H.ZSA - 0.10, M['stucco'])
        box('slab-bow', H.BOW_X0 + H.BOW_OBL, H.BOW_X1 - H.BOW_OBL, level + SLAB_BOTTOM, level + SLAB_TOP,
            H.ZSA - SKIN, H.BOW_FRONT, M['stucco'])


def _wall_runs(H, lv, y0, y1, openings, M, open_bay):
    geom.TARGET.set(f'{ENVELOPE}/Walls', level=lv.upper())
    e, z = H.T_EXT, 0.002
    if lv == 'f1':
        runs = [('sw', 0, H.MID_X0, H.ZS, e, openings['f1_sw']), ('sm', H.MID_X0, H.MID_X1, H.ZSA, e, []),
                ('sp', H.MID_X1, H.W, H.ZSP, PORCH_WALL_T, openings['f1_sp'])]
    else:
        runs = [('sm', H.MID_X0, H.MID_X1, H.ZSA, e, [])]
    if open_bay:
        runs = [(part, x0, x1, c, t, ops if part != 'sm' else [shape.bay_opening(H, lv)]) for part, x0, x1, c, t, ops in runs]
    for part, x0, x1, c, t, ops in runs:
        geom.TARGET.tags['part'] = part
        wall(f'{lv}-s', 'x', x0, x1, c, t, y0, y1, M['stucco'], ops)
    geom.TARGET.tags.pop('part', None)
    for x in (H.MID_X0, H.MID_X1):
        za = 10.63 if lv == 'f1' and x == H.MID_X0 else (H.ZSP - 0.12 if lv == 'f1' else H.Z_C - 0.12)
        box(f'{lv}-ret', x - SKIN, x + SKIN, y0, y1, za, H.ZS_OUT - 0.005, M['stucco'])
    wall(f'{lv}-n', 'x', 0, H.W, H.ZN, e, y0, y1, M['stucco'], openings[f'{lv}_n'])
    wall(f'{lv}-w', 'z', z, H.ZSA - z, H.XW + 0.001, e - z, y0, y1, M['stucco'], openings[f'{lv}_w'])
    wall(f'{lv}-e', 'z', z, H.ZSA - z, H.XE - 0.001, e - z, y0, y1, M['stucco'], openings[f'{lv}_e'])


def _inserts(H, lv, y0, y1, openings, M):
    for n, k in enumerate(openings[f'{lv}_n']):
        window_insert('x', H.ZN, k, M, f'{lv}-n-{n}')
    for side, xc in (('w', H.XW), ('e', H.XE)):
        for n, k in enumerate(openings[f'{lv}_{side}']):
            oid = f'{lv}-{side}-{n}'
            if k.get('kind') == 'door':
                build_slide_door('z', xc, k['at'], k['w'], H.Y_F1, M, k['code'], oid)
            else:
                window_insert('z', xc, k, M, oid)
    if lv != 'f1':
        return
    for n, k in enumerate(openings['f1_sw']):
        window_insert('x', H.ZS, k, M, f'f1-sw-{n}')
    entry = openings['f1_sp'][0]
    build_entry(H.MID_X1 + entry['at'], entry['w'], H, M)


def _bay_specs(bay):
    side = {'w': bay['side_w'], 'code': bay['side_code']}
    center = {'w': bay['center_w'], 'code': bay['center_code'], 'mullions': bay.get('mullions', ())}
    shared = {'sill': bay['sill'], 'head': bay['head'], 'transoms': bay['transoms']}
    return dict(side, **shared), dict(center, **shared)


def build_ext_walls(H, M, openings, open_bay=False):
    """两层外墙 + 弓形窗墙；西/东墙南端均到 Ⓐ（2F 延伸段即阳台侧板）"""
    for lv, y0, y1 in (('f1', H.Y_F1, H.Y_F2 + SLAB_BOTTOM), ('f2', H.Y_F2, H.Y_ATT + SLAB_BOTTOM)):
        _wall_runs(H, lv, y0, y1, openings, M, open_bay)
        _inserts(H, lv, y0, y1, openings, M)
        side, center = _bay_specs(H.raw['bow'][lv])
        bow_wall(shape.bow_faces(H), y0, y1, side, center, H.T_EXT - 0.10, M['glass'], M, prefix=f'{lv}-bow', level=lv.upper())


def build_attic_band(H, M):
    """通风阁楼带：6.200~7.200 的 300 墙 + DK 通风百叶"""
    band, vents = H.raw['attic_band'], H.raw['vents']
    geom.TARGET.set(f'{ENVELOPE}/Walls', level='ATTIC')
    y0, y1, e = H.Y_ATT, H.Y_EAVE, band['wall_t']
    wall('att-n', 'x', 0, H.W, H.ZN, e, y0, y1, M['stucco'], [])
    wall('att-s', 'x', 0, H.BOW_X0, H.ZSA, e, y0, y1, M['stucco'], [])
    wall('att-s', 'x', H.BOW_X1, H.W, H.ZSA, e, y0, y1, M['stucco'], [])
    for xc in (H.XW, H.XE):
        wall('att', 'z', 0, H.ZSA, xc, e, y0, y1, M['stucco'], [])
    spec = {'w': 0.8, 'sill': band['vent_y0'], 'head': band['vent_y1'], 'transoms': band['bow_transoms'], 'code': 'DK'}
    bow_wall(shape.bow_faces(H), y0, y1, spec, dict(spec, w=1.2), 0.20, M['vent'], M, prefix='att-bow', glass_role='vent')
    for c, axis, key in ((H.ZN, 'x', 'n'), (H.ZSA, 'x', 's'), (H.XW, 'z', 'w'), (H.XE, 'z', 'e')):
        for at, w in vents[key]:
            build_vent(at, at + w, c, axis, band, M)


def build_vent(a0, a1, c, axis, band, M):
    """通风洞：外框 + 百叶芯 + 两道横条"""
    vy0, vy1 = band['vent_y0'], band['vent_y1']
    geom.TARGET.set(f'{ENVELOPE}/Openings', role='vent')
    wall_box(axis, c, a0 - 0.05, a1 + 0.05, vy0 - 0.05, vy1 + 0.05, -0.20, 0.20, M['frame'])
    wall_box(axis, c, a0, a1, vy0, vy1, -0.17, 0.17, M['vent'])
    for k in (1, 2):
        yy = vy0 + (vy1 - vy0) * k / 3
        wall_box(axis, c, a0, a1, yy - 0.014, yy + 0.014, -0.20, 0.12, M['frame'])


def build_roof(H, M):
    """四坡 + 弓形窗上次脊；坡板顶点公式见 shape.roof_polygons（与浏览器白模共用）"""
    geom.TARGET.set(f'{ENVELOPE}/Roof', role='roof')
    for name, pts in shape.roof_polygons(H):
        polygon(name, pts, M['roof'])
    build_eave_plate(H, M)


def build_eave_plate(H, M):
    """挑檐板：顶 7.10 厚 0.4（两层），外挑 0.8"""
    oh = H.EAVE_OH
    geom.TARGET.set(f'{ENVELOPE}/Roof', role='eave')
    box('plate', -oh, H.W + oh, H.Y_EAVE - 0.37, H.Y_EAVE - 0.10, -oh, H.ZS_OUT + oh, M['stucco'])
    box('lip', -oh + 0.08, H.W + oh - 0.08, H.Y_EAVE - 0.50, H.Y_EAVE - 0.37, -oh + 0.08, H.ZS_OUT + oh - 0.08, M['band'])


def build_finish_bands(H, M, finish):
    """3.2 处双线脚（3.07~3.19 / 2.90~3.00），6.2 下单线脚（5.95~6.05）"""
    geom.TARGET.set(f'{ENVELOPE}/Bands', role='band')
    ins = BAND_INSET[finish]
    for y, h in H.raw['finish_bands']:
        box('band', ins, H.W - ins, y, y + h, ins, H.ZS_OUT - ins, M['band'])


def build_rail(x0, x1, zend, y0, y1, M):
    geom.TARGET.set(f'{ENVELOPE}/Rails', role='rail')
    n = max(2, int((x1 - x0) / RAIL_PITCH))
    for k in range(n + 1):
        xx = x0 + (x1 - x0) * k / n
        box('rp', xx - RAIL_BAR, xx + RAIL_BAR, y0 + 0.06, y1 - 0.06, zend - 0.035, zend, M['rail'])
    box('rt', x0, x1, y1 - 0.05, y1, zend - 0.04, zend + 0.02, M['rail'])
    box('rb', x0, x1, y0 + 0.06, y0 + 0.12, zend - 0.04, zend + 0.02, M['rail'])


def build_rail_z(z0, z1, xend, y0, y1, M):
    geom.TARGET.set(f'{ENVELOPE}/Rails', role='rail')
    n = max(2, int((z1 - z0) / RAIL_PITCH))
    for k in range(n + 1):
        zz = z0 + (z1 - z0) * k / n
        box('rp', xend - 0.035, xend, y0 + 0.06, y1 - 0.06, zz - RAIL_BAR, zz + RAIL_BAR, M['rail'])
    box('rt', xend - 0.04, xend + 0.02, y1 - 0.05, y1, z0, z1, M['rail'])
    box('rb', xend - 0.04, xend + 0.02, y0 + 0.06, y0 + 0.12, z0, z1, M['rail'])


def build_porch(H, M):
    """门廊：两根 0.6×0.6 柱（在 Ⓐ），地面 -0.020，踏步 300×143 ×3"""
    geom.TARGET.set(f'{ENVELOPE}/Porch')
    box('porch-slab', H.MID_X1, H.W, -0.06, PORCH_LEVEL, H.Z_C + 0.12, H.Z_FR, M['stone'])
    for x0, x1 in ((H.MID_X1, H.MID_X1 + COLUMN), (H.W - COLUMN, H.W)):
        zc0, zc1 = H.Z_FR - COLUMN, H.Z_FR
        box('kz-pier', x0 - 0.05, x1 + 0.05, H.Y_GROUND, 0.0, zc0 - 0.05, zc1 + 0.05, M['brickbase'])
        box('kz-base', x0 - 0.05, x1 + 0.05, 0.0, 0.18, zc0 - 0.05, zc1 + 0.05, M['stone'])
        box('kz', x0, x1, 0.18, 2.88, zc0, zc1, M['stucco'])
        box('kz-cap', x0 - 0.09, x1 + 0.09, 2.88, 3.04, zc0 - 0.09, zc1 + 0.09, M['stone'])
        box('kz-slot', x0 + 0.12, x1 - 0.12, 0.5, 2.6, zc1, zc1 + 0.02, M['frame'])
    rise = (PORCH_LEVEL - H.Y_GROUND) / STEP_COUNT
    for i in range(STEP_COUNT - 1):
        box('step', H.MID_X1 + COLUMN, H.W - COLUMN, H.Y_GROUND, PORCH_LEVEL - rise * (i + 1),
            H.Z_FR + 0.30 * i, H.Z_FR + 0.30 * (i + 1), M['stone'])


def build_balconies(H, M):
    """两座南阳台：深至轴 A 前沿，侧边为 2F 西/东墙延伸段，后墙（轴 C）各一樘 TLM2024"""
    for bx0, bx1, xr in ((H.BAL_L[0], H.BAL_L[1], H.BAL_L[0] + 0.06), (H.BAL_R[0], H.BAL_R[1], H.BAL_R[1] - 0.06)):
        geom.TARGET.set(f'{ENVELOPE}/Balconies', role='balcony_slab')
        box('bs', bx0, bx1, H.Y_F2 - 0.16, H.Y_F2, H.Z_C, H.Z_FR, M['stucco'])
        geom.TARGET.set(f'{ENVELOPE}/Balconies')
        box('bk', bx0, bx1, H.Y_F2, H.Y_F2 + 0.15, H.Z_FR - 0.12, H.Z_FR, M['stucco'])
        build_rail(bx0 + 0.03, bx1 - 0.03, H.Z_FR - 0.02, H.Y_F2 + 0.15, H.Y_F2 + 1.25, M)
        build_rail_z(H.Z_C + 0.12, H.Z_FR - 0.02, xr, H.Y_F2 + 0.15, H.Y_F2 + 1.25, M)
    geom.TARGET.set(f'{ENVELOPE}/Walls', level='F2')
    for n, ((xa, xb), (dx, dw)) in enumerate(zip(((0.0, H.MID_X0), (H.MID_X1, H.W)), H.raw['balcony_doors'])):
        ops = [dict(at=dx - xa, w=dw, y0=H.Y_F2, y1=H.Y_F2 + 2.4)]
        wall('bal-back', 'x', xa, xb, H.Z_C, PORCH_WALL_T, H.Y_F2, H.Y_ATT + SLAB_BOTTOM, M['stucco'], ops)
        build_slide_door('x', H.Z_C, dx, dw, H.Y_F2, M, 'TLM2024', f'f2-bal-{n}')


def build_east_access(H, M):
    """东侧推拉门入口：平台 + 北侧 3 步 + 南侧 1:10 坡道 + 轻钢雨棚"""
    geom.TARGET.set(f'{ENVELOPE}/EastAccess')
    land = H.W + 1.2
    box('e-land', H.W, land, H.Y_GROUND, PORCH_LEVEL, 3.0, 6.1, M['stone'])
    rise = EAST_STEP_RISE
    for i in range(STEP_COUNT):
        box('e-step', H.W, land, H.Y_GROUND, PORCH_LEVEL - rise * (i + 1), 2.7 - 0.3 * i, 3.0 - 0.3 * i, M['stone'])
    prism_x('e-ramp', H.W, land, [(6.1, PORCH_LEVEL), (10.5, H.Y_GROUND), (10.5, H.Y_GROUND - 0.1), (6.1, H.Y_GROUND - 0.1)], M['stone'])
    box('e-awn', H.W, H.W + 0.6, 2.55, 2.60, 4.0, 6.2, M['canopy'])
    box('e-awn-f', H.W + 0.56, H.W + 0.60, 2.50, 2.60, 4.0, 6.2, M['frame'])


def build_ac_platform(H, M):
    """北面空调板：板顶 3.000、栏杆顶 3.650，两台室外机避开楼梯间窗列"""
    ac = H.raw['ac_platform']
    x0, x1, z0, top, rail = ac['x0'], ac['x1'], ac['z0'], ac['top'], ac['rail_top']
    geom.TARGET.set(f'{ENVELOPE}/AcPlatform', role='ac_slab')
    box('ac-slab', x0, x1, top - ac['thickness'], top, z0, -AC_WALL_END, M['stucco'])
    geom.TARGET.set(f'{ENVELOPE}/AcPlatform')
    build_rail(x0, x1, z0 + AC_WALL_END, top, rail, M)
    for x in (x0 + AC_WALL_END, x1):
        build_rail_z(z0, -AC_WALL_END, x, top, rail, M)
    for ux in ac['units_x']:
        box('ac-unit', ux, ux + 0.70, top, top + 0.55, -0.55, -0.20, M['annex'])
        box('ac-fan', ux + 0.06, ux + 0.64, top + 0.08, top + 0.47, -0.57, -0.55, M['vent'])


def build_rain_pipes(H, M):
    """雨水立管，从室外地坪到檐口"""
    import bmesh
    import bpy
    from mathutils import Euler
    pipes = H.raw['rain_pipes']
    height = H.Y_EAVE - H.Y_GROUND
    mesh = bpy.data.meshes.new('pipe')
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=pipes['r'], radius2=pipes['r'], depth=height)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(M['pipe'])
    geom.TARGET.set(f'{ENVELOPE}/Pipes', role='pipe')
    for px, pz in pipes['positions']:
        ob = bpy.data.objects.new('pipe', mesh)
        ob.location = (px, H.Y_EAVE - height / 2, pz)
        ob.rotation_euler = Euler((math.pi / 2, 0, 0))
        geom._place(ob)
