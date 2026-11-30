"""Worlds from Blender: the .world loader, lightmapped drawing, the heightmap, and the
shadows and light of props that move."""
import json
import os
import tempfile
import unittest

from harness import VMTestCase, compile_src, run_vm
from compiler.assets.png import encode
from compiler.assets.world import LIGHT_SCALE, nearest_level, world_levels

WHITE = (200, 200, 200, 255)


def make_world(folder):
    os.makedirs(os.path.join(folder, 'tex'), exist_ok=True)
    with open(os.path.join(folder, 'tex', 'a.png'), 'wb') as fh:
        fh.write(encode(2, 2, [[WHITE, WHITE], [WHITE, WHITE]]))
    # lightmap: left half dark, right half in full sun
    dark = round((0.1 / LIGHT_SCALE) ** (1 / 2.2) * 255)
    sun = round((1.0 / LIGHT_SCALE) ** (1 / 2.2) * 255)
    with open(os.path.join(folder, 'lightmap.png'), 'wb') as fh:
        fh.write(encode(2, 1, [[(dark, dark, dark, 255), (sun, sun, sun, 255)]]))
    # a 4 by 4 wall at z = -5 facing the camera, its lightmap split down the middle
    verts = [-2, -2, -5, 2, -2, -5, 2, 2, -5, -2, 2, -5]
    tris = [[0, 1, 2, 0, 0, 1, 0, 1, 1, 0, 0, 0, 1, 0, 1, 1],
            [0, 2, 3, 0, 0, 1, 1, 0, 1, 0, 0, 0, 1, 1, 0, 1]]
    doc = {'materials': [{'name': 'a', 'texture': 'tex/a.png'}], 'lightmap': 'lightmap.png',
           'chunks': [{'name': 'wall', 'verts': verts, 'tris': tris}],
           'colliders': [[1, 2, 3, 0.5, 0.5, 0.5]],
           'zones': [{'box': [0, 0, -5, 3, 3, 3], 'surface': 'wood', 'indoor': 1},
                     {'box': [0, 0, -5, 1, 1, 1], 'surface': 'stone'}],
           'height': {'x0': 0, 'z0': 0, 'step': 1, 'n': 2, 'h': [0, 1, 2, 3]},
           'spawn': [1, 2, 3, 45],
           'markers': [{'kind': 'torch', 'at': [1, 2, 3], 'size': 0.3}, {'kind': 'water', 'at': [4, 5, 6]}]}
    with open(os.path.join(folder, 'w.world'), 'w') as fh:
        json.dump(doc, fh)


def make_floor_world(folder):
    """An 8 by 8 m floor at y = 0 with a 16 by 16 lightmap, sunny for x < 0 and in the
    shade for x > 0, and a 1 m box prop at (-2, 0.5, 0)."""
    os.makedirs(os.path.join(folder, 'tex'), exist_ok=True)
    with open(os.path.join(folder, 'tex', 'a.png'), 'wb') as fh:
        fh.write(encode(2, 2, [[WHITE, WHITE], [WHITE, WHITE]]))
    sun = round((1.0 / LIGHT_SCALE) ** (1 / 2.2) * 255)
    shade = round((0.2 / LIGHT_SCALE) ** (1 / 2.2) * 255)
    row = [(sun, sun, sun, 255)] * 8 + [(shade, shade, shade, 255)] * 8
    with open(os.path.join(folder, 'lightmap.png'), 'wb') as fh:
        fh.write(encode(16, 16, [row] * 16))
    verts = [-4, 0, -4, 4, 0, -4, 4, 0, 4, -4, 0, 4]

    def lm(k):
        return [(verts[k * 3] + 4) / 8, 1 - (verts[k * 3 + 2] + 4) / 8]
    tris = [[a, b, c, 0, 0, 0, 0, 0, 0, 0] + lm(a) + lm(b) + lm(c) for a, b, c in ((0, 2, 1), (0, 3, 2))]
    box = {'verts': [-0.5, -0.5, 0.5, 0.5, -0.5, 0.5, 0.5, 0.5, 0.5],
           'tris': [[0, 1, 2, 0, 0, 1, 0, 1, 1, 0, 0.9, 0.9, 0.95, 0.9, 0.95, 0.95]]}
    doc = {'materials': [{'name': 'a', 'texture': 'tex/a.png'}], 'lightmap': 'lightmap.png',
           'chunks': [{'name': 'floor', 'verts': verts, 'tris': tris}],
           'props': [{'name': 'box', 'mass': 5, 'center': [-2, 0.5, 0], 'half': [0.5, 0.5, 0.5], 'chunk': box}],
           'sun': {'dir': [0, 1, 0], 'shade': 0.2, 'shade_indoor': 0.05}}
    with open(os.path.join(folder, 'w.world'), 'w') as fh:
        json.dump(doc, fh)


class WorldTest(VMTestCase):
    def test_loader_layout(self):
        with tempfile.TemporaryDirectory() as d:
            make_world(d)
            _, proj = compile_src('W = load(Path("w.world"), shades=8)\nx = W[0]\n', d)
            c = proj.compiler
            w = next(a for a in c.assets if a['kind'] == 'world')['ptr']
            rom = c.rom
            self.assertEqual(rom[w:w + 2], [1, 1])                       # 1 material, 1 chunk
            self.assertEqual(rom[w + 6:w + 10], [1, 2, 3, 45])           # spawn
            lm = rom[w + 2]
            self.assertEqual(rom[lm:lm + 2], [2, 1])
            tex = proj.list_init['_texels']
            levels = world_levels(8, 0.03, 1.3)
            self.assertEqual(tex[rom[lm + 2]], nearest_level(levels, 0.1))
            self.assertEqual(tex[rom[lm + 2] + 1], nearest_level(levels, 1.0))
            col = rom[w + 4]
            self.assertEqual(rom[col:col + 6], [1, 2, 3, 0.5, 0.5, 0.5])
            self.assertEqual(rom[w + 23], 2)                            # markers
            mk = rom[w + 24]
            self.assertEqual(rom[mk:mk + 10], [1, 1, 2, 3, 0.3, 2, 4, 5, 6, 1])

    def test_draw_and_heights(self):
        src = '''
        from raster import *
        W = load(Path("w.world"), shades=8)
        raster_init(60, 4)
        camera(0, 0, 0, 0, 0)
        raster_world(W)
        left = _ra_cb[floor(_ra_h / 2) * _ra_w + floor(_ra_w / 2) - 6]
        right = _ra_cb[floor(_ra_h / 2) * _ra_w + floor(_ra_w / 2) + 6]
        chunks = raster_world_chunks()
        h_mid = world_height(W, 0.5, 0.5)
        h_far = world_height(W, 9, 9)
        s_in = world_surface(W, 0.5, 0, -5)
        s_mid = world_surface(W, 2, 0, -5)
        s_out = world_surface(W, 9, 0, 9)
        indoor = world_indoor(W, 2, 0, -5)
        '''
        d = tempfile.mkdtemp()
        make_world(d)
        got, _ = run_vm(src, folder=d)
        v = got['vars']
        levels = world_levels(8, 0.03, 1.3)

        def shade(light):
            f = levels[nearest_level(levels, light)]
            g = min(int(200 * f + 0.5), 255)
            return g * 65536 + g * 256 + g
        self.assertEqual(float(v['left']), shade(0.1))
        self.assertEqual(float(v['right']), shade(1.0))
        self.assertEqual(float(v['chunks']), 1)
        self.assertAlmostEqual(float(v['h_mid']), 1.5, places=3)
        self.assertAlmostEqual(float(v['h_far']), 3, places=2)
        self.assertEqual([float(v[k]) for k in ('s_in', 's_mid', 's_out', 'indoor')], [1, 2, 0, 1])

    def test_prop_shadow_and_light(self):
        src = '''
        from raster import *
        W = load(Path("w.world"), shades=8)
        m = mat_new()
        p = world_prop(W, 0)
        lm = W[2]


        def tex(x, z):
            return _texels[lm[2] + floor((x + 4) * 2) + lm[0] * floor((z + 4) * 2)]


        clean = tex(-2, 0)
        transform(m, p[2], p[3], p[4], 0, 0, 0, 1)
        world_prop_move(W, 0, m)
        under = tex(-2, 0)
        far = tex(-3.9, 3.9)
        off_start = (_rw_st)[2]
        transform(m, 2, 0.5, 0, 0, 30, 0, 1)
        world_prop_move(W, 0, m)
        back = tex(-2, 0)
        dark_under = tex(2, 0)
        off_dark = (_rw_st)[2]
        light = world_light(W, -2, 1, 0)
        none = world_light(W, -2, -1, 0)
        '''
        d = tempfile.mkdtemp()
        make_floor_world(d)
        got, _ = run_vm(src, folder=d)
        v = {k: float(x) for k, x in got['vars'].items() if k in (
            'clean', 'under', 'far', 'off_start', 'back', 'dark_under', 'off_dark', 'light', 'none')}
        levels = world_levels(8, 0.03, 1.3)
        sun, shade = nearest_level(levels, 1.0), nearest_level(levels, 0.2)
        # in the sun, the shadow takes the ground down to the shade level; right under
        # the box it is at least 2 shades darker
        self.assertEqual(v['clean'], sun)
        self.assertEqual(v['under'], max(shade, sun + 2))
        self.assertEqual(v['far'], sun)
        self.assertEqual(v['off_start'], 0)
        # moved into the shade: the old spot is clean again, the new one darker, and the
        # box itself darker by the difference in light
        self.assertEqual(v['back'], sun)
        self.assertEqual(v['dark_under'], shade + 2)
        self.assertEqual(v['off_dark'], shade - sun)
        self.assertEqual(v['light'], sun)
        self.assertEqual(v['none'], -1)


if __name__ == '__main__':
    unittest.main()
