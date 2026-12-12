"""场景装配：清场后从数据重建外壳 + 场地 (+ 室内)。"""
import bpy

from . import exterior, geom, interior, materials, site

DEFAULTS = {'finish': 'eps', 'walls': True, 'interior': False}


def reset():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    geom.TARGET.set('House')


def build(H, interior_data=None, **options):
    opts = dict(DEFAULTS, **options)
    reset()
    M = materials.build(opts['finish'])
    site.build_site(H, M, opts['walls'])
    exterior.build_plinth_floors(H, M)
    exterior.build_ext_walls(H, M, H.raw['openings'], open_bay=opts['interior'])
    exterior.build_attic_band(H, M)
    exterior.build_roof(H, M)
    exterior.build_finish_bands(H, M, opts['finish'])
    exterior.build_porch(H, M)
    exterior.build_balconies(H, M)
    exterior.build_east_access(H, M)
    exterior.build_rain_pipes(H, M)
    exterior.build_ac_platform(H, M)
    if opts['interior'] and interior_data:
        interior.build_interior(interior_data, H, M)
    bpy.context.view_layer.update()
    return bpy.context.scene


def objects(**tags):
    """按自定义属性精确取对象（审计与灯光换材质用）"""
    found = []
    for ob in bpy.data.objects:
        if all(ob.get(k) == v for k, v in tags.items()):
            found.append(ob)
    return found
