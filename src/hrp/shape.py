"""外壳形体的纯几何定义（不依赖 bpy）：屋面坡板、弓形折面、弓形后洞口。

Blender 建模与浏览器白模共用同一份顶点公式。"""


def bow_faces(H):
    """弓形窗三折面：[(p0, p1, 'side'|'center')]，p=(x, z)，自轴 Ⓐ 墙内皮伸到前沿"""
    z0, z1 = H.ZSA - H.T_EXT / 2, H.BOW_FRONT
    p = [(H.BOW_X0, z0), (H.BOW_X0 + H.BOW_OBL, z1), (H.BOW_X1 - H.BOW_OBL, z1), (H.BOW_X1, z0)]
    return [(p[0], p[1], 'side'), (p[1], p[2], 'center'), (p[2], p[3], 'side')]


def bay_opening(H, lv):
    """轴 Ⓐ 墙上弓形窗背后的洞口：外观视角看不见（被弓形窗挡住），室内视角靠它望向弓形窗。
    洞口宽按斜面在墙外皮处的内收取矩形，顶到该层弓形窗窗顶。"""
    depth = H.BOW_FRONT - (H.ZSA - H.T_EXT / 2)
    inset = H.BOW_OBL * H.T_EXT / depth
    x0 = H.BOW_X0 + inset
    return dict(at=x0 - H.MID_X0, w=H.BOW_X1 - H.BOW_X0 - 2 * inset,
                y0=H.Y_F1 if lv == 'f1' else H.Y_F2, y1=H.raw['bow'][lv]['head'])


def roof_polygons(H):
    """四坡 + 弓形窗上次脊（南北向 8.100，南端四坡）：[(名称, [(x, y, z), ...])]"""
    zn, zs, rz = 0.0, H.ZS_OUT, H.RIDGE_Z
    eave, ridge = H.Y_EAVE, H.Y_RIDGE
    xc = (H.XR_X0 + H.XR_X1) / 2
    rn, rs = (xc, H.Y_BOWR_N, H.XR_Z0), (xc, H.Y_BOWR, H.XR_Z1)
    ea, eb = (H.XR_X0, eave, zs), (H.XR_X1, eave, zs)
    fa, fb = (H.XR_X0 + H.BOW_OBL, eave, H.XR_ZF), (H.XR_X1 - H.BOW_OBL, eave, H.XR_ZF)
    return [
        ('r-n', [(0, eave, zn), (H.W, eave, zn), (H.RX1, ridge, rz), (H.RX0, ridge, rz)]),
        ('r-s', [(0, eave, zs), (H.XR_X0, eave, zs), (xc, H.Y_BOWR_N, H.XR_Z0), (H.XR_X1, eave, zs),
                 (H.W, eave, zs), (H.RX1, ridge, rz), (H.RX0, ridge, rz)]),
        ('r-w', [(0, eave, zn), (H.RX0, ridge, rz), (0, eave, zs)]),
        ('r-e', [(H.W, eave, zn), (H.RX1, ridge, rz), (H.W, eave, zs)]),
        ('rb', [rn, rs, ea]), ('rb', [rs, fa, ea]), ('rb', [rs, fb, fa]), ('rb', [rs, eb, fb]), ('rb', [rn, eb, rs]),
    ]
