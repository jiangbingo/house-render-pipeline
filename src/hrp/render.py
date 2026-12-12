"""渲染设置与出图：Cycles（GPU：Metal / OptiX / CUDA / HIP，无可用则 CPU）或 EEVEE，ffmpeg 合成 H.264。"""
import os
import shutil
import subprocess
import time

import bpy

QUALITY = {
    'draft': {'samples': 32, 'size': (960, 640)},
    'preview': {'samples': 96, 'size': (1280, 800)},
    'final': {'samples': 256, 'size': (1920, 1200)},
}
FRAME_CRF = 21


def eevee_id():
    ids = {i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items}
    return 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in ids else 'BLENDER_EEVEE'


def setup(scene, quality='preview', engine='CYCLES', size=None):
    q = QUALITY[quality]
    scene.render.engine = eevee_id() if engine == 'EEVEE' else 'CYCLES'
    scene.render.resolution_x, scene.render.resolution_y = size or q['size']
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    for look in ('AgX - Punchy', 'Punchy'):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            continue
    if scene.render.engine != 'CYCLES':
        for attr in ('taa_samples', 'taa_render_samples'):
            if hasattr(scene.eevee, attr):
                setattr(scene.eevee, attr, q['samples'])
                break
        return 'EEVEE'
    _cycles(scene, q['samples'])
    return 'CYCLES'


def _cycles(scene, samples):
    prefs = bpy.context.preferences.addons['cycles'].preferences
    picked = 'CPU'
    for kind in ('METAL', 'OPTIX', 'CUDA', 'HIP'):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            if any(d.type != 'CPU' for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type != 'CPU'
                scene.cycles.device = 'GPU'
                picked = kind
                break
        except Exception:
            continue
    print(f'CYCLES device: {picked}')
    scene.cycles.samples = samples
    try:
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        scene.cycles.denoising_use_gpu = True
    except TypeError:
        scene.cycles.use_denoising = False


def still(scene, camera, path):
    scene.camera = camera
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    start = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - start


def prepare_frame_dir(frame_dir, signature):
    """帧目录带配置指纹；指纹变了就清掉旧帧，杜绝预览帧/旧配置帧混入正式序列。返回是否可续渲。"""
    meta = os.path.join(frame_dir, '_signature.txt')
    os.makedirs(frame_dir, exist_ok=True)
    if os.path.exists(meta) and open(meta, encoding='utf-8').read() == signature:
        return True
    shutil.rmtree(frame_dir)
    os.makedirs(frame_dir)
    with open(meta, 'w', encoding='utf-8') as fh:
        fh.write(signature)
    return False


def animation(scene, frame_dir, per_frame, only=None):
    """逐帧渲染：每帧前由 per_frame(f) 摆相机/曝光；已存在的帧跳过（断点续渲）。"""
    start, rendered, skipped = time.time(), 0, 0
    for f in range(1, scene.frame_end + 1):
        if only and f not in only:
            continue
        out = os.path.join(frame_dir, f'f_{f:04d}.png')
        if os.path.exists(out):
            skipped += 1
            continue
        scene.frame_set(f)
        per_frame(f)
        part = out + '.part'
        scene.render.filepath = part
        bpy.ops.render.render(write_still=True)
        os.replace(part, out)  # 中断只留 .part：截断帧不会被续渲当好帧
        rendered += 1
    return time.time() - start, rendered, skipped


def encode(frame_dir, out_mp4, fps, crf=FRAME_CRF):
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(frame_dir, 'f_%04d.png'),
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', str(crf), '-movflags', '+faststart',
           '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709', out_mp4]
    subprocess.run(cmd, check=True)
    return out_mp4
