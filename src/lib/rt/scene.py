"""Materials, scene objects and the floor."""

from r3d import *

DIFFUSE = 0
METAL = 1
GLOSSY = 2          # diffuse base under a clear coat
LIGHT = 3
GLASS = 4           # clear, refracting; the color tints it slightly
_objs = 0               # Obj pointers
_nobj = 0
_maxobj = 0
_floor_on = 0
_floor_y = 0
_floor_c1 = 0
_floor_c2 = 0
_floor_mesh: Mesh = None
_floor_model = 0
_sun_power = 3.2
_sun_soft = 0.06


class Material:
    cr: float           # albedo from 0 to 1, or the emission color for LIGHT
    cg: float
    cb: float
    kind: int
    rough: float        # reflection blur for METAL
    em: float           # emission strength for LIGHT
    color: int          # albedo as 0xRRGGBB, for the rasterizer


class Obj:
    kind: int           # 0 for a sphere, 1 for a mesh
    x: float            # sphere, or the mesh's bounding sphere, in world space
    y: float
    z: float
    r: float
    r2: float
    mat: Material
    mesh: Mesh          # drawn by the rasterizer
    model: int          # model matrix of the mesh
    world: list[Vec3]   # world space vertices, for ray casting
    own_colors: int     # 1 to use the triangle colors instead of the material color
    name: str


def rt_init(max_objects):
    """Set up the scene for up to max_objects objects."""
    global _objs, _maxobj
    _objs = alloc(max_objects)
    _maxobj = max_objects


def material(color, kind, rough, emission) -> Material:
    """New material. kind is DIFFUSE, METAL, GLOSSY, LIGHT or GLASS."""
    return Material(floor(color / 65536) / 255, floor(color / 256) % 256 / 255, color % 256 / 255,
                    kind, rough, emission, color)


def _add(o: Obj) -> Obj:
    global _nobj
    if _nobj < _maxobj:
        _objs[_nobj] = o
        _nobj += 1
    return o


def scene_sphere(x, y, z, r, mat: Material, name: str) -> Obj:
    """Add a sphere: exact when traced, a sphere mesh when rasterized."""
    model = mat_new()
    transform(model, x, y, z, 0, 0, 0, 1)
    return _add(Obj(0, x, y, z, r, r * r, mat, mesh_sphere(r, 14, 8, mat.color), model, 0, 0, name))


def scene_mesh(m: Mesh, model, mat: Material, own_colors, name: str) -> Obj:
    """Add an r3d mesh placed by the model matrix. Call scene_moved after changing the matrix."""
    o = _add(Obj(1, 0, 0, 0, 0, 0, mat, m, model, Vec3.array(m.nv), own_colors, name))
    scene_moved(o)
    return o


def scene_moved(o: Obj):
    """Update a mesh object after its model matrix changed."""
    if o.kind == 1:
        m = o.model
        pos = o.mesh.pos
        world = o.world
        n = o.mesh.nv
        cx = 0
        cy = 0
        cz = 0
        for i in range(n):
            p = pos[i]
            q = world[i]
            q.x = m[0] * p.x + m[1] * p.y + m[2] * p.z + m[3]
            q.y = m[4] * p.x + m[5] * p.y + m[6] * p.z + m[7]
            q.z = m[8] * p.x + m[9] * p.y + m[10] * p.z + m[11]
            cx += q.x
            cy += q.y
            cz += q.z
        cx = cx / n
        cy = cy / n
        cz = cz / n
        r2 = 0
        for i in range(n):
            q = world[i]
            r2 = max(r2, (q.x - cx) ** 2 + (q.y - cy) ** 2 + (q.z - cz) ** 2)
        o.x = cx
        o.y = cy
        o.z = cz
        o.r2 = r2 * 1.0001
        o.r = sqrt(o.r2)


def scene_floor(y, color1, color2):
    """Infinite checkerboard floor at height y, with 1 unit squares."""
    global _floor_on, _floor_y, _floor_c1, _floor_c2, _floor_mesh, _floor_model
    _floor_on = 1
    _floor_y = y
    _floor_c1 = color1
    _floor_c2 = color2
    _floor_mesh = mesh_grid(24, 12, color1, color2)
    _floor_model = mat_new()
    transform(_floor_model, 0, y, 0, 0, 0, 0, 1)


def rt_sun(power, softness):
    """Path tracer sun strength and shadow softness. The direction comes from set_light."""
    global _sun_power, _sun_soft
    _sun_power = power
    _sun_soft = softness


def rt_draw():
    """Rasterize the scene. Call between begin_frame and end_frame."""
    if _floor_on:
        draw_ground(_floor_mesh, _floor_model)
    for i in range(_nobj):
        o: Obj = _objs[i]
        draw_mesh(o.mesh, o.model)
