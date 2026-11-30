"""Skinned meshes: bone animations exported from Blender move the vertices of a uv mesh.

A .skin file holds the rest pose and bone weights of one mesh, a .anim file a 3x4 matrix per
bone per frame (formats in src/compiler/assets/skin.py). Meshes and animations of the same rig
share bone numbers, so any animation fits any of its meshes.
"""

from raster.mesh import *

_ra_pose = array(0)         # bone matrices of the current pose, 12 numbers per bone
_ra_pose_anim = 0
_ra_pose_t = -1


_ra_fa = 0                  # set by _ra_frames: first numbers of the two frames, and the mix
_ra_fb = 0
_ra_fk = 0


def _ra_frames(anim, t):
    """The two frames around t seconds, looping, and how far t is between them."""
    global _ra_fa, _ra_fb, _ra_fk
    n = anim[1] * 12
    while len(_ra_pose) < n:
        append(_ra_pose, 0)
    f = t * anim[2]
    f -= floor(f / anim[0]) * anim[0]
    i = floor(f)
    _ra_fk = f - i
    _ra_fa = anim[3] + i * n
    _ra_fb = anim[3] + ((i + 1) % anim[0]) * n


def raster_pose(anim, t):
    """Pose the bones as animation anim at t seconds, looping, between its two nearest frames."""
    global _ra_pose_anim, _ra_pose_t
    if anim == _ra_pose_anim and t == _ra_pose_t:
        return
    _ra_pose_anim = anim
    _ra_pose_t = t
    _ra_frames(anim, t)
    a = _ra_fa
    b = _ra_fb
    k = _ra_fk
    for j in range(anim[1] * 12):
        _ra_pose[j] = _anim[a + j] + (_anim[b + j] - _anim[a + j]) * k


def raster_pose_mix(anim, t, w):
    """Blend animation anim at t seconds into the current pose by w: 0 keeps the pose, 1
    replaces it. Call after raster_pose, for crossfades between animations of the same rig."""
    global _ra_pose_t
    if anim[1] != _ra_pose_anim[1]:
        panic("raster_pose_mix: the animations have different bones")
    _ra_pose_t = -1             # the pose is no longer one animation at one time
    _ra_frames(anim, t)
    a = _ra_fa
    b = _ra_fb
    k = _ra_fk
    for j in range(anim[1] * 12):
        v = _anim[a + j] + (_anim[b + j] - _anim[a + j]) * k
        _ra_pose[j] += (v - _ra_pose[j]) * w


def raster_anim_length(anim):
    """Length of an animation in seconds."""
    return anim[0] / anim[2]


def raster_skin(m, skin):
    """Move the vertices of mesh m (loaded with uv=1) to the current pose, using its weights."""
    if m[0] != skin[0] or skin[1] != _ra_pose_anim[1]:
        panic("raster_skin: the mesh, skin and animation do not match")
    k = skin[2]
    p = m + 6
    x0 = 1e9
    y0 = 1e9
    z0 = 1e9
    x1 = -1e9
    y1 = -1e9
    z1 = -1e9
    for i in range(skin[0]):
        x = _anim[k]
        y = _anim[k + 1]
        z = _anim[k + 2]
        n = _anim[k + 3]
        k += 4
        ox = 0
        oy = 0
        oz = 0
        for j in range(n):
            b = _anim[k]
            w = _anim[k + 1]
            k += 2
            ox += w * (_ra_pose[b] * x + _ra_pose[b + 1] * y + _ra_pose[b + 2] * z + _ra_pose[b + 3])
            oy += w * (_ra_pose[b + 4] * x + _ra_pose[b + 5] * y + _ra_pose[b + 6] * z + _ra_pose[b + 7])
            oz += w * (_ra_pose[b + 8] * x + _ra_pose[b + 9] * y + _ra_pose[b + 10] * z + _ra_pose[b + 11])
        p[0] = ox
        p[1] = oy
        p[2] = oz
        p += 3
        x0 = min(x0, ox)
        y0 = min(y0, oy)
        z0 = min(z0, oz)
        x1 = max(x1, ox)
        y1 = max(y1, oy)
        z1 = max(z1, oz)
    m[2] = (x0 + x1) / 2
    m[3] = (y0 + y1) / 2
    m[4] = (z0 + z1) / 2
    m[5] = sqrt((x1 - x0) * (x1 - x0) + (y1 - y0) * (y1 - y0) + (z1 - z0) * (z1 - z0)) / 2
