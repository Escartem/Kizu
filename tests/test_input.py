"""lib/input.py under scripted key and mouse events."""
import unittest

from harness import run_vm

PROGRAM = '''
from gfx import *
from input import *
hits = 0
releases = 0
held_frames = 0
clicks = 0
moved = 0
ax = 0
t0 = clock()
while clock() - t0 < 2.5:
    frame_sync(30)
    input_update()
    hits += key_hit("space")
    releases += key_released("space")
    held_frames += key_held("space")
    clicks += mouse_hit()
    moved += abs(mouse_dx())
    ax += axis("left arrow", "right arrow")
'''
IO = ('500:key:space:1,800:key:space:0,1200:key:space:1,1300:key:space:0,'
      '1500:mouse:100:50:1,1600:mouse:100:50:0,1800:key:right arrow:1,2000:key:right arrow:0')


class InputTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        got, _ = run_vm(PROGRAM, ms=5000, io=IO)
        names = ('hits', 'releases', 'held_frames', 'clicks', 'moved', 'ax')
        cls.v = {k: float(got['vars'][k]) for k in names}

    def test_edges_count_exactly(self):
        self.assertEqual(self.v['hits'], 2)
        self.assertEqual(self.v['releases'], 2)
        self.assertEqual(self.v['clicks'], 1)

    def test_mouse_delta(self):
        self.assertEqual(self.v['moved'], 100)

    def test_held_frames_and_axis(self):
        self.assertTrue(8 <= self.v['held_frames'] <= 16, self.v['held_frames'])    # about 400 ms at 30 fps
        self.assertTrue(3 <= self.v['ax'] <= 9, self.v['ax'])                       # about 200 ms of right arrow


if __name__ == '__main__':
    unittest.main()
