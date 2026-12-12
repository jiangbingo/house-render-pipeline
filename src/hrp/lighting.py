"""光照预设：day（日景）/ night（夜景）/ interior（室内），均基于 world + sun，室内另加房间面光。"""
import math

import bpy

from .materials import mat_emit, mat_pbr
from .scene import objects

LIT_RATIO = 0.72
ROOM_WATT_PER_M2 = 16.0
PRESETS = {
    'day': {'sky': (0.44, 0.57, 0.74), 'sky_strength': 1.3, 'sun': 3.0, 'sun_color': (1.0, 0.95, 0.88),
            'sun_rot': (-50, 0, -35), 'sun_angle': 2.0, 'exposure': -0.15},
    'night': {'sky': (0.012, 0.02, 0.05), 'sky_strength': 1.0, 'sun': 0.05, 'sun_color': (0.62, 0.72, 1.0),
              'sun_rot': (-38, 0, 20), 'sun_angle': 3.0, 'exposure': 0.4},
    'interior': {'sky': (0.44, 0.57, 0.74), 'sky_strength': 1.3, 'sun': 3.0, 'sun_color': (1.0, 0.95, 0.88),
                 'sun_rot': (-50, 0, -35), 'sun_angle': 2.0, 'exposure': 0.35},
}
PORCH_LIGHTS = [(10.35, 2.85, 10.6, 90.0), (9.84, 0.25, 15.2, 45.0), (11.16, 0.25, 15.2, 45.0)]


def _sky_and_sun(preset):
    world = bpy.data.worlds.new('hrp_sky')
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (*preset['sky'], 1)
    bg.inputs['Strength'].default_value = preset['sky_strength']
    bpy.context.scene.world = world
    sd = bpy.data.lights.new('hrp_sun', 'SUN')
    sd.energy, sd.color = preset['sun'], preset['sun_color']
    sd.angle = math.radians(preset['sun_angle'])
    so = bpy.data.objects.new('hrp_sun', sd)
    so.rotation_euler = tuple(math.radians(a) for a in preset['sun_rot'])
    bpy.context.scene.collection.objects.link(so)


def _point_light(name, loc, watts, color=(1.0, 0.72, 0.42), radius=0.08):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.energy, ld.color, ld.shadow_soft_size = watts, color, radius
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _night_windows():
    """按实例编号哈希决定亮/暗窗，换上发光或深色玻璃"""
    lit, dark = mat_emit('win_lit', (1.0, 0.70, 0.40), 3.6), mat_pbr('win_dark', (0.02, 0.025, 0.03), 0.08, 0.8)
    for ob in objects(role='glass'):
        is_lit = (sum(ord(c) for c in ob['op_id']) * 2654435761) % 100 < LIT_RATIO * 100
        ob.material_slots[0].material = lit if is_lit else dark


def _room_lights(interior):
    for level, floor in interior['floors'].items():
        for room in floor['rooms']:
            x0, z0, x1, z1 = room['rect']
            w, d = x1 - x0, z1 - z0
            if w < 1.0 or d < 1.0:
                continue
            ld = bpy.data.lights.new(f'room_{level}_{room["name"]}', 'AREA')
            ld.shape, ld.size = 'RECTANGLE', 1.0
            ld.size_y = 1.0
            ld.size, ld.size_y = min(2.4, w * 0.5), min(2.4, d * 0.5)
            ld.energy, ld.color = ROOM_WATT_PER_M2 * w * d, (1.0, 0.93, 0.84)
            ob = bpy.data.objects.new(ld.name, ld)
            ob.location = ((x0 + x1) / 2, floor['floor'] + 2.75, (z0 + z1) / 2)
            ob.rotation_euler = (math.radians(-90), 0, 0)
            bpy.context.scene.collection.objects.link(ob)


def apply(preset, interior=None):
    """按预设布光；夜景换窗玻璃材质，室内隐藏门窗扇让日光进来"""
    p = PRESETS[preset]
    _sky_and_sun(p)
    bpy.context.scene.view_settings.exposure = p['exposure']
    if preset == 'night':
        _night_windows()
        for n, (x, y, z, watts) in enumerate(PORCH_LIGHTS):
            _point_light(f'porch_{n}', (x, y, z), watts)
    if preset == 'interior':
        for ob in objects(role='glass') + objects(role='door'):
            ob.hide_render = True
        _room_lights(interior)
