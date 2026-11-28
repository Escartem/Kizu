"""Dead code/data cleanup and compile-time folding."""
import tempfile
import unittest

from harness import compile_src, run_vm

PROGRAM = '''
DEBUG = 0
BIG = static([1, 2, 3])          # never used: must not reach the project
unused = array(50)               # written, never read
scratch = 0
def helper(x):
    return x * 3
def debug_dump():
    return 42
total = 0
for i in range(10):
    scratch = scratch + i        # dead: only feeds itself
    total += helper(i)
if DEBUG:
    total = debug_dump()         # folded away, so debug_dump is never compiled
out = array(0)
out.append(total)                # `out` is kept: it is what we look at
'''


class CleanupTest(unittest.TestCase):
    def test_dead_code_and_data_removed(self):
        with tempfile.TemporaryDirectory() as d:
            _, lean = compile_src(PROGRAM, d, minify=False, keep={'out'})
            _, fat = compile_src(PROGRAM, d, minify=False, optimize=False)
        for name in ('scratch', 'unused'):
            self.assertNotIn(name, lean.vars)
            self.assertNotIn(name, lean.lists)
        procs = [b.get('mutation', {}).get('proccode', '') for b in lean.blocks.values()]
        self.assertFalse(any('debug_dump' in p for p in procs), 'debug_dump compiled although DEBUG is 0')
        self.assertNotIn(3, lean.list_init.get('_rom', []), 'unused static data was emitted')
        self.assertLess(len(lean.blocks), len(fat.blocks))

    def test_result_survives_cleanup(self):
        got, _ = run_vm(PROGRAM, keep_globals=False, keep={'out'})
        self.assertEqual([float(x) for x in got['lists']['out']], [135.0])

    def test_short_circuit_folding(self):
        # `TEXTURES and x` folds to false without textures
        src = '''
        def tex_only():
            return 1
        x = 5
        r = 0
        if TEXTURES and x > 1:
            r = tex_only()
        '''
        with tempfile.TemporaryDirectory() as d:
            _, p = compile_src(src, d, minify=False, keep_globals=True)
        procs = [b.get('mutation', {}).get('proccode', '') for b in p.blocks.values()]
        self.assertFalse(any('tex_only' in x for x in procs))


if __name__ == '__main__':
    unittest.main()
