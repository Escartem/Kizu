"""Affine 3x4 matrices, model transforms and the camera."""

_view = 0           # world to view matrix
_mv = 0             # model to view, reused per mesh
_focal = 1          # pixels per unit at distance 1
_lx = 0             # unit direction towards the light, world space
_ly = 1
_lz = 0
_vlx = 0            # same, in view space
_vly = 1
_vlz = 0
_cam_x = 0          # camera position, world space
_cam_y = 0
_cam_z = 0


def mat_new():
    """Allocate an identity matrix."""
    m = alloc(12)
    m[0] = 1
    m[5] = 1
    m[10] = 1
    return m


def mat_identity(m):
    for i in range(12):
        m[i] = 0
    m[0] = 1
    m[5] = 1
    m[10] = 1


def mat_mul(out, a, b):
    """out = a * b. out must be a different matrix from a and b."""
    for r in range(3):
        k = r * 4
        a0 = a[k]
        a1 = a[k + 1]
        a2 = a[k + 2]
        out[k] = a0 * b[0] + a1 * b[4] + a2 * b[8]
        out[k + 1] = a0 * b[1] + a1 * b[5] + a2 * b[9]
        out[k + 2] = a0 * b[2] + a1 * b[6] + a2 * b[10]
        out[k + 3] = a0 * b[3] + a1 * b[7] + a2 * b[11] + a[k + 3]


def transform(m, tx, ty, tz, rx, ry, rz, s):
    """Set m to translate, then rotate (y, x, z order) and uniformly scale by s."""
    ca = cos(rx)
    sa = sin(rx)
    cb = cos(ry)
    sb = sin(ry)
    cz = cos(rz)
    sz = sin(rz)
    m[0] = (cb * cz + sb * sa * sz) * s
    m[1] = (sb * sa * cz - cb * sz) * s
    m[2] = sb * ca * s
    m[3] = tx
    m[4] = ca * sz * s
    m[5] = ca * cz * s
    m[6] = -sa * s
    m[7] = ty
    m[8] = (cb * sa * sz - sb * cz) * s
    m[9] = (sb * sz + cb * sa * cz) * s
    m[10] = cb * ca * s
    m[11] = tz


def camera(x, y, z, yaw, pitch):
    """Place the camera. Yaw turns left, pitch looks up. Call once per frame.
    The rows of the view matrix are the camera's right, up and back axes."""
    global _vlx, _vly, _vlz, _cam_x, _cam_y, _cam_z
    _cam_x = x
    _cam_y = y
    _cam_z = z
    ca = cos(pitch)
    sa = sin(pitch)
    cb = cos(yaw)
    sb = sin(yaw)
    v = _view
    # inverse of the camera transform: transposed rotation
    v[0] = cb
    v[1] = 0
    v[2] = -sb
    v[4] = sb * sa
    v[5] = ca
    v[6] = cb * sa
    v[8] = sb * ca
    v[9] = -sa
    v[10] = cb * ca
    v[3] = -(v[0] * x + v[1] * y + v[2] * z)
    v[7] = -(v[4] * x + v[5] * y + v[6] * z)
    v[11] = -(v[8] * x + v[9] * y + v[10] * z)
    _vlx = v[0] * _lx + v[1] * _ly + v[2] * _lz
    _vly = v[4] * _lx + v[5] * _ly + v[6] * _lz
    _vlz = v[8] * _lx + v[9] * _ly + v[10] * _lz
