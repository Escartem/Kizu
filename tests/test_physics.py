"""lib/phys: resting, bouncing, stacking, blocking, pushing, floating, raycasts."""
import unittest

from harness import run_vm

WORLD = '''
from phys import *
phys_init(16)
phys_gravity(-9.8)


def run(seconds):
    for i in range(round(seconds * 60)):
        phys_step(1 / 60)
'''


def vm(src):
    got, _ = run_vm(WORLD + src, ms=20000)
    assert got['finished'], 'program did not finish'
    return {k: float(v) for k, v in got['vars'].items() if not isinstance(v, str) or v[:1] in '-0123456789'}


class PhysicsTest(unittest.TestCase):
    def test_ball_comes_to_rest_and_sleeps(self):
        v = vm('''
ball = phys_sphere(0, 5, 0, 0.5, 1)
run(4)
y = ball.y
asleep = ball.asleep
''')
        self.assertAlmostEqual(v['y'], 0.5, delta=0.01)
        self.assertEqual(v['asleep'], 1)

    def test_bounce_loses_energy(self):
        v = vm('''
ball = phys_sphere(0, 3, 0, 0.5, 1)
phys_material(ball, 0.7, 0.5)
peak = 0
falling = 1
bounces = 0
for i in range(240):
    phys_step(1 / 60)
    if falling and ball.vy > 0:
        falling = 0
        bounces += 1
    if not falling and bounces == 1:
        peak = max(peak, ball.y)
''')
        self.assertEqual(v['bounces'], 1)
        # dropped from 2.5 above the ground, 0.7 bounce gives about 0.7^2 of the height
        self.assertGreater(v['peak'] - 0.5, 2.5 * 0.35)
        self.assertLess(v['peak'] - 0.5, 2.5 * 0.6)

    def test_box_stack_stays_put(self):
        v = vm('''
a = phys_box(0, 0.5, 0, 0.5, 0.5, 0.5, 5)
b = phys_box(0.1, 1.5, 0, 0.5, 0.5, 0.5, 5)
c = phys_box(-0.1, 2.5, 0.05, 0.5, 0.5, 0.5, 5)
run(3)
ay = a.y
by = b.y
cy = c.y
cx = c.x
sleeping = a.asleep + b.asleep + c.asleep
''')
        self.assertAlmostEqual(v['ay'], 0.5, delta=0.02)
        self.assertAlmostEqual(v['by'], 1.5, delta=0.03)
        self.assertAlmostEqual(v['cy'], 2.5, delta=0.04)
        self.assertAlmostEqual(v['cx'], -0.1, delta=0.02)
        self.assertEqual(v['sleeping'], 3)

    def test_wall_blocks_and_crate_gets_pushed(self):
        v = vm('''
wall = phys_box(3, 1, 0, 0.5, 1, 4, 0)
crate = phys_box(1.8, 0.5, 2, 0.5, 0.5, 0.5, 10)
player = phys_box(0, 0.9, 0, 0.3, 0.9, 0.3, 80)
phys_material(player, 0, 0)
for i in range(120):
    phys_set_velocity(player, 3, player.vy, 0)
    phys_step(1 / 60)
px = player.x
for i in range(90):
    phys_set_velocity(player, 0, player.vy, 3)
    phys_step(1 / 60)
cz = crate.z
''')
        # the wall face is at x = 2.5 and the player is 0.3 wide
        self.assertAlmostEqual(v['px'], 2.2, delta=0.02)
        self.assertGreater(v['cz'], 2.5)

    def test_floating_and_raycast(self):
        v = vm('''
phys_water(-5, -5, 5, 5, 1, 2, 2.5)
ball = phys_sphere(0, 3, 0, 0.5, 1)
run(6)
fy = ball.y
target = phys_sphere(0, 0.5, 6, 0.5, 0)
hit = phys_raycast(0, 0.5, 10, 0, 0, -1, 100, None)
t = phys_hit_t
nz = phys_hit_nz
same = hit == target
''')
        # buoyancy 2 floats half submerged: the center sits on the water level
        self.assertAlmostEqual(v['fy'], 1, delta=0.05)
        self.assertAlmostEqual(v['t'], 3.5, delta=1e-6)
        self.assertEqual(v['nz'], 1)
        self.assertEqual(v['same'], 1)

    def test_head_on_spheres_swap_speeds(self):
        v = vm('''
phys_gravity(0)
phys_ground(0, 0)
a = phys_sphere(-2, 1, 0, 0.5, 1)
b = phys_sphere(2, 1, 0, 0.5, 1)
phys_material(a, 1, 0)
phys_material(b, 1, 0)
phys_set_velocity(a, 2, 0, 0)
phys_set_velocity(b, -2, 0, 0)
run(2)
avx = a.vx
bvx = b.vx
''')
        self.assertAlmostEqual(v['avx'], -2, delta=0.01)
        self.assertAlmostEqual(v['bvx'], 2, delta=0.01)


if __name__ == '__main__':
    unittest.main()
