"""Rendering: triangle fill coverage, textured stamps that Scratch would not move, 3D frames."""
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

from harness import EXAMPLES, RENDER, VMRUN, compile_src

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:          # pragma: no cover
    Image = None


def vm_frame(sb3, folder, ms=3000):
    js = os.path.join(folder, 'f.json')
    subprocess.run(['node', VMRUN, sb3, '--ms', str(ms), '--out', js], capture_output=True, timeout=120)
    return js


def render(js, png, sb3):
    r = subprocess.run([sys.executable, RENDER, js, png, sb3], capture_output=True, text=True, timeout=120)
    return r.stdout


@unittest.skipIf(Image is None, 'needs Pillow')
class FillTest(unittest.TestCase):
    def test_fill_triangle_covers_exactly(self):
        """16 random triangles, thin ones included: no interior pixel under 90% ink, no ink over 1 px outside."""
        rnd = random.Random(7)
        tris = []
        for k in range(16):
            cx, cy = -180 + (k % 4) * 120, 135 - (k // 4) * 90
            tris.append([(cx + rnd.uniform(-55, 55), cy + rnd.uniform(-40, 40)) for _ in range(3)])
        tris[12:] = [[(cx - 50, cy - 3 * i), (cx + 50, cy + 3 * i), (cx, cy + w)]
                     for i, (cx, cy), w in zip(range(4), [(-180, -135), (-60, -135), (60, -135), (180, -135)],
                                               (1.5, 4, 8, 0.6))]
        src = 'from gfx import *\npen_clear()\n' + ''.join(
            f'fill_triangle({t[0][0]:.3f}, {t[0][1]:.3f}, {t[1][0]:.3f}, {t[1][1]:.3f}, '
            f'{t[2][0]:.3f}, {t[2][1]:.3f}, 0x2050C0)\n' for t in tris)
        with tempfile.TemporaryDirectory() as d:
            _, p = compile_src(src, d)
            sb = os.path.join(d, 't.sb3')
            p.write_sb3(sb)
            js = vm_frame(sb, d)
            png = os.path.join(d, 't.png')
            render(js, png, sb)
            img = Image.open(png).convert('RGB').load()
        S = 4
        m = Image.new('L', (480 * S, 360 * S), 0)
        dr = ImageDraw.Draw(m)
        for t in tris:
            dr.polygon([((x + 240) * S, (180 - y) * S) for x, y in t], fill=255)
        exact = m.resize((480, 360), Image.BOX)
        ex, near = exact.load(), exact.filter(ImageFilter.MaxFilter(3)).load()
        miss = sum(1 for y in range(360) for x in range(480)
                   if ex[x, y] > 250 and (255 - img[x, y][0]) / 223 < 0.9)
        extra = sum(1 for y in range(360) for x in range(480) if 255 - img[x, y][0] > 64 and near[x, y] == 0)
        self.assertEqual((miss, extra), (0, 0))


class ExampleFrameTest(unittest.TestCase):
    def _frame(self, example, ms=2500):
        with tempfile.TemporaryDirectory() as d:
            sb = os.path.join(d, 'e.sb3')
            subprocess.run([sys.executable, os.path.join(os.path.dirname(EXAMPLES), 'kizu.py'),
                            os.path.join(EXAMPLES, example), '-o', sb], check=True, capture_output=True)
            js = vm_frame(sb, d, ms)
            with open(js) as fh:
                lines = json.load(fh)['lines']
            report = render(js, os.path.join(d, 'e.png'), sb) if Image else ''
        return lines, report

    def test_scene3d_draws(self):
        lines, _ = self._frame('scene3d.py')
        self.assertGreater(len(lines), 500)

    @unittest.skipIf(Image is None, 'needs Pillow')
    def test_textured_stamps_are_never_clamped_or_fenced(self):
        lines, report = self._frame('textured_cube.py')
        self.assertGreater(sum(1 for x in lines if x[0] == 'S'), 0)
        self.assertIn('size-clamped: 0  fenced: 0', report)


if __name__ == '__main__':
    unittest.main()
