"""相机：按 cameras.json 建机位；室内机位用房间相对坐标。路径数学见 hrp.path。"""
import bpy
from mathutils import Matrix, Vector


def basis_matrix(eye, target, up_hint=None):
    """Y-up 世界系下手动构造相机基（不用 to_track_quat——其 up 轴对齐世界 +Z 会引入滚转）"""
    d = (Vector(target) - Vector(eye)).normalized()
    w = Vector(up_hint) if up_hint else Vector((0, 1, 0))
    if abs(d.dot(w)) > 0.999:
        w = Vector((0, 0, -1))
    right = d.cross(w).normalized()
    up = right.cross(d).normalized()
    return Matrix(((right.x, up.x, -d.x), (right.y, up.y, -d.y), (right.z, up.z, -d.z))).to_4x4()


def place(camera, eye, target, up_hint=None):
    camera.matrix_world = Matrix.Translation(Vector(eye)) @ basis_matrix(eye, target, up_hint)


def add_camera(name, eye, target, lens, up_hint=None, shift_y=0.0):
    camera = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    camera.data.lens, camera.data.shift_y = lens, shift_y
    camera.data.clip_start, camera.data.clip_end = 0.08, 300.0
    bpy.context.scene.collection.objects.link(camera)
    if shift_y:
        target = (target[0], eye[1], target[2])  # 镜头位移时相机保持水平，竖线不汇聚
    place(camera, eye, target, up_hint)
    return camera


def _in_rect(uv, height, rect, floor):
    x0, z0, x1, z1 = rect
    return (x0 + uv[0] * (x1 - x0), floor + height, z0 + uv[1] * (z1 - z0))


def resolve(spec, rooms):
    """机位 → (eye, target, lens, extras)；room 机位按 [u, v] 在房间矩形内取点，高度相对本层地面"""
    if 'room' in spec:
        floor, rect = rooms[spec['room']]
        eye = _in_rect(spec['eye_uv'], spec['eye_h'], rect, floor)
        look = _in_rect(spec['look_uv'], spec['look_h'], rect, floor)
    else:
        eye, look = tuple(spec['eye']), tuple(spec['look'])
    return eye, look, spec['lens'], {'shift_y': spec.get('shift_y', 0.0), 'hide': spec.get('hide', [])}
