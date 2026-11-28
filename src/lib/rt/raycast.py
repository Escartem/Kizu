"""Ray casting, camera rays and picking."""

from r3d import *

RT_EPS = 0.001
# ray_cast results
hit_t = 0
hit_obj: Obj = None     # None and hit_floor 0 when nothing was hit
hit_floor = 0
hit_nx = 0              # unit normal facing the ray
hit_ny = 0
hit_nz = 0
hit_r = 0               # albedo at the hit, from 0 to 1
hit_g = 0
hit_b = 0
# camera_ray results
ray_ox = 0
ray_oy = 0
ray_oz = 0
ray_dx = 0
ray_dy = 0
ray_dz = 0


def ray_cast(ox, oy, oz, dx, dy, dz):
    """Closest hit along a ray with a unit direction. Returns the distance, or inf.
    Also sets the hit_* globals."""
    global hit_t, hit_obj, hit_floor, hit_nx, hit_ny, hit_nz, hit_r, hit_g, hit_b
    best = inf
    obj = 0
    tri = 0
    for i in range(_nobj):
        o: Obj = _objs[i]
        px = ox - o.x
        py = oy - o.y
        pz = oz - o.z
        b = px * dx + py * dy + pz * dz
        disc = b * b - (px * px + py * py + pz * pz - o.r2)
        if disc > 0:
            sq = sqrt(disc)
            if o.kind == 0:
                t = -b - sq
                if t <= RT_EPS:
                    t = -b + sq             # starting inside: where the ray leaves
                if t > RT_EPS and t < best:
                    best = t
                    obj = o
                    tri = 0
            elif -b + sq > RT_EPS and -b - sq < best:
                # the bounding sphere was hit: test the triangles
                world = o.world
                t3 = o.mesh.tri
                for j in range(o.mesh.nt):
                    va = world[t3[0]]
                    vb = world[t3[1]]
                    vc = world[t3[2]]
                    e1x = vb.x - va.x
                    e1y = vb.y - va.y
                    e1z = vb.z - va.z
                    e2x = vc.x - va.x
                    e2y = vc.y - va.y
                    e2z = vc.z - va.z
                    qx = dy * e2z - dz * e2y
                    qy = dz * e2x - dx * e2z
                    qz = dx * e2y - dy * e2x
                    det = e1x * qx + e1y * qy + e1z * qz
                    if abs(det) > 0.0000000001:
                        inv = 1 / det
                        sx = ox - va.x
                        sy = oy - va.y
                        sz = oz - va.z
                        u = (sx * qx + sy * qy + sz * qz) * inv
                        if u >= 0 and u <= 1:
                            rx = sy * e1z - sz * e1y
                            ry = sz * e1x - sx * e1z
                            rz = sx * e1y - sy * e1x
                            v = (dx * rx + dy * ry + dz * rz) * inv
                            if v >= 0 and u + v <= 1:
                                t = (e2x * rx + e2y * ry + e2z * rz) * inv
                                if t > RT_EPS and t < best:
                                    best = t
                                    obj = o
                                    tri = t3
                    t3 += 4
    floor_hit = 0
    if _floor_on and dy < 0:
        t = (_floor_y - oy) / dy
        if t > RT_EPS and t < best:
            best = t
            obj = 0
            floor_hit = 1
    hit_t = best
    hit_obj = obj
    hit_floor = floor_hit
    if floor_hit:
        hit_nx = 0
        hit_ny = 1
        hit_nz = 0
        hx = ox + dx * best
        hz = oz + dz * best
        c = _floor_c1 if (floor(hx) + floor(hz)) % 2 == 0 else _floor_c2
        hit_r = floor(c / 65536) / 255
        hit_g = floor(c / 256) % 256 / 255
        hit_b = c % 256 / 255
    elif obj:
        o: Obj = obj
        mt = o.mat
        hit_r = mt.cr
        hit_g = mt.cg
        hit_b = mt.cb
        if tri:
            world = o.world
            va = world[tri[0]]
            vb = world[tri[1]]
            vc = world[tri[2]]
            e1x = vb.x - va.x
            e1y = vb.y - va.y
            e1z = vb.z - va.z
            e2x = vc.x - va.x
            e2y = vc.y - va.y
            e2z = vc.z - va.z
            nx = e1y * e2z - e1z * e2y
            ny = e1z * e2x - e1x * e2z
            nz = e1x * e2y - e1y * e2x
            if o.own_colors:
                c = tri[3]
                hit_r = floor(c / 65536) / 255
                hit_g = floor(c / 256) % 256 / 255
                hit_b = c % 256 / 255
        else:
            nx = ox + dx * best - o.x
            ny = oy + dy * best - o.y
            nz = oz + dz * best - o.z
        k = sqrt(nx * nx + ny * ny + nz * nz)
        if nx * dx + ny * dy + nz * dz > 0:
            k = -k
        hit_nx = nx / k
        hit_ny = ny / k
        hit_nz = nz / k
    return best


def camera_ray(sx, sy):
    """Set ray_o* and ray_d* to the camera ray through stage point (sx, sy)."""
    global ray_ox, ray_oy, ray_oz, ray_dx, ray_dy, ray_dz
    v = _view
    a = sx / _focal
    b = sy / _focal
    dx = v[0] * a + v[4] * b - v[8]
    dy = v[1] * a + v[5] * b - v[9]
    dz = v[2] * a + v[6] * b - v[10]
    k = sqrt(dx * dx + dy * dy + dz * dz)
    ray_ox = _cam_x
    ray_oy = _cam_y
    ray_oz = _cam_z
    ray_dx = dx / k
    ray_dy = dy / k
    ray_dz = dz / k


def pick(sx, sy) -> Obj:
    """The object under stage point (sx, sy), or None. The floor gives None."""
    camera_ray(sx, sy)
    ray_cast(ray_ox, ray_oy, ray_oz, ray_dx, ray_dy, ray_dz)
    return hit_obj
