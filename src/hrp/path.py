"""相机路径：切角平滑、弧长取样、等速缓入缓出、环拍。纯 Python，可在 Blender 外测试。"""
import math

SMOOTH_PASSES = 2
TANGENT_WINDOW = 0.45


def chaikin(points, passes=SMOOTH_PASSES):
    """切角平滑折线，得到圆角不过墙的漫游路径"""
    for _ in range(passes):
        out = [points[0]]
        for a, b in zip(points, points[1:]):
            out.append(tuple(x * 0.75 + y * 0.25 for x, y in zip(a, b)))
            out.append(tuple(x * 0.25 + y * 0.75 for x, y in zip(a, b)))
        out.append(points[-1])
        points = out
    return points


def cumulative(points):
    """沿折线的累计长度（只按平面 x/z 计，高度与曝光随弧长插值）"""
    lengths = [0.0]
    for a, b in zip(points, points[1:]):
        lengths.append(lengths[-1] + math.hypot(b[0] - a[0], b[2] - a[2]))
    return lengths


def sample(points, cum, s):
    target = s * cum[-1]
    for i in range(len(points) - 1):
        if cum[i + 1] >= target:
            span = cum[i + 1] - cum[i]
            t = (target - cum[i]) / span if span else 0.0
            return tuple(x + (y - x) * t for x, y in zip(points[i], points[i + 1]))
    return points[-1]


def walk_poses(waypoints, frames, pitch_deg=-3.0):
    """等速漫游（两端缓入缓出）：视线沿路径切线并下俯 pitch；返回 (eye, look, ev) 逐帧位姿"""
    points = chaikin([tuple(p) for p in waypoints])
    cum = cumulative(points)
    half_window = TANGENT_WINDOW / cum[-1] / 2
    pitch = math.radians(pitch_deg)
    poses = []
    for f in range(frames):
        t = f / (frames - 1)
        s = t * t * (3 - 2 * t)
        eye = sample(points, cum, s)
        ahead, behind = sample(points, cum, min(1.0, s + half_window)), sample(points, cum, max(0.0, s - half_window))
        fx, fz = ahead[0] - behind[0], ahead[2] - behind[2]
        norm = math.hypot(fx, fz) or 1.0
        look = (eye[0] + fx / norm * math.cos(pitch), eye[1] + math.sin(pitch), eye[2] + fz / norm * math.cos(pitch))
        poses.append((eye[:3], look, eye[3] if len(eye) > 3 else None))
    return poses


def orbit_pose(center, radius, height, angle):
    """环拍：angle=0 在正南（+z），逆时针增大"""
    return ((center[0] + radius * math.sin(angle), height, center[2] + radius * math.cos(angle)), tuple(center))
