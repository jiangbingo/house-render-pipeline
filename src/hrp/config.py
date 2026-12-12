"""house.json → House：派生几何常量并校验尺寸闭合。纯 Python，可在 Blender 外测试。"""
import json
from pathlib import Path

TOL = 1e-6
SILL_TOL = 0.06  # 阳台侧窗窗台可低于本层地面（西端窗窗台 3.15 = 阳台面）
PLINTH_RISE = 0.05  # 勒脚顶面高出 ±0.000
SLAB_BOTTOM = -0.15  # 楼板盒相对上一层结构面的偏移：板底 / 板顶
SLAB_TOP = -0.03
FLOOR_BAND = {'f1': ('f1', 'f2'), 'f2': ('f2', 'attic')}


def wall_extent(raw, wall):
    env, south = raw['envelope'], raw['south_lines']
    return {'n': env['width'], 'sw': south['mid_x0'],
            'sp': env['width'] - south['mid_x1'], 'w': south['axis_a_out'], 'e': south['axis_a_out']}[wall]


def opening_counts(raw):
    """外壳洞口逐樘按编号汇总：洞口表 + 两层弓形窗 + 阳台门。"""
    counts = {}
    for openings in raw['openings'].values():
        for op in openings:
            counts[op['code']] = counts.get(op['code'], 0) + 1
    for floor in ('f1', 'f2'):
        bay = raw['bow'][floor]
        counts[bay['side_code']] = counts.get(bay['side_code'], 0) + 2
        counts[bay['center_code']] = counts.get(bay['center_code'], 0) + 1
    counts['TLM2024'] = counts.get('TLM2024', 0) + len(raw['balcony_doors'])
    return counts


def _opening_problems(raw):
    levels, problems = raw['levels'], []
    for key, openings in raw['openings'].items():
        floor, wall = key.split('_')
        lo, hi = (levels[k] for k in FLOOR_BAND[floor])
        extent = wall_extent(raw, wall)
        for op in openings:
            tag = f"{key}@{op['at']}"
            if op['at'] < -TOL or op['at'] + op['w'] > extent + TOL:
                problems.append(f'{tag} exceeds wall extent {extent}')
            if not lo - SILL_TOL <= op['y0'] < op['y1'] <= hi + TOL:
                problems.append(f'{tag} outside floor band {lo}..{hi}')
        for i, a in enumerate(openings):
            for b in openings[i + 1:]:
                shares_x = a['at'] < b['at'] + b['w'] and b['at'] < a['at'] + a['w']
                shares_y = a['y0'] < b['y1'] and b['y0'] < a['y1']
                if shares_x and shares_y:
                    problems.append(f"{key}: openings at {a['at']} and {b['at']} overlap")
    return problems


def check(raw):
    """尺寸闭合与洞口表自洽性校验，返回问题列表（空 = 通过）。"""
    env, lv = raw['envelope'], raw['levels']
    south, roof = raw['south_lines'], raw['roof']
    half = env['wall_t'] / 2
    flush = {
        'west skin': env['axis_w'] - half,
        'east skin': env['axis_e'] + half - env['width'],
        'north skin': env['axis_n'] - half,
        'B wall': env['axis_s'] + half - env['body_depth'],
        'axis A': south['axis_a_c'] + half - south['axis_a_out'],
    }
    problems = [f'{name} not flush ({delta:+.4f} m)' for name, delta in flush.items() if abs(delta) > TOL]
    chain = [lv['ground'], lv['f1'], lv['f2'], lv['attic'], lv['eave'], roof['bow_ridge_y'], lv['ridge']]
    if any(higher <= lower for lower, higher in zip(chain, chain[1:])):
        problems.append(f'level chain not ascending: {chain}')
    spans = {
        'south middle': [0, south['mid_x0'], south['mid_x1'], env['width']],
        'roof plan': [0, roof['ridge_x0'], roof['bow_x0'], roof['bow_x1'], roof['ridge_x1'], env['width']],
        'bow plan': [roof['bow_x0'], raw['bow']['x0'], raw['bow']['x1'], roof['bow_x1']],
        'axis lines': [south['axis_c'], south['axis_a_c'], south['front']],
    }
    problems += [f'{name} out of order: {values}' for name, values in spans.items()
                 if any(b <= a for a, b in zip(values, values[1:]))]
    problems += _opening_problems(raw)
    counts = opening_counts(raw)
    schedule = {k: v for k, v in raw['schedule'].items() if k != 'note'}
    wrong = {code: (counts.get(code, 0), want) for code, want in schedule.items() if counts.get(code, 0) != want}
    if wrong:
        problems.append(f'opening counts differ from schedule (built, declared): {wrong}')
    return problems


class House:
    """外壳几何常量；派生关系与施工图尺寸链一一对应。"""

    def __init__(self, raw):
        self.raw = raw
        env, lv, south, roof, bow = raw['envelope'], raw['levels'], raw['south_lines'], raw['roof'], raw['bow']
        self.Y_GROUND, self.Y_F1, self.Y_F2, self.Y_ATT = lv['ground'], lv['f1'], lv['f2'], lv['attic']
        self.Y_EAVE, self.Y_RIDGE = lv['eave'], lv['ridge']
        self.W, self.D_BODY, self.T_EXT, self.EAVE_OH = env['width'], env['body_depth'], env['wall_t'], env['eave_overhang']
        self.ZN, self.ZS, self.XW, self.XE = env['axis_n'], env['axis_s'], env['axis_w'], env['axis_e']
        self.RIDGE_Z = self.D_BODY / 2
        self.TAN_N = (self.Y_RIDGE - self.Y_EAVE) / self.RIDGE_Z
        self.RX0, self.RX1 = roof['ridge_x0'], roof['ridge_x1']
        self.Y_BOWR = roof['bow_ridge_y']
        self.XR_X0, self.XR_X1 = roof['bow_x0'], roof['bow_x1']
        self.XR_Z0 = self.RIDGE_Z + (self.Y_RIDGE - self.Y_BOWR) / self.TAN_N
        self.XR_Z1 = self.XR_Z0 + roof['bow_ridge_len']
        self.XR_ZF = roof['bow_front_z']
        self.BOW_X0, self.BOW_X1, self.BOW_OBL = bow['x0'], bow['x1'], bow['oblique']
        self.Z_C, self.Z_FR = south['axis_c'], south['front']
        self.ZSA, self.ZS_OUT = south['axis_a_c'], south['axis_a_out']
        slope = (self.ZS_OUT - self.XR_Z0) * (self.Y_RIDGE - self.Y_EAVE) / (self.ZS_OUT - self.RIDGE_Z)
        self.Y_BOWR_N = self.Y_EAVE + slope
        self.ZSP = south['porch_wall']
        self.BOW_FRONT = bow['front']
        self.MID_X0, self.MID_X1 = south['mid_x0'], south['mid_x1']
        self.BAL_L = (0.0, self.MID_X0)
        self.BAL_R = (self.MID_X1, self.W)

    def slab_underside(self, level):
        """楼板板底 = 该层室内天花板与内墙顶"""
        return {'F1': self.Y_F2 + SLAB_BOTTOM, 'F2': self.Y_ATT + SLAB_BOTTOM}[level]

    def floor_base(self, level):
        """房间地面所落的基面：一层为勒脚顶，二层为楼板顶"""
        return {'F1': self.Y_F1 + PLINTH_RISE, 'F2': self.Y_F2 + SLAB_TOP}[level]


def load(path):
    raw = json.loads(Path(path).read_text())
    problems = check(raw)
    if problems:
        raise ValueError('house.json failed validation:\n  ' + '\n  '.join(problems))
    return House(raw)
