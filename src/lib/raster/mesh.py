"""Meshes with texture coordinates, in the layout load(..., uv=1) produces:

    [nv, nt, center x y z, radius, x y z per vertex,
     a b c u0 t0 u1 t1 u2 t2 wrap per triangle]

u and t go from 0 to 1 across the texture, t from the top. wrap is 1 when the texture
repeats on that triangle.
"""

RA_TRI = 10                 # words per triangle


def raster_mesh_new(nv, nt):
    """Allocate a mesh with nv vertices and nt triangles."""
    m = alloc(6 + nv * 3 + nt * RA_TRI)
    m[0] = nv
    m[1] = nt
    return m


def raster_vertex(m, i, x, y, z):
    p = m + 6 + i * 3
    p[0] = x
    p[1] = y
    p[2] = z


def raster_triangle(m, i, a, b, c, u0, t0, u1, t1, u2, t2):
    """Triangle i through vertices a, b, c (counter-clockwise from the front)."""
    p = m + 6 + m[0] * 3 + i * RA_TRI
    p[0] = a
    p[1] = b
    p[2] = c
    p[3] = u0
    p[4] = t0
    p[5] = u1
    p[6] = t1
    p[7] = u2
    p[8] = t2
    lo = min(min(min(u0, u1), min(u2, t0)), min(t1, t2))
    hi = max(max(max(u0, u1), max(u2, t0)), max(t1, t2))
    p[9] = (lo < 0) or (hi > 1)


def raster_quad(m, i, a, b, c, d, us, ts):
    """Triangles i and i + 1 for the quad a, b, c, d (counter-clockwise from the front,
    a at the bottom left). The texture repeats us times across and ts times up."""
    raster_triangle(m, i, a, b, c, 0, ts, us, ts, us, 0)
    raster_triangle(m, i + 1, a, c, d, 0, ts, us, 0, 0, 0)


def raster_bounds(m):
    """Compute the bounding sphere after the vertices are set."""
    nv = m[0]
    p = m + 6
    x0 = p[0]
    y0 = p[1]
    z0 = p[2]
    x1 = x0
    y1 = y0
    z1 = z0
    for i in range(nv):
        x0 = min(x0, p[0])
        y0 = min(y0, p[1])
        z0 = min(z0, p[2])
        x1 = max(x1, p[0])
        y1 = max(y1, p[1])
        z1 = max(z1, p[2])
        p += 3
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    cz = (z0 + z1) / 2
    m[2] = cx
    m[3] = cy
    m[4] = cz
    r = 0
    p = m + 6
    for i in range(nv):
        dx = p[0] - cx
        dy = p[1] - cy
        dz = p[2] - cz
        r = max(r, dx * dx + dy * dy + dz * dz)
        p += 3
    m[5] = sqrt(r)


def raster_grid(w, d, nx, nz, tile):
    """Flat w by d grid of nx by nz cells, centered, facing up (+y). The texture repeats
    tile times per unit. Cells get their own light, so use small cells near lights."""
    m = raster_mesh_new((nx + 1) * (nz + 1), nx * nz * 2)
    for j in range(nz + 1):
        for i in range(nx + 1):
            raster_vertex(m, j * (nx + 1) + i, w * (i / nx - 0.5), 0, d * (j / nz - 0.5))
    cu = w / nx * tile
    cv = d / nz * tile
    k = 0
    for j in range(nz):
        for i in range(nx):
            a = (j + 1) * (nx + 1) + i
            d0 = j * (nx + 1) + i
            u0 = i * cu
            v0 = j * cv
            raster_triangle(m, k, a, a + 1, d0 + 1, u0, v0 + cv, u0 + cu, v0 + cv, u0 + cu, v0)
            raster_triangle(m, k + 1, a, d0 + 1, d0, u0, v0 + cv, u0 + cu, v0, u0, v0)
            k += 2
    raster_bounds(m)
    return m


def raster_box(hx, hy, hz, tile):
    """Box with half sizes hx, hy, hz. The texture repeats tile times per unit, or covers
    each face once when tile is 0."""
    m = raster_mesh_new(24, 12)
    _ra_box_face(m, 0, -hx, -hy, hz, hx, -hy, hz, hx, hy, hz, -hx, hy, hz, hx * 2, hy * 2, tile)
    _ra_box_face(m, 1, hx, -hy, -hz, -hx, -hy, -hz, -hx, hy, -hz, hx, hy, -hz, hx * 2, hy * 2, tile)
    _ra_box_face(m, 2, hx, -hy, hz, hx, -hy, -hz, hx, hy, -hz, hx, hy, hz, hz * 2, hy * 2, tile)
    _ra_box_face(m, 3, -hx, -hy, -hz, -hx, -hy, hz, -hx, hy, hz, -hx, hy, -hz, hz * 2, hy * 2, tile)
    _ra_box_face(m, 4, -hx, hy, hz, hx, hy, hz, hx, hy, -hz, -hx, hy, -hz, hx * 2, hz * 2, tile)
    _ra_box_face(m, 5, -hx, -hy, -hz, hx, -hy, -hz, hx, -hy, hz, -hx, -hy, hz, hx * 2, hz * 2, tile)
    raster_bounds(m)
    return m


def _ra_box_face(m, f, ax, ay, az, bx, by, bz, cx, cy, cz, dx, dy, dz, w, h, tile):
    v = f * 4
    raster_vertex(m, v, ax, ay, az)
    raster_vertex(m, v + 1, bx, by, bz)
    raster_vertex(m, v + 2, cx, cy, cz)
    raster_vertex(m, v + 3, dx, dy, dz)
    us = 1
    ts = 1
    if tile > 0:
        us = w * tile
        ts = h * tile
    raster_quad(m, f * 2, v, v + 1, v + 2, v + 3, us, ts)
