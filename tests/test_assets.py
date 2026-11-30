"""The asset system: load(Path(...)) for every kind, paths, errors, unused assets."""
import os
import tempfile
import unittest

from harness import EXAMPLES, ROOT, CompileError, compile_src, run_vm

ASSETS = os.path.join(EXAMPLES, 'assets').replace('\\', '/')


class AssetTest(unittest.TestCase):
    def test_every_kind_loads_with_its_kind_word(self):
        src = f'''
        A = Path("{ASSETS}")
        MESH = load(A / "gem.obj", color=0x00FF00, fit=1)
        TEX = load(A / "tex" / "bricks.png")
        SND = load(A / "sfx" / "blip.wav")
        STROKE = load(LIB / "fonts" / "futural.jhf")
        VEC = load(LIB / "fonts" / "DejaVuSans-Bold.ttf", colors=[0xFFFFFF, 0xFF0000])
        k_mesh = asset_kind(MESH)
        k_tex = asset_kind(TEX)
        k_snd = asset_kind(SND)
        k_stroke = asset_kind(STROKE)
        k_vec = asset_kind(VEC)
        nv = MESH[0]
        tex_w = TEX[0]
        snd_no = SND[0]
        vec_colors = VEC[1]
        '''
        got, proj = run_vm(src)
        v = {k: float(x) for k, x in got['vars'].items() if k.startswith(('k_', 'nv', 'tex', 'snd', 'vec'))}
        self.assertEqual((v['k_mesh'], v['k_stroke'], v['k_vec'], v['k_tex'], v['k_snd']), (1, 2, 3, 4, 5))
        self.assertEqual((v['nv'], v['tex_w'], v['snd_no'], v['vec_colors']), (18, 16, 1, 2))
        self.assertEqual(len(proj.sounds), 1)
        svg = [b for b in proj.bitmaps if len(b) > 6 and b[6] == 'svg']
        self.assertEqual(len(svg), 2 * 94)             # one glyph costume per char and colour

    def test_unused_assets_are_not_included(self):
        src = f'''
        BIG = load(Path("{ASSETS}") / "tex" / "bricks.png")
        SND = load(Path("{ASSETS}") / "sfx" / "coin.wav")
        x = 1
        '''
        with tempfile.TemporaryDirectory() as d:
            _, p = compile_src(src, d)
        self.assertEqual(p.bitmaps, [])
        self.assertEqual(p.sounds, [])

    def test_errors_name_the_problem(self):
        cases = {
            'load(Path("nope.png"))': 'cannot find',
            'load(Path("x.xyz"))': 'no loader',
            f'load(Path("{ASSETS}/tex/bricks.png"), fit=2)': 'no option',
            'load("a" + "b")': 'expected a path',
        }
        for code, message in cases.items():
            with self.subTest(code=code), tempfile.TemporaryDirectory() as d:
                with self.assertRaises(CompileError) as cm:
                    compile_src(f'X = 0\ny = {code}\n', d)
                self.assertIn(message, str(cm.exception))

    def test_path_is_compile_time_only(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(CompileError) as cm:
            compile_src('P = Path("a")\nn = 1 + P\n', d)      # x = P would only alias the path
        self.assertIn('compile time', str(cm.exception))

    def test_mp3_length(self):
        # variable bitrate, with a LAME tag: the loop the game's audio step made is 37 s exactly
        import os
        from compiler.assets.audio import probe
        path = os.path.join(ROOT, 'game', 'assets', 'music', 'town.mp3')
        if not os.path.exists(path):
            self.skipTest('game music not built')
        with open(path, 'rb') as fh:
            fmt, rate, samples = probe(fh.read(), '.mp3')
        self.assertEqual(fmt, 'mp3')
        self.assertAlmostEqual(samples / rate, 37.0, places=2)


if __name__ == '__main__':
    unittest.main()
