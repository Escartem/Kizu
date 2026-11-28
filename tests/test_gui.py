"""The gui library: .ui parsing and layout, clicks, sliders and toggles."""
import os
import tempfile
import unittest

from harness import CompileError, VMTestCase, compile_src, run_vm

UI = '''
# a test layout
theme button w=100 h=30
panel box w=200 h=200
  button ok text="OK" y=40
  slider vol w=100 y=-10 min=0 max=10 value=5
  toggle opt text="On" y=-50
label corner anchor=top_left x=4 y=-4 text="hi"
panel stack w=120 layout=column gap=4 padding=10 visible=no
  button a h=20
  button b h=20
'''


def ui_folder(text=UI):
    d = tempfile.mkdtemp()
    with open(os.path.join(d, 'm.ui'), 'w') as fh:
        fh.write(text)
    return d


class GuiLoadTest(unittest.TestCase):
    def test_layout_data(self):
        d = ui_folder()
        _, proj = compile_src('from gui import *\nM = load(Path("m.ui"))\nx = ui_id(M, "b")\n', d)
        c = proj.compiler
        from compiler.assets.ui import FIELDS
        ptr = c.assets[-1]['ptr']
        n = len(FIELDS)
        self.assertEqual(c.rom[ptr], 8)                              # elements
        ids = c.ui_ids[ptr]

        def field(name, f):
            return c.rom[ids[name] + FIELDS.index(f)]
        self.assertEqual(field('ok', 'parent'), ids['box'])
        self.assertEqual(field('box', 'parent'), 0)
        self.assertEqual(field('ok', 'w'), 100)                      # from the theme
        self.assertEqual(field('corner', 'anchor'), 6)               # top_left
        self.assertEqual(field('a', 'anchor'), 7)                    # column children hang from the top
        self.assertEqual(field('a', 'y'), -10)
        self.assertEqual(field('b', 'y'), -34)
        self.assertEqual(field('stack', 'h'), 64)                    # 10 + 20 + 4 + 20 + 10
        self.assertEqual(field('stack', 'visible'), 0)
        self.assertEqual(proj.list_init['_ui_text'][c.rom[ids['ok'] + FIELDS.index('text')]], 'OK')
        self.assertEqual(ids['ok'] - ids['box'], n)

    def test_errors(self):
        for text, msg in (('panel p\n  button x foo=1\n', "unknown key 'foo'"),
                          ('blob\n', "unknown element 'blob'"),
                          ('button a\n  label b\n', 'only panels'),
                          ('button a\nbutton a\n', 'used twice')):
            d = ui_folder(text)
            with self.assertRaises(CompileError) as e:
                compile_src('from gui import *\nM = load(Path("m.ui"))\nx = M[0]\n', d)
            self.assertIn(msg, str(e.exception))
        d = ui_folder()
        with self.assertRaises(CompileError) as e:
            compile_src('from gui import *\nM = load(Path("m.ui"))\nx = ui_id(M, "nope")\n', d)
        self.assertIn("no element 'nope'", str(e.exception))


class GuiRunTest(VMTestCase):
    def test_mouse(self):
        # box is centered: ok at (0, 40), the slider from -50 to 50 at y = -10, the toggle at y = -50
        src = '''
        from gui import *
        M = load(Path("m.ui"))
        ok = ui_id(M, "ok")
        vol = ui_id(M, "vol")
        opt = ui_id(M, "opt")
        clicks = 0
        changes = 0
        frames = 0
        while timer() < 1.4:
            ui_update(M)
            clicks += ui_clicked(ok)
            changes += ui_changed(vol)
            frames += 1
        value = ui_value(vol)
        toggled = ui_value(opt)
        '''
        io = ('100:mouse:0:40:1,200:mouse:0:40:0,'               # click OK
              '300:mouse:90:40:1,400:mouse:90:40:0,'             # outside: no click
              '500:mouse:0:-10:1,600:mouse:25:-10:1,700:mouse:200:-10:1,800:mouse:25:-10:1,'
              '900:mouse:25:-10:0,'                              # drag the slider to 75%
              '1000:mouse:-5:-50:1,1100:mouse:-5:-50:0')       # toggle the checkbox
        got, _ = run_vm(src, ms=8000, io=io, folder=ui_folder())
        v = got['vars']
        self.assertEqual(float(v['clicks']), 1)
        self.assertAlmostEqual(float(v['value']), 7.5, places=3)
        self.assertGreater(float(v['changes']), 0)
        self.assertEqual(float(v['toggled']), 1)                 # it starts at 0, the click sets 1
