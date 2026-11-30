"""The raster library: pixel textures, UV meshes, depth testing and perspective."""
import json
import math
import os
import tempfile
import unittest

from harness import VMTestCase, compile_src, run_vm
from compiler.assets.png import encode

RED = (255, 0, 0, 255)
BLUE = (0, 0, 255, 255)
GREEN = (0, 255, 0, 255)
YELLOW = (255, 255, 0, 255)


def write_png(folder, name, rows):
    with open(os.path.join(folder, name), 'wb') as fh:
        fh.write(encode(len(rows[0]), len(rows), rows))


def num(c):
    return c[0] * 65536 + c[1] * 256 + c[2]


class RasterLoadTest(unittest.TestCase):
    def test_pixels_layout(self):
        with tempfile.TemporaryDirectory() as d:
            write_png(d, 't.png', [[RED, BLUE, RED, BLUE]] * 4)
            _, proj = compile_src('T = load(Path("t.png"), pixels=1, shades=2)\nx = T[0]\n', d)
            c = proj.compiler
            ptr = c.assets[0]['ptr']
            desc = c.rom[ptr:ptr + 4 + 3 * 3]
            self.assertEqual(desc[:4], [4, 4, 2, 3])                 # 4x4, 2 shades, 3 levels
            self.assertEqual(desc[4:7], [0, 4, 4])
            self.assertEqual(desc[7:10], [32, 2, 2])                 # after 2 shades of 16 texels
            self.assertEqual(desc[10:13], [40, 1, 1])
            tex = proj.list_init['_texels']
            self.assertEqual(tex[0], num(RED))
            self.assertEqual(tex[1], num(BLUE))
            self.assertEqual(tex[16], num((128, 0, 0)))              # second shade is half bright
            self.assertEqual(tex[32], num((128, 0, 128)))            # mip averages red and blue
            self.assertEqual(len(tex), 42)

    def test_uv_mesh(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'm.obj'), 'w') as fh:
                fh.write('v 0 0 0\nv 1 0 0\nv 1 2 0\nv 0 2 0\n'
                         'vt 0 0\nvt 1 0\nvt 1 1\nvt 0 3\n'
                         'f 1/1 2/2 3/3\nf 1/1 3/3 4/4\n')
            _, proj = compile_src('M = load(Path("m.obj"), uv=1, zup=1)\nx = M[0]\n', d)
            c = proj.compiler
            ptr = c.assets[0]['ptr']
            data = c.rom[ptr:ptr + 6 + 12 + 20]
            self.assertEqual(data[:2], [4, 2])
            self.assertEqual(data[6 + 6:6 + 9], [1, 0, -2])          # (1, 2, 0) with z up
            t0 = data[18:28]
            t1 = data[28:38]
            self.assertEqual(t0[:3], [0, 1, 2])
            self.assertEqual(t0[3:9], [0, 1, 1, 1, 1, 0])            # t is 1 - v
            self.assertEqual(t0[9], 0)
            self.assertEqual(t1[9], 1)                               # v = 3 repeats


class RasterSkinTest(unittest.TestCase):
    """A .skin and a .anim move mesh vertices: two bones, two frames blended halfway."""

    def test_skin_pose_blend_and_loop(self):
        ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
        move_x = [1, 0, 0, 2, 0, 1, 0, 0, 0, 0, 1, 0]
        move_y = [1, 0, 0, 0, 0, 1, 0, 6, 0, 0, 1, 0]
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'm.obj'), 'w') as fh:
                fh.write('v 1 0 0\nv 0 1 0\nv 0 0 1\nvt 0 0\nf 1/1 2/1 3/1\n')
            with open(os.path.join(d, 'm.skin'), 'w') as fh:
                json.dump({'bones': 2, 'vertices': [[1, 0, 0, 0, 1], [0, 1, 0, 1, 1],
                                                    [0, 0, 1, 0, 0.5, 1, 0.5]]}, fh)
            with open(os.path.join(d, 'a.anim'), 'w') as fh:
                json.dump({'fps': 1, 'frames': 2, 'bones': 2,
                           'matrices': ident + ident + move_x + move_y}, fh)
            got, _ = run_vm('''
from raster import *
M = load(Path("m.obj"), uv=1)
S = load(Path("m.skin"))
A = load(Path("a.anim"))
out = array(0)


def pose(t):
    raster_pose(A, t)
    raster_skin(M, S)
    for k in range(9):
        append(out, M[6 + k])


pose(0.5)
pose(2.5)
radius = M[5]
raster_pose(A, 0.5)
raster_pose_mix(A, 0, 0.5)          # halfway back to the rest pose
raster_skin(M, S)
mixed = M[6]
length = raster_anim_length(A)
''', folder=d)
        # halfway: bone 0 moved 1 along x, bone 1 moved 3 along y; t = 2.5 loops to 0.5
        want = [2, 0, 0, 0, 4, 0, 0.5, 1.5, 1] * 2
        self.assertEqual([round(float(v), 6) for v in got['lists']['out']], want)
        self.assertAlmostEqual(float(got['vars']['radius']), math.sqrt(4 + 16 + 1) / 2)
        self.assertEqual(float(got['vars']['length']), 2)
        self.assertAlmostEqual(float(got['vars']['mixed']), 1.5)


class RasterBackdropTest(unittest.TestCase):
    def test_backdrop_fills_and_stays_after_present(self):
        with tempfile.TemporaryDirectory() as d:
            write_png(d, 'b.png', [[RED, GREEN], [BLUE, YELLOW]])     # top row first
            got, _ = run_vm('''
from raster import *
B = load(Path("b.png"), pixels=1, mips=0)
raster_init(60, 4)
raster_backdrop(B)
raster_present()
w = _ra_w
h = _ra_h
''', folder=d)
        w = int(got['vars']['w'])
        h = int(got['vars']['h'])
        cb = [int(float(c)) for c in got['lists']['_ra_cb'][:w * h]]     # sized for the stage
        self.assertEqual(cb[0], num(BLUE))                        # row 0 is the bottom
        self.assertEqual(cb[w - 1], num(YELLOW))
        self.assertEqual(cb[(h - 1) * w], num(RED))
        self.assertEqual(cb[-1], num(GREEN))


class RasterRunTest(VMTestCase):
    SETUP = '''
    from raster import *
    G = load(Path("g.png"), pixels=1, mips=0)
    Y = load(Path("y.png"), pixels=1, mips=0)
    TB = load(Path("tb.png"), pixels=1, mips=0)
    raster_init(60, 4)
    camera(0, 0, 0, 0, 0)
    ident = mat_new()


    def wall(z, h):
        m = raster_mesh_new(4, 2)
        raster_vertex(m, 0, -h, -h, z)
        raster_vertex(m, 1, h, -h, z)
        raster_vertex(m, 2, h, h, z)
        raster_vertex(m, 3, -h, h, z)
        raster_quad(m, 0, 0, 1, 2, 3, 1, 1)
        raster_bounds(m)
        return m


    def pixel(x, y):
        return _ra_cb[y * _ra_w + x]
    '''

    def folder(self):
        d = tempfile.mkdtemp()
        write_png(d, 'g.png', [[GREEN]])
        write_png(d, 'y.png', [[YELLOW]])
        write_png(d, 'tb.png', [[RED], [BLUE]])
        return d

    def test_depth_either_order(self):
        src = self.SETUP + '''
    near = wall(-4, 0.5)
    far = wall(-8, 3)
    raster_draw(far, Y, ident)
    raster_draw(near, G, ident)
    a_center = pixel(_ra_w / 2, _ra_h / 2)
    a_edge = pixel(_ra_w / 2 - 20, _ra_h / 2)
    raster_present()
    raster_draw(near, G, ident)
    raster_draw(far, Y, ident)
    b_center = pixel(_ra_w / 2, _ra_h / 2)
    b_edge = pixel(_ra_w / 2 - 20, _ra_h / 2)
    tris = raster_triangles()
    '''
        got, _ = run_vm(src, folder=self.folder())
        v = got['vars']
        for k in ('a_center', 'b_center'):
            self.assertEqual(float(v[k]), num(GREEN), k)
        for k in ('a_edge', 'b_edge'):
            self.assertEqual(float(v[k]), num(YELLOW), k)
        self.assertEqual(float(v['tris']), 4)

    def test_perspective(self):
        # a floor from z = -2 to -10: the texture switches from blue to red at z = -6,
        # which perspective puts much higher on screen than the midpoint of the quad
        src = self.SETUP + '''
    m = raster_mesh_new(4, 2)
    raster_vertex(m, 0, -1, -1, -2)
    raster_vertex(m, 1, 1, -1, -2)
    raster_vertex(m, 2, 1, -1, -10)
    raster_vertex(m, 3, -1, -1, -10)
    raster_quad(m, 0, 0, 1, 2, 3, 1, 1)
    raster_bounds(m)
    raster_draw(m, TB, ident)
    edge = -1
    x = _ra_w / 2
    for y in range(_ra_h - 1):
        if pixel(x, y) == 255 and pixel(x, y + 1) == 16711680:
            edge = y
    '''
        got, _ = run_vm(src, folder=self.folder())
        h = 360 / 4
        f = 180 / math.tan(math.radians(30)) / 4
        want = -f / 6 + h / 2 - 0.5                      # buffer row of z = -6
        self.assertLess(abs(float(got['vars']['edge']) - want), 1.5)

    def test_dots_hide_behind_walls(self):
        src = self.SETUP + '''
    raster_draw(wall(-4, 0.5), G, ident)
    raster_dot(0, 0, -6, 0.2, 0xFF0000, 1)          # behind the wall
    raster_dot(0, 0, -3, 0.2, 0x123456, 1)          # in front of it
    raster_dot(2, 0, -6, 0.2, 0x654321, 0.5)        # beside it
    queued = raster_dot_count()
    raster_present()
    raster_dots()
    left = raster_dot_count()
    '''
        got, _ = run_vm(src, folder=self.folder())
        self.assertEqual(float(got['vars']['queued']), 2)
        self.assertEqual(float(got['vars']['left']), 0)
        dots = [s for s in got['lines'] if s[4] in (255 * 16777216 + 0x123456, 128 * 16777216 + 0x654321)]
        self.assertEqual(len(dots), 2)
        # the far dot is drawn first, so the near one ends up on top
        self.assertEqual(dots[0][4] % 16777216, 0x654321)

    def test_sky_sun_and_clouds(self):
        def colors(extra):
            got, _ = run_vm('''
            from raster import *
            raster_init(60, 4)
            raster_sky(0x000080, 0x0000FF, 0x00FF00)
            ''' + extra + '''
            raster_present()
            raster_present()
            ''')
            return {s[4] % 16777216 for s in got['lines']}
        sun = colors('''
            camera(0, 0, 0, 0, 0)
            raster_sun(0, 0.1, -1, 8, 0xFFFF00)
            ''')
        self.assertIn(0xFFFF00, sun)
        clear = colors('''
            camera(0, 0, 0, 0, 60)
            raster_clouds(0, 100, 50, 0, 0, 0xFFFFFF)
            ''')
        cloudy = colors('''
            camera(0, 0, 0, 0, 60)
            raster_clouds(1, 100, 50, 0, 0, 0xFFFFFF)
            ''')

        def white(cs):
            return [c for c in cs if c // 65536 > 180 and c // 256 % 256 > 180]
        self.assertEqual(white(clear), [])
        self.assertGreater(len(white(cloudy)), 0)

    def test_pen_width_follows_hq(self):
        # the normal pen bleeds into the next row past 1 pixel; the high quality pen needs
        # wider lines to cover the corners between runs
        for hq, want in ((0, 2.002), (1, 3.5)):
            got, _ = run_vm(f'''
            tw_config(hq={hq})
            from raster import *
            raster_init(60, 2)
            width = _ra_pen
            raster_hq(1 - {hq})
            other = _ra_pen
            ''')
            self.assertAlmostEqual(float(got['vars']['width']), want, places=6)
            self.assertNotAlmostEqual(float(got['vars']['other']), want, places=3)


if __name__ == '__main__':
    unittest.main()
