"""lib/rt sharp mode: the packed image buffer, the first pass, and glass."""
import unittest

from harness import run_vm

SCENE = '''
from rt import *
r3d_init(500, 40)
set_light(-0.4, 0.8, 0.4, 0.3)
set_sky(0x6E9BD8, 0xC9D8EA, 0x4A4540)
rt_init(8)
scene_floor(0, 0xCCCCC7, 0x383B42)
'''


def vm(src):
    got, _ = run_vm(SCENE + src, ms=120000)
    assert got['finished'], 'program did not finish'
    return {k: float(v) for k, v in got['vars'].items()
            if not isinstance(v, str) or v[:1] in '-0123456789'}


class SharpTest(unittest.TestCase):
    def test_buffer_packing(self):
        v = vm('''
ray_init()
_rr_put(10, 0xFFFFFF)
_rr_put(11, 0x123456)
_rr_put(10, 0xABCDEF)
a = _rr_get(10)
b = _rr_get(11)
''')
        self.assertEqual(v['a'], 0xABCDEF)
        self.assertEqual(v['b'], 0x123456)

    def test_first_pass_colors(self):
        v = vm('''
scene_sphere(0, 1, 0, 1, material(0xD02020, DIFFUSE, 0, 0), "red")
ray_init()
camera(0, 1, 5, 0, 0)
while _rr_stage == 1:
    ray_render(1)
mid = _rr_get(176 * 480 + 240)
sky = _rr_get(8 * 480 + 16)
mr = floor(mid / 65536)
mg = floor(mid / 256) % 256
sr = floor(sky / 65536)
sb = sky % 256
''')
        self.assertGreater(v['mr'], v['mg'] + 40)       # the red sphere in the middle
        self.assertGreater(v['sb'], v['sr'])            # blue sky at the top

    def test_glass_keeps_a_straight_ray(self):
        v = vm('''
camera(0, 1, 5, 0, 0)
_rr_trace(0, 1, 5, 0, 0, -1)
open_r = _rr_r
scene_sphere(0, 1, 0, 1, material(0xFFFFFF, GLASS, 0, 0), "glass")
ray_reset()
_rr_trace(0, 1, 5, 0, 0, -1)
glass_r = _rr_r
''')
        # straight through the middle: each surface lets 96% through, and the front one
        # reflects 4% of the same sky color back
        self.assertAlmostEqual(v['glass_r'] / v['open_r'], 0.96 * 0.96 + 0.04, delta=0.005)


if __name__ == '__main__':
    unittest.main()
