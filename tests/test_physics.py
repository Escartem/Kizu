"""lib/phys: resting, bouncing, stacking, blocking, pushing, floating, raycasts, tumbling,
terrain."""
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
phys_lock_rotation(player)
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

    def test_friction_on_static_boxes(self):
        # a floor made of a static box, as in worlds: sliding boxes slow down, stay on top
        # and fall asleep, whatever their weight
        got, _ = run_vm('''
        from phys import *
        phys_init(8)
        phys_ground(0, 0)
        floor = phys_box(0, 0.05, 0, 5, 0.05, 5, 0)
        a = phys_box(0, 0.22, 0, 0.08, 0.12, 0.08, 1)
        b = phys_box(2, 0.45, 0, 0.4, 0.35, 0.4, 10)
        phys_material(a, 0.05, 0.6)
        phys_material(b, 0.05, 0.6)
        phys_set_velocity(a, -1.2, 0, 0)
        phys_set_velocity(b, -1.2, 0, 0)
        for k in range(60):
            phys_step(1 / 30)
        speed = abs(a.vx) + abs(b.vx)
        a_y = a.y
        b_y = b.y
        asleep = a.asleep + b.asleep
        ''')
        v = got['vars']
        self.assertEqual(float(v['speed']), 0)
        self.assertAlmostEqual(float(v['a_y']), 0.22, delta=0.01)
        self.assertAlmostEqual(float(v['b_y']), 0.45, delta=0.01)
        self.assertEqual(float(v['asleep']), 2)

    def test_tilted_box_lands_flat(self):
        # dropped on an edge, a box tips onto a face and sleeps there
        v = vm('''
b = phys_box(0, 2, 0, 0.5, 0.25, 0.4, 5)
phys_set_rotation(b, 0, 0, 1, 35)
run(5)
y = b.y
up = abs(b.r4)
asleep = b.asleep
''')
        self.assertAlmostEqual(v['y'], 0.25, delta=0.02)
        self.assertGreater(v['up'], 0.99)
        self.assertEqual(v['asleep'], 1)

    def test_tall_box_tips_over_when_pushed_high(self):
        v = vm('''
b = phys_box(0, 1, 0, 0.2, 1, 0.2, 10)
run(1)
phys_push_at(b, 25, 0, 0, 0, 1.9, 0)
run(4)
y = b.y
up = abs(b.r4)
''')
        # lying on its side: the long axis is horizontal and the center 0.2 up
        self.assertAlmostEqual(v['y'], 0.2, delta=0.03)
        self.assertLess(v['up'], 0.05)

    def test_off_center_push_spins_a_crate(self):
        v = vm('''
crate = phys_box(0, 0.5, 0, 0.5, 0.5, 0.5, 10)
player = phys_box(-2, 0.9, 0.45, 0.3, 0.9, 0.3, 80)
phys_material(player, 0, 0)
phys_lock_rotation(player)
for i in range(90):
    phys_set_velocity(player, 2, player.vy, 0)
    phys_step(1 / 60)
turn = abs(crate.r2)
upright = abs(player.r4)
moved = crate.x
''')
        self.assertGreater(v['moved'], 0.5)
        self.assertGreater(v['turn'], 0.05)          # it turned around y
        self.assertEqual(v['upright'], 1)

    def test_terrain(self):
        # a slope rising 1 in 4 along x: bodies land on it instead of the plane at y = 0,
        # and a ball rolls down
        v = vm('''
hm = alloc(125)
hm[0] = -10
hm[1] = -10
hm[2] = 2
hm[3] = 11
for j in range(11):
    for i in range(11):
        hm[4 + j * 11 + i] = i * 0.5
phys_ground(0, 0)
phys_terrain(hm)
crate = phys_box(4, 6, 0, 0.4, 0.4, 0.4, 10)
phys_material(crate, 0, 0.9)
ball = phys_sphere(6, 9, 4, 0.3, 1)
run(1.5)
crate_gap = crate.y - ((crate.x + 10) / 4 + 0.4 / cos(atan(0.25)))
ball_x0 = ball.x
run(1.5)
ball_x1 = ball.x
ball_gap = ball.y - ((ball.x + 10) / 4 + 0.3 / cos(atan(0.25)))
spin = abs(ball.wz)
crate_asleep = crate.asleep
''')
        self.assertAlmostEqual(v['crate_gap'], 0, delta=0.05)
        self.assertEqual(v['crate_asleep'], 1)
        self.assertLess(v['ball_x1'], v['ball_x0'] - 0.5)
        self.assertAlmostEqual(v['ball_gap'], 0, delta=0.03)
        self.assertGreater(v['spin'], 1)

    def test_events_name_the_bodies(self):
        v = vm('''
phys_event_speed(1)
a = phys_box(0, 2, 0, 0.3, 0.3, 0.3, 4)
b = phys_box(0, 4, 0, 0.3, 0.3, 0.3, 4)
ground_hits = 0
box_hits = 0
for i in range(120):
    phys_step(1 / 60)
    for k in range(phys_event_count()):
        e = phys_event(k)
        if e[4] == 0 and e[5] == a:
            ground_hits += 1
        if e[4] == a and e[5] == b:
            box_hits += 1
''')
        self.assertGreaterEqual(v['ground_hits'], 1)
        self.assertGreaterEqual(v['box_hits'], 1)

    def test_raycast_turned_box(self):
        v = vm('''
phys_ground(0, 0)
phys_gravity(0)
b = phys_box(0, 0, 0, 1, 1, 1, 0)
phys_set_rotation(b, 0, 1, 0, 45)
hit = phys_raycast(-5, 0, 0, 1, 0, 0, 100, None)
t = phys_hit_t
nx = phys_hit_nx
nz = phys_hit_nz
''')
        self.assertAlmostEqual(v['t'], 5 - 2 ** 0.5, delta=1e-4)
        self.assertAlmostEqual(abs(v['nx']), 0.7071, delta=1e-3)
        self.assertAlmostEqual(abs(v['nz']), 0.7071, delta=1e-3)


if __name__ == '__main__':
    unittest.main()
