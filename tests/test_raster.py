"""The raster library: pixel textures, UV meshes, depth testing and perspective."""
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


if __name__ == '__main__':
    unittest.main()
