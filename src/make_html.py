"""把管线产物打包成单文件离线演示稿 html/index.html（图片/视频 base64 内嵌，零外部依赖）。

用法：python3 src/make_html.py
大图用 ffmpeg 缩放成 JPEG 后内嵌；白模与平面图的数据直接取自 data/*.json，与 Blender 端同源。
"""
import argparse
import base64
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hrp import shape  # noqa: E402
from hrp.config import SLAB_BOTTOM, SLAB_TOP, load  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STILL_WIDTH = 1500
PLAN_VIEW_SPAN = 13.9
PLAN_VIEW_MID = (6.15, 5.975)


def level_table(H):
    """标高链直接从数据推导，与审计同一来源。"""
    return [(H.Y_GROUND, '室外地坪'), (H.Y_F1, '一层地面 ±0.000'), (H.Y_F2 + SLAB_BOTTOM, '一层板底 / 天花'), (H.Y_F2, '二层地面'),
            (H.Y_ATT + SLAB_BOTTOM, '二层板底'), (H.Y_ATT, '通风阁楼地面'), (H.Y_EAVE, '檐口'), (H.XR_Z0, '弓形窗上次脊'), (H.RIDGE_Z, '主脊')]
MAX_PREVIEW_LINES = 72
MAX_PREVIEW_ITEMS = 2


def read(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as fh:
        return fh.read()


def read_json(path):
    full = os.path.join(ROOT, path)
    return json.load(open(full, encoding='utf-8')) if os.path.exists(full) else None


def data_uri(path, mime, width=None):
    """width 给定时先用 ffmpeg 缩放转 JPEG（缓存同名 .wN.jpg），避免依赖图像库。"""
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return None
    if width:
        scaled = f'{full}.w{width}.jpg'
        if not os.path.exists(scaled) or os.path.getmtime(scaled) < os.path.getmtime(full):
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', full, '-vf', f'scale={width}:-2', '-q:v', '4', scaled], check=True)
        full, mime = scaled, 'image/jpeg'
    return f'data:{mime};base64,' + base64.b64encode(open(full, 'rb').read()).decode()


POSTER_AT = {'orbit360': 0.0, 'walk_f1': 0.6}


def poster_uri(name):
    """视频封面：从成片按比例位置抽一帧缩成 JPEG，页面未播放时也有画面。"""
    video = os.path.join(ROOT, 'output', 'video', f'{name}.mp4')
    if not os.path.exists(video):
        return None
    poster = f'{video}.poster.jpg'
    if not os.path.exists(poster) or os.path.getmtime(poster) < os.path.getmtime(video):
        duration = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video],
                                        capture_output=True, text=True, check=True).stdout)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{duration * POSTER_AT.get(name, 0):.2f}', '-i', video,
                        '-frames:v', '1', '-vf', 'scale=960:-2', '-q:v', '4', poster], check=True)
    return data_uri(os.path.relpath(poster, ROOT), 'image/jpeg')


def preview(value, depth=0):
    """长列表只留前几项，便于在页面里一眼看清结构。"""
    if isinstance(value, dict):
        return {k: preview(v, depth + 1) for k, v in value.items()}
    if isinstance(value, list):
        head = [preview(v, depth + 1) for v in value[:MAX_PREVIEW_ITEMS]]
        return head if len(value) <= MAX_PREVIEW_ITEMS else head + [f'… 共 {len(value)} 项']
    return value


def file_previews():
    out = {}
    for name in ('house.json', 'interior.json', 'cameras.json', 'sequences.json'):
        text = read(os.path.join('data', name))
        lines = json.dumps(preview(json.loads(text)), ensure_ascii=False, indent=2).splitlines()
        out[name] = {'text': '\n'.join(lines[:MAX_PREVIEW_LINES]), 'lines': len(text.splitlines()), 'bytes': len(text.encode())}
    return out


class WhiteModel:
    """浏览器白模：外墙取整段、洞口以蓝片示意，室内墙/家具/屋面与 Blender 端同数据。"""

    def __init__(self, H, interior):
        self.H, self.interior, self.boxes, self.groups = H, interior, [], []

    def add(self, x0, y0, z0, x1, y1, z1, group, yaw=0.0):
        self.boxes.append([round(x0, 3), round(y0, 3), round(z0, 3), round(x1, 3), round(y1, 3), round(z1, 3), group, round(yaw, 4)])

    def build(self):
        H, t = self.H, self.H.T_EXT
        floors = ((H.Y_F1, H.Y_F2 + SLAB_BOTTOM), (H.Y_F2, H.Y_ATT + SLAB_BOTTOM))
        for lv, (y0, y1) in enumerate(floors):
            self.add(0, y0, H.ZN - t / 2, H.W, y1, H.ZN + t / 2, 'shell')
            self.add(H.MID_X0, y0, H.ZSA - t / 2, H.MID_X1, y1, H.ZSA + t / 2, 'shell')
            self.add(H.XW - t / 2, y0, 0, H.XW + t / 2, y1, H.ZSA, 'shell')
            self.add(H.XE - t / 2, y0, 0, H.XE + t / 2, y1, H.ZSA, 'shell')
            if lv == 0:
                self.add(0, y0, H.ZS - t / 2, H.MID_X0, y1, H.ZS + t / 2, 'shell')
                self.add(H.MID_X1, y0, H.ZSP - 0.12, H.W, y1, H.ZSP + 0.12, 'shell')
            else:
                for xa, xb in ((0, H.MID_X0), (H.MID_X1, H.W)):
                    self.add(xa, y0, H.Z_C - 0.12, xb, y1, H.Z_C + 0.12, 'shell')
            for p0, p1, _ in shape.bow_faces(H):
                self._strip(p0, p1, y0, y1, 0.27, 'shell')
            self._openings(lv, y0, y1)
        self._bands_and_slabs()
        return {'boxes': self.boxes, 'roof': [[[round(c, 3) for c in p] for p in pts] for _, pts in shape.roof_polygons(H)]}

    def _strip(self, p0, p1, y0, y1, t, group):
        import math
        dx, dz = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dz)
        cx, cz = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        self.add(cx - length / 2, y0, cz - t / 2, cx + length / 2, y1, cz + t / 2, group, -math.atan2(dz, dx))

    def _openings(self, lv, y0, y1):
        H, ops = self.H, self.H.raw['openings']
        proud = 0.2
        for key, items in ops.items():
            floor, side = key.split('_')
            if floor != f'f{lv + 1}':
                continue
            for op in items:
                a0, a1, b0, b1 = op['at'], op['at'] + op['w'], op['y0'], op['y1']
                if side == 'n':
                    self.add(a0, b0, H.ZN - proud, a1, b1, H.ZN + proud, 'glass')
                elif side == 'sw':
                    self.add(a0, b0, H.ZS - proud, a1, b1, H.ZS + proud, 'glass')
                elif side == 'sp':
                    self.add(H.MID_X1 + a0, b0, H.ZSP - proud, H.MID_X1 + a1, b1, H.ZSP + proud, 'glass')
                else:
                    xc = H.XW if side == 'w' else H.XE
                    self.add(xc - proud, b0, a0, xc + proud, b1, a1, 'glass')

    def _bands_and_slabs(self):
        H, skin = self.H, self.H.T_EXT / 2
        for x0, x1, z0, z1 in ((-0.08, H.W + 0.08, -0.08, H.ZSA - 0.1), (H.BOW_X0 + H.BOW_OBL, H.BOW_X1 - H.BOW_OBL, H.ZSA - skin, H.BOW_FRONT)):
            self.add(x0, H.Y_F2 + SLAB_BOTTOM, z0, x1, H.Y_F2 + SLAB_TOP, z1, 'slab')
            self.add(x0, H.Y_ATT + SLAB_BOTTOM, z0, x1, H.Y_ATT + SLAB_TOP, z1, 'slab')
        self.add(-0.1, H.Y_GROUND, -0.1, H.W + 0.1, H.Y_F1 + 0.05, H.ZS_OUT + 0.1, 'slab')
        band = 0.3
        self.add(0, H.Y_ATT, H.ZN - band / 2, H.W, H.Y_EAVE, H.ZN + band / 2, 'band')
        for xa, xb in ((0, H.BOW_X0), (H.BOW_X1, H.W)):
            self.add(xa, H.Y_ATT, H.ZSA - band / 2, xb, H.Y_EAVE, H.ZSA + band / 2, 'band')
        for xc in (H.XW, H.XE):
            self.add(xc - band / 2, H.Y_ATT, 0, xc + band / 2, H.Y_EAVE, H.ZSA, 'band')
        self.add(-H.EAVE_OH, H.Y_EAVE - 0.37, -H.EAVE_OH, H.W + H.EAVE_OH, H.Y_EAVE - 0.10, H.ZS_OUT + H.EAVE_OH, 'eave')
        for xa, xb in ((H.MID_X1, H.MID_X1 + 0.6), (H.W - 0.6, H.W)):
            self.add(xa, H.Y_GROUND, H.Z_FR - 0.6, xb, 3.04, H.Z_FR, 'shell')
        for xa, xb in ((0, H.MID_X0), (H.MID_X1, H.W)):
            self.add(xa, H.Y_F2 - 0.16, H.Z_C, xb, H.Y_F2, H.Z_FR, 'slab')
        for level, floor in self.interior['floors'].items():
            base = {'F1': H.Y_F1 + 0.05, 'F2': H.Y_F2 + SLAB_TOP}[level]
            ceiling = {'F1': H.Y_F2 + SLAB_BOTTOM, 'F2': H.Y_ATT + SLAB_BOTTOM}[level]
            for x0, z0, x1, z1 in floor['walls']:
                self.add(x0, floor['floor'], z0, x1, ceiling, z1, 'int')
            for room in floor['rooms']:
                x0, z0, x1, z1 = room['rect']
                self.add(x0, base, z0, x1, base + 0.01, z1, 'floor')
            for part in floor.get('stair', ()):
                x0, z0, x1, z1 = part['rect']
                self.add(x0, part['y0'], z0, x1, part['y1'], z1, 'furn')
            for part in floor['furniture']:
                pts = [p for shell in part['shells'] for p in shell[0]]
                if len(pts) >= 3:
                    self.add(min(p[0] for p in pts), floor['floor'] + part['y0'], min(p[1] for p in pts),
                             max(p[0] for p in pts), floor['floor'] + part['y1'], max(p[1] for p in pts), 'furn')


def plan_level(interior, level, H):
    floor = interior['floors'][level]
    return {'rooms': floor['rooms'], 'walls': floor['walls'], 'floor': floor['floor'],
            'width': H.W, 'depth_a': H.ZS_OUT, 'depth_b': H.ZS, 'south_mid': [H.MID_X0, H.MID_X1], 'axis_a_c': H.ZSA}


def collect():
    H = load(os.path.join(ROOT, 'data', 'house.json'))
    interior = read_json('data/interior.json')
    manifest = read_json('output/manifest.json') or {'stages': {}}
    timing = {k: v['seconds'] for k, v in manifest.get('stages', {}).items()}
    audit = read_json('output/audit.json') or {'checks': []}
    cams = read_json('data/cameras.json')['cameras']
    seqs = read_json('data/sequences.json')['sequences']
    stages = manifest.get('stages', {})
    still_seconds = (stages.get('stills') or {}).get('stills', {})
    stills = {name: dict(cam, src=data_uri(f'output/full/stills/{name}.png', 'image/jpeg', STILL_WIDTH),
                         seconds=(still_seconds.get(name) or {}).get('seconds')) for name, cam in cams.items()}
    white = WhiteModel(H, interior).build()
    plans = {level: dict(plan_level(interior, level, H), src=data_uri(f'output/full/plans/plan_{level}.png', 'image/jpeg', 1300),
                         cx=PLAN_VIEW_MID[0], cz=PLAN_VIEW_MID[1], span=PLAN_VIEW_SPAN) for level in ('F1', 'F2')}
    videos = {name: dict(seq, src=data_uri(f'output/video/{name}.mp4', 'video/mp4'), poster=poster_uri(name)) for name, seq in seqs.items()}
    if audit.get('pass') is True:
        audit_n, audit_label = str(len(audit['checks'])), '场景实测审计全过'
    elif audit.get('checks'):
        audit_n = f"{sum(1 for c in audit['checks'] if c.get('pass'))}/{len(audit['checks'])}"
        audit_label = '审计未全过'
    else:
        audit_n, audit_label = '—', '审计结果缺失'
    if audit.get('pass') is not True:
        print(f'WARNING: 审计未全过或结果缺失（{audit_label}），演示稿徽章按实际状态展示', file=sys.stderr)
    return {
        'meta': {'date': '2026-12-12', 'location': '武汉新洲', 'blender': 'Blender 5.3 · Cycles · Metal'},
        'quality': manifest.get('quality'),
        'still_size': [1920, 1200],
        'chain': [
            {'n': f'{H.W:.2f}', 'u': 'm', 'label': '面宽（300 砖 + 70 保温）'},
            {'n': str(len(white['boxes'])), 'u': '件', 'label': '浏览器白模构件'},
            {'n': audit_n, 'u': '项', 'label': audit_label},
            {'n': str(len(stills)), 'u': '张', 'label': '静帧（日 / 夜 / 室内）'},
            {'n': str(sum(s['frames'] for s in seqs.values())), 'u': '帧', 'label': '视频（环拍 + 漫游）'},
            {'n': str((read_json('output/equivalence.json') or {}).get('pipeline_objects', '—')), 'u': '件', 'label': '外壳对象与旧脚本逐一等价'},
        ],
        'hero': data_uri('assets/drawings/elevation-south.jpg', 'image/jpeg'),
        'drawings': [
            {'id': 'plan-1f', 'title': '一层平面图', 'code': 'JS-05', 'scale': '1:100'},
            {'id': 'plan-2f', 'title': '二层平面图', 'code': 'JS-06', 'scale': '1:100'},
            {'id': 'roof', 'title': '屋顶平面图', 'code': 'JS-08', 'scale': '1:100'},
            {'id': 'elevation', 'title': '①~⑥ 轴立面图', 'code': 'JS-09', 'scale': '1:100'},
            {'id': 'section', 'title': '1-1 剖面图', 'code': 'JS-11', 'scale': '1:100'},
            {'id': 'stair', 'title': '楼梯 A-A 剖面 · 踏步大样', 'code': 'JS-12b', 'scale': '1:50'},
        ],
        'files': file_previews(),
        'axes': interior['axes'],
        'levels': [{'y': round(y, 3), 'label': label} for y, label in level_table(H)],
        'white': white,
        'house': {'W': H.W, 'ZS_OUT': H.ZS_OUT, 'BOW_FRONT': H.BOW_FRONT, 'T_EXT': H.T_EXT, 'ZN': H.ZN, 'ZS': H.ZS, 'XW': H.XW, 'XE': H.XE,
                  'ZSA': H.ZSA, 'ZSP': H.ZSP, 'MID_X0': H.MID_X0, 'MID_X1': H.MID_X1, 'openings': H.raw['openings'],
                  'bow': [[list(f[0]), list(f[1])] for f in shape.bow_faces(H)]},
        'audit': {'pass': audit.get('pass'), 'objects': audit.get('objects'), 'checks': audit['checks']},
        'equiv': read_json('output/equivalence.json'),
        'tests': stages.get('test', {}).get('summary'),
        'stills': stills,
        'plans': plans,
        'videos': videos,
        'walk': seqs['walk_f1'],
        'timing': timing,
    }


def render(data):
    template = read(os.path.join('html', 'tpl', 'index.tpl.html'))
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    html = template.replace('/*{{CSS}}*/', read(os.path.join('html', 'tpl', 'style.css')))
    html = html.replace('/*{{JS}}*/', read(os.path.join('html', 'tpl', 'app.js')))
    html = html.replace('{{DATA}}', payload)
    os.makedirs(os.path.join(ROOT, 'html'), exist_ok=True)
    with open(os.path.join(ROOT, 'html', 'index.html'), 'w', encoding='utf-8') as fh:
        fh.write(html)
    return len(html.encode())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args()
    data = collect()
    for drawing in data['drawings']:
        drawing['src'] = data_uri(f"assets/drawings/{drawing['id']}.jpg", 'image/jpeg')
    size = render(data)
    missing = [n for n, s in data['stills'].items() if not s['src']] + [n for n, v in data['videos'].items() if not v['src']]
    if missing:
        print(f'warning: html/index.html is incomplete, missing {", ".join(missing)} — run the stills/video stages first', file=sys.stderr)
    print(f'html/index.html {size / 1048576:.1f} MB · stills {sum(bool(s["src"]) for s in data["stills"].values())} · videos { {k: bool(v["src"]) for k, v in data["videos"].items()} }')


if __name__ == '__main__':
    main()
