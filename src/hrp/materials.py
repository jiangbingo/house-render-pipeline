"""材质库：外壳沿用已对图的外观表现（水包砂 / 蓝灰波形瓦 / 镜面窗玻璃），室内为结构级表现。"""
import bpy

BOARD_PER_M = 6.0
SEAM_FADE = 0.12
# Workbench 平面校核图用的视口色：墙深灰、地浅、家具按类别
VIEWPORT = {
    'stucco': (0.27, 0.27, 0.30), 'paint': (0.27, 0.27, 0.30), 'brickbase': (0.20, 0.20, 0.21),
    'floor_wood': (0.82, 0.65, 0.47), 'floor_tile': (0.90, 0.90, 0.88),
    'wood': (0.64, 0.48, 0.32), 'fabric': (0.56, 0.62, 0.70), 'bedding': (0.97, 0.96, 0.93),
    'ceramic': (0.95, 0.95, 0.94), 'dark': (0.14, 0.14, 0.15), 'stair': (0.74, 0.74, 0.73),
    'frame': (0.10, 0.10, 0.11), 'rail': (0.12, 0.12, 0.13), 'ground': (0.93, 0.93, 0.90), 'path': (0.86, 0.86, 0.83),
    'stone': (0.80, 0.79, 0.76), 'annex': (0.80, 0.79, 0.77), 'door': (0.45, 0.34, 0.24), 'pipe': (0.4, 0.4, 0.4),
}
VIEWPORT_DEFAULT = (0.75, 0.75, 0.75)


def bsdf(material):
    return next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def mat_pbr(name, color, rough=0.6, metal=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    node = bsdf(material)
    node.inputs['Base Color'].default_value = (*color, 1)
    node.inputs['Roughness'].default_value = rough
    node.inputs['Metallic'].default_value = metal
    return material


def mat_bump(name, color, rough, kind, scale, strength):
    """程序凹凸：kind='noise'（涂料颗粒）或 'wave'（瓦垄）"""
    material = mat_pbr(name, color, rough)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    tex = nodes.new(f'ShaderNodeTex{kind.title()}')
    tex.inputs['Scale'].default_value = scale
    if kind == 'noise':
        tex.inputs['Detail'].default_value = 2.5
    else:
        tex.inputs['Distortion'].default_value = 6.0
        tex.bands_direction = 'Z'
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    links.new(tex.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf(material).inputs['Normal'])
    return material


def mat_glass(name, tint, alpha=1.0):
    material = mat_pbr(name, tint, 0.04)
    node = bsdf(material)
    node.inputs['Transmission Weight'].default_value = 1.0
    node.inputs['IOR'].default_value = 1.45
    if alpha < 1.0:
        node.inputs['Alpha'].default_value = alpha
        material.blend_method = 'BLEND'
    return material


def mat_emit(name, color, strength):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    node = bsdf(material)
    node.inputs['Base Color'].default_value = (0, 0, 0, 1)
    node.inputs['Emission Color'].default_value = (*color, 1)
    node.inputs['Emission Strength'].default_value = strength
    return material


def mat_floor_wood(name, color):
    """木地板：世界坐标下的单向波纹当板缝（需配真实尺寸网格，不能用物体缩放盒）"""
    material = mat_pbr(name, color, 0.35)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    coord = nodes.new('ShaderNodeTexCoord')
    wave = nodes.new('ShaderNodeTexWave')
    wave.inputs['Scale'].default_value = BOARD_PER_M
    wave.bands_direction = 'Z'
    ramp = nodes.new('ShaderNodeValToRGB')
    seam = (color[0] * 0.70, color[1] * 0.70, color[2] * 0.70, 1)
    first, last = ramp.color_ramp.elements[0], ramp.color_ramp.elements[1]
    first.position, first.color = 0.0, seam
    last.position, last.color = SEAM_FADE, (*color, 1)
    links.new(coord.outputs['Object'], wave.inputs['Vector'])
    links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf(material).inputs['Base Color'])
    return material


SHELL = {
    'stucco': ('bump', (0.80, 0.775, 0.72), 0.62, 'noise', 420, 0.04),
    'roof': ('bump', (0.098, 0.112, 0.135), 0.45, 'wave', 9.0, 0.45),
    'brickbase': ('pbr', (0.155, 0.16, 0.165), 0.75, 0.0),
    'glass': ('pbr', (0.035, 0.045, 0.055), 0.06, 0.92),
    'frame': ('pbr', (0.055, 0.055, 0.06), 0.4, 0.6),
    'rail': ('pbr', (0.085, 0.087, 0.09), 0.35, 0.85),
    'stone': ('pbr', (0.71, 0.69, 0.65), 0.65, 0.0),
    'vent': ('pbr', (0.10, 0.105, 0.11), 0.8, 0.0),
    'epsband': ('pbr', (0.895, 0.88, 0.855), 0.5, 0.0),
    'brickband': ('pbr', (0.44, 0.31, 0.25), 0.8, 0.0),
    'ground': ('pbr', (0.33, 0.36, 0.30), 0.95, 0.0),
    'path': ('pbr', (0.54, 0.52, 0.49), 0.85, 0.0),
    'annex': ('pbr', (0.77, 0.75, 0.71), 0.7, 0.0),
    'pipe': ('pbr', (0.22, 0.23, 0.24), 0.5, 0.0),
    'door': ('pbr', (0.28, 0.22, 0.16), 0.45, 0.0),
}
ROOM = {
    'paint': ('pbr', (0.86, 0.85, 0.82), 0.85, 0.0),
    'floor_tile': ('pbr', (0.80, 0.80, 0.78), 0.2, 0.0),
    'fabric': ('pbr', (0.50, 0.53, 0.57), 0.9, 0.0),
    'bedding': ('pbr', (0.90, 0.89, 0.86), 0.9, 0.0),
    'wood': ('pbr', (0.40, 0.26, 0.15), 0.45, 0.0),
    'ceramic': ('pbr', (0.92, 0.92, 0.90), 0.08, 0.0),
    'dark': ('pbr', (0.07, 0.07, 0.08), 0.35, 0.7),
    'stair': ('pbr', (0.70, 0.69, 0.67), 0.7, 0.0),
}


def build(finish='eps'):
    mats = {}
    for name, (kind, *params) in SHELL.items():
        mats[name] = mat_bump(name, *params) if kind == 'bump' else mat_pbr(name, *params)
    mats.update({
        'canopy': mat_glass('canopy', (0.35, 0.52, 0.72), 0.85),
        'band': mats['epsband'] if finish == 'eps' else mats['brickband'],
        'glass_lit': mat_emit('glass_lit', (1.0, 0.72, 0.42), 6.0),
        'glass_dark': mat_pbr('glass_dark', (0.02, 0.025, 0.03), 0.08, 0.8),
    })
    for name, (_kind, color, rough, metal) in ROOM.items():
        mats[name] = mat_pbr(name, color, rough, metal)
    mats['floor_wood'] = mat_floor_wood('floor_wood', (0.55, 0.38, 0.24))
    for name, material in mats.items():
        material.diffuse_color = (*VIEWPORT.get(name, VIEWPORT_DEFAULT), 1)
    return mats
