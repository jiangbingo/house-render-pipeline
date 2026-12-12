"""bmesh 几何图元：在 Y-up 世界系里直接给绝对坐标（x 东 / y 上 / z 南，单位 m）。"""
import bmesh
import bpy

_LAYERS = {}


def layer(path):
    """按 'House/Envelope/Walls' 取或建嵌套集合；集合名用点号拼接保证全局唯一。"""
    col = _LAYERS.get(path)
    if col is None:
        parent, prefix = bpy.context.scene.collection, ''
        for name in path.split('/'):
            prefix = f'{prefix}.{name}' if prefix else name
            col = bpy.data.collections.get(prefix)
            if col is None:
                col = bpy.data.collections.new(prefix)
                parent.children.link(col)
            parent = col
        _LAYERS[path] = col
    return col


class Target:
    """当前落点：集合路径 + 写入每个图元的自定义属性（审计按标签取对象）。"""

    def __init__(self):
        self.path = 'House'
        self.tags = {}

    def set(self, path, **tags):
        self.path, self.tags = path, tags


TARGET = Target()


def _place(ob):
    layer(TARGET.path).objects.link(ob)
    for key, value in TARGET.tags.items():
        ob[key] = value
    return ob


def _mesh_object(name, bm, mat):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    _place(ob)
    me.materials.append(mat)
    return ob


def box(name, x0, x1, y0, y1, z0, z1, mat):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    ob = _mesh_object(name, bm, mat)
    ob.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    ob.scale = (x1 - x0, y1 - y0, z1 - z0)
    return ob


def box_sized(name, x0, x1, y0, y1, z0, z1, mat):
    """真实尺寸网格（不靠物体缩放）：程序贴图按世界尺度取坐标时用它"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=bm.verts)
    ob = _mesh_object(name, bm, mat)
    ob.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return ob


def rot_box_y(name, length, y0, y1, depth, mid_x, mid_z, ang_y, mat):
    """绕 Y 旋转的条带（弓形斜墙段），局部 X = 长度方向"""
    ob = box(name, 0, length, y0, y1, 0, depth, mat)
    ob.location = (mid_x, (y0 + y1) / 2, mid_z)
    ob.scale = (length, y1 - y0, depth)
    ob.rotation_euler = (0, ang_y, 0)
    return ob


def polygon(name, pts, mat):
    """单面多边形（屋面坡板）"""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(p) for p in pts])
    bm.normal_update()
    return _mesh_object(name, bm, mat)


def prism_x(name, x0, x1, poly, mat):
    """沿 X 拉伸的多边形棱柱，poly=[(z,y),...]（坡道用）"""
    bm = bmesh.new()
    a = [bm.verts.new((x0, y, z)) for z, y in poly]
    b = [bm.verts.new((x1, y, z)) for z, y in poly]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.normal_update()
    return _mesh_object(name, bm, mat)


def extrude_rings(name, rings, y0, y1, mat):
    """带孔多边形挤出：rings[0] 为外环，其余为洞（[(x,z),...]）。"""
    from mathutils import Vector, geometry
    rings3d = [[Vector((x, 0.0, z)) for x, z in ring] for ring in rings]
    flat = [v for ring in rings3d for v in ring]
    tris = [tuple(t) for t in geometry.tessellate_polygon(rings3d)]
    if tris and not isinstance(tris[0][0], int):
        index = {v: i for i, v in enumerate(flat)}
        tris = [tuple(index[v] for v in t) for t in tris]
    bm = bmesh.new()
    bottom, top = [bm.verts.new((v.x, y0, v.z)) for v in flat], [bm.verts.new((v.x, y1, v.z)) for v in flat]
    for tri in tris:
        bm.faces.new([top[i] for i in tri])
        bm.faces.new([bottom[i] for i in reversed(tri)])
    start = 0
    for ring in rings:
        count = len(ring)
        for i in range(count):
            j = (i + 1) % count
            bm.faces.new((bottom[start + i], bottom[start + j], top[start + j], top[start + i]))
        start += count
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _mesh_object(name, bm, mat)


def wall_box(axis, c, u0, u1, v0, v1, d0, d1, mat):
    """墙面局部盒：axis='x' 墙沿 X（中心线 z=c）；axis='z' 墙沿 Z（中心线 x=c）；u=沿墙，v=标高，d=墙厚向偏移"""
    if axis == 'x':
        return box('wb', u0, u1, v0, v1, c + d0, c + d1, mat)
    return box('wb', c + d0, c + d1, v0, v1, u0, u1, mat)


def _stacked_holes(openings):
    """同 (at, w) 的洞口归成一竖组 → [(at, w, [(y0, y1), ...])]"""
    groups = {}
    for op in openings:
        groups.setdefault((round(op['at'], 4), round(op['w'], 4)), []).append((op['y0'], op['y1']))
    return [(at, w, sorted(v)) for (at, w), v in sorted(groups.items())]


def _solid_spans(y0, y1, holes):
    out, cur = [], y0
    for h0, h1 in holes:
        if h0 > cur:
            out.append((cur, min(h0, y1)))
        cur = max(cur, h1)
    if cur < y1:
        out.append((cur, y1))
    return out


def wall(name, axis, start, end, c, t, y0, y1, mat, openings):
    """沿 axis（'x' 或 'z'）从 start 到 end 的墙，洞口 at 自 start 量起，按洞口切成盒段。"""
    def seg(a, b, ya, yb):
        if b - a > 1e-4 and yb - ya > 1e-4:
            wall_box(axis, c, a, b, ya, yb, -t / 2, t / 2, mat)
    cursor = start
    for at, w, holes in _stacked_holes(openings):
        a, b = start + at, start + at + w
        seg(cursor, a, y0, y1)
        for ya, yb in _solid_spans(y0, y1, holes):
            seg(a, b, ya, yb)
        cursor = b
    seg(cursor, end, y0, y1)
