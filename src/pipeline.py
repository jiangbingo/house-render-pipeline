"""编排器（系统 Python）：按阶段依次执行，记录耗时并写 output/manifest.json。

用法：python3 src/pipeline.py [--stages audit,test,stills,plan,video,html] [--quality preview|final] [--seq all|名称]
审计不过即止步；任一阶段非零退出即停。Blender 阶段调用 src/ 下的无头入口，test / html 阶段用当前解释器。
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'output')
STAGES = {
    'audit': ['{blender}', '-b', '--python', 'src/audit_model.py', '--'],
    'test': ['{python}', '-m', 'pytest', 'tests', '-q'],
    'stills': ['{blender}', '-b', '--python', 'src/render_stills.py', '--', '--quality', '{quality}'],
    'plan': ['{blender}', '-b', '--python', 'src/render_plan.py'],
    'video': ['{blender}', '-b', '--python', 'src/render_video.py', '--', '--seq', '{seq}'],
    'html': ['{python}', 'src/make_html.py'],
}
STAGE_ORDER = ('audit', 'test', 'stills', 'plan', 'video', 'html')


def run(cmd, log_path):
    start = time.time()
    with open(log_path, 'w', encoding='utf-8') as log:
        code = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT).returncode
    with open(log_path, encoding='utf-8') as log:
        lines = log.read().strip().splitlines()
    return code, round(time.time() - start, 1), lines[-1] if lines else ''


def read_out(*parts):
    path = os.path.join(OUT, *parts)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except json.JSONDecodeError:
        print(f'WARNING: {path} 为空或损坏，按空结果处理（将被本阶段重写）', file=sys.stderr)
        return {}


def stage_record(stage, quality, code, seconds, tail):
    record = {'seconds': seconds, 'exit_code': code}
    if stage == 'test':
        record['summary'] = tail
    if stage == 'stills':
        record['stills'] = read_out('full', 'stills', f'_timing_{quality}.json')
    if stage == 'video':
        record['sequences'] = read_out('full', '_timing_video.json')
    if stage == 'audit':
        audit = read_out('audit.json')
        record.update(passed=audit.get('pass'), checks=len(audit.get('checks', [])), objects=audit.get('objects'))
    return record


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stages', default=','.join(STAGE_ORDER))
    ap.add_argument('--quality', default='preview', choices=['draft', 'preview', 'final'])
    ap.add_argument('--seq', default='all')
    ap.add_argument('--blender', default=os.environ.get('BLENDER', 'blender'))
    args = ap.parse_args()
    os.makedirs(os.path.join(OUT, 'full'), exist_ok=True)
    stages = read_out('manifest.json').get('stages', {})
    for stage in args.stages.split(','):
        stale_audit = os.path.join(OUT, 'audit.json')
        if stage == 'audit' and os.path.exists(stale_audit):
            os.remove(stale_audit)  # 先删上一次结果：审计异常中断时，manifest 与控制台不得读到旧 pass=true
        cmd = [part.format(blender=args.blender, python=sys.executable, quality=args.quality, seq=args.seq) for part in STAGES[stage]]
        code, seconds, tail = run(cmd, os.path.join(OUT, 'full', f'log_{stage}.txt'))
        record = stage_record(stage, args.quality, code, seconds, tail)
        stages[stage] = record
        prev_manifest = read_out('manifest.json')
        with open(os.path.join(OUT, 'manifest.json'), 'w', encoding='utf-8') as fh:
            manifest = {'stages': stages}
            if stage in ('stills', 'plan', 'video'):
                manifest['quality'] = args.quality
            elif prev_manifest.get('quality'):
                manifest['quality'] = prev_manifest['quality']
            json.dump(manifest, fh, ensure_ascii=False, indent=2)
        brief = {k: v for k, v in record.items() if k not in ('stills', 'sequences')}
        print(f'[{stage}] exit={code} {brief}', flush=True)
        if code:
            sys.exit(f'{stage} failed — see output/full/log_{stage}.txt')
        if stage == 'audit' and not record['passed']:
            sys.exit('audit FAIL — pipeline stopped before rendering')


if __name__ == '__main__':
    main()
