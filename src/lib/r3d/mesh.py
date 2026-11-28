"""Vec3, Mesh and mesh builders."""


class Vec3:
    x: float
    y: float
    z: float


class Mesh:
    nv: int
    nt: int
    pos: list[Vec3]     # model space vertex positions
    tri: int            # nt * 4 words: vertex indices a, b, c and a color
    view: list[Vec3]    # view space positions, rewritten by draw_mesh
    nq: int
    quad: int           # nq * 5 words: vertex indices a, b, c, d and a texture


def mesh_new(nv, nt) -> Mesh:
    """Empty mesh with room for nv vertices and nt triangles."""
    return Mesh(nv, nt, Vec3.array(nv), alloc(nt * 4), Vec3.array(nv))


def mesh_from_data(d) -> Mesh:
    """Mesh over loaded .obj data, without copying it."""
    nv = d[0]
    return Mesh(nv, d[1], d + 2, d + 2 + nv * 3, Vec3.array(nv))


def mesh_vertex(m: Mesh, i, x, y, z):
    """Set vertex i."""
    v = m.pos[i]
    v.x = x
    v.y = y
    v.z = z


def mesh_tri(m: Mesh, i, a, b, c, color):
    """Set triangle i to vertices a, b, c, counter-clockwise."""
    t = m.tri + i * 4
    t[0] = a
    t[1] = b
    t[2] = c
    t[3] = color


def mesh_quad(m: Mesh, i, a, b, c, d, color):
    """Set triangles i and i + 1 to the quad a, b, c, d, counter-clockwise."""
    mesh_tri(m, i, a, b, c, color)
    mesh_tri(m, i + 1, a, c, d, color)


def mesh_cube(h, color) -> Mesh:
    """Cube from -h to h on each axis."""
    m = mesh_new(8, 12)
    for i in range(8):
        mesh_vertex(m, i, h * (i % 2 * 2 - 1), h * (floor(i / 2) % 2 * 2 - 1),
                    h * (floor(i / 4) * 2 - 1))
    mesh_quad(m, 0, 1, 3, 7, 5, color)     # +x
    mesh_quad(m, 2, 0, 4, 6, 2, color)     # -x
    mesh_quad(m, 4, 2, 6, 7, 3, color)     # +y
    mesh_quad(m, 6, 0, 1, 5, 4, color)     # -y
    mesh_quad(m, 8, 4, 5, 7, 6, color)     # +z
    mesh_quad(m, 10, 0, 2, 3, 1, color)    # -z
    return m


def mesh_box(hx, hy, hz, color) -> Mesh:
    """Box from -hx to hx, -hy to hy and -hz to hz."""
    m = mesh_cube(1, color)
    for i in range(8):
        v = m.pos[i]
        v.x *= hx
        v.y *= hy
        v.z *= hz
    return m


def mesh_torus(big, small, nu, nv, color1, color2) -> Mesh:
    """Torus around the y axis, checkered with two colors."""
    m = mesh_new(nu * nv, nu * nv * 2)
    for i in range(nu):
        u = 360 * i / nu
        for j in range(nv):
            v = 360 * j / nv
            ring = big + small * cos(v)
            mesh_vertex(m, i * nv + j, ring * cos(u), small * sin(v), ring * sin(u))
    for i in range(nu):
        i2 = (i + 1) % nu
        for j in range(nv):
            j2 = (j + 1) % nv
            col = color1 if (i + j) % 2 == 0 else color2
            mesh_quad(m, (i * nv + j) * 2, i * nv + j, i * nv + j2, i2 * nv + j2, i2 * nv + j, col)
    return m


def mesh_quads(m: Mesh, nq):
    """Give a mesh room for nq textured quads."""
    m.nq = nq
    m.quad = alloc(nq * 5)


def mesh_tex_quad(m: Mesh, i, a, b, c, d, tex):
    """Set textured quad i: a, b, c, d are its bottom left, bottom right, top right and top left."""
    q = m.quad + i * 5
    q[0] = a
    q[1] = b
    q[2] = c
    q[3] = d
    q[4] = tex


def mesh_textured_cube(h, t_px, t_nx, t_py, t_ny, t_pz, t_nz) -> Mesh:
    """Cube from -h to h with one texture per face, in the order +x, -x, +y, -y, +z, -z."""
    m = mesh_new(8, 0)
    for i in range(8):
        mesh_vertex(m, i, h * (i % 2 * 2 - 1), h * (floor(i / 2) % 2 * 2 - 1),
                    h * (floor(i / 4) * 2 - 1))
    mesh_quads(m, 6)
    mesh_tex_quad(m, 0, 5, 1, 3, 7, t_px)
    mesh_tex_quad(m, 1, 0, 4, 6, 2, t_nx)
    mesh_tex_quad(m, 2, 6, 7, 3, 2, t_py)
    mesh_tex_quad(m, 3, 0, 1, 5, 4, t_ny)
    mesh_tex_quad(m, 4, 4, 5, 7, 6, t_pz)
    mesh_tex_quad(m, 5, 1, 0, 2, 3, t_nz)
    return m


def mesh_sphere(r, nu, nv, color) -> Mesh:
    """Sphere with nu segments around and nv rings from pole to pole."""
    m = mesh_new(nu * (nv - 1) + 2, nu * (nv - 1) * 2)
    top = nu * (nv - 1)
    for j in range(1, nv):
        a = 180 * j / nv
        for i in range(nu):
            b = 360 * i / nu
            mesh_vertex(m, (j - 1) * nu + i, r * sin(a) * cos(b), r * cos(a), r * sin(a) * sin(b))
    mesh_vertex(m, top, 0, r, 0)
    mesh_vertex(m, top + 1, 0, -r, 0)
    k = 0
    for i in range(nu):
        i2 = (i + 1) % nu
        mesh_tri(m, k, top, i2, i, color)
        mesh_tri(m, k + 1, top + 1, (nv - 2) * nu + i, (nv - 2) * nu + i2, color)
        k += 2
    for j in range(nv - 2):
        for i in range(nu):
            i2 = (i + 1) % nu
            a = j * nu
            b = (j + 1) * nu
            mesh_quad(m, k, a + i, a + i2, b + i2, b + i, color)
            k += 2
    return m


def mesh_grid(n, size, color1, color2) -> Mesh:
    """Flat n by n checkerboard facing up, from -size to size on x and z."""
    m = mesh_new((n + 1) * (n + 1), n * n * 2)
    for i in range(n + 1):
        for j in range(n + 1):
            mesh_vertex(m, i * (n + 1) + j, size * (2 * j / n - 1), 0, size * (2 * i / n - 1))
    for i in range(n):
        for j in range(n):
            a = i * (n + 1) + j
            col = color1 if (i + j) % 2 == 0 else color2
            mesh_quad(m, (i * n + j) * 2, a, a + n + 1, a + n + 2, a + 1, col)
    return m
