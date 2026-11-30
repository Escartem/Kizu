"""lib/fx: water waves spread and fade, emitters keep a steady count, particles are drawn."""
import unittest

from harness import run_vm


def vm(src):
    got, _ = run_vm(src, ms=20000)
    assert got['finished'], 'program did not finish'
    return {k: float(v) for k, v in got['vars'].items()
            if not isinstance(v, str) or v[:1] in '-0123456789'}, got


class FxTest(unittest.TestCase):
    def test_waves_spread_then_fade(self):
        v, _ = vm('''
from fx import *
water = water_init(0, 0, 10, 20, 1, 0x3070C0)
water_drop(5, 5, 0.15)
ring = 0
for i in range(20):
    water_update(1 / 30)
    ring = max(ring, abs(water_height(7, 5) - 1))
for i in range(600):
    water_update(1 / 30)
calm = abs(water_height(5, 5) - 1) + abs(water_height(7, 5) - 1)
''')
        self.assertGreater(v['ring'], 0.02)           # the wave reached 2 units away
        self.assertLess(v['calm'], 0.002)             # and died down

    def test_sized_emitters_and_readout(self):
        # a torch at a third of the size: smaller particles that rise less; fx_particle
        # reads them out for other renderers, and water_sim runs without a mesh
        v, _ = vm('''
from fx import *
fx_init(200, 2)
fire = fx_emitter(FIRE, 0, 0, 0, 40, 0)
torch = fx_emitter(FIRE, 10, 0, 0, 40, 0)
fx_emitter_size(torch, 0.3)
for i in range(60):
    fx_update(1 / 60)
big = 0
small = 0
big_top = 0
small_top = 0
for i in range(fx_capacity()):
    if fx_particle(i):
        if fx_px < 5:
            big = max(big, fx_psize)
            big_top = max(big_top, fx_py)
        else:
            small = max(small, fx_psize)
            small_top = max(small_top, fx_py)
water_sim(0, 0, 4, 8, 1)
water_drop(2, 2, 0.1)
for i in range(3):
    water_update(1 / 30)
dip = 1 - water_height(2, 2)
''')
        self.assertAlmostEqual(v['small'] / v['big'], 0.3, delta=0.02)
        self.assertLess(v['small_top'], v['big_top'] * 0.5)
        self.assertGreater(v['dip'], 0.01)

    def test_fountain_and_fire(self):
        v, got = vm('''
from fx import *
r3d_init(400, 60)
fx_init(300, 4)
fountain = fx_emitter(DROP, 0, 0, 0, 40, 0.1)
fire = fx_emitter(FIRE, 5, 0, 0, 30, 0.3)
counts = array(0)
top = 0
for i in range(180):
    fx_update(1 / 60)
    counts.append(fx_count())
for i in range(300):
    p = _fx_parts[i]
    if p.life > 0 and p.kind == FIRE:
        top = max(top, p.y)
camera(0, 2, 12, 0, 0)
begin_frame()
fx_draw()
queued = _nfaces
''')
        counts = [float(c) for c in got['lists']['counts']]
        # drops live about 0.9 s and fire about 0.75 s, at 40 + 30 per second
        steady = sum(counts[-60:]) / 60
        self.assertGreater(steady, 40)
        self.assertLess(steady, 75)
        self.assertGreater(v['top'], 0.8)               # flames rise
        self.assertGreater(v['queued'], 30)             # and particles are queued as faces


if __name__ == '__main__':
    unittest.main()
