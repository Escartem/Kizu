"""The command line: building, --debug files, errors."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

from harness import EXAMPLES, ROOT
from compiler import VERSION

KIZU = os.path.join(ROOT, 'kizu.py')


def kizu(*args):
    return subprocess.run([sys.executable, KIZU, *args], capture_output=True, text=True, timeout=120)


class CliTest(unittest.TestCase):
    def test_debug_views_go_to_files(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, 'build', 'game.sb3')
            r = kizu(os.path.join(EXAMPLES, 'spin.py'), '-o', out, '--debug', 'all')
            self.assertEqual(r.returncode, 0, r.stderr)
            for view in ('py', 'pseudo', 'assets'):
                path = os.path.join(d, 'build', f'game.debug.{view}')
                self.assertTrue(os.path.getsize(path) > 0, view)
            with open(os.path.join(d, 'build', 'game.debug.pseudo'), encoding='utf-8') as fh:
                text = fh.read()
            self.assertIn('when flag clicked:', text)
            self.assertIn('def fill_triangle(', text)          # original names, from a minified build

    def test_debug_dir_and_selection(self):
        with tempfile.TemporaryDirectory() as d:
            r = kizu(os.path.join(EXAMPLES, 'spin.py'), '-o', os.path.join(d, 's.sb3'),
                    '--debug', 'py', '--debug-dir', os.path.join(d, 'views'))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(os.listdir(os.path.join(d, 'views')), ['s.debug.py'])

    def test_bad_view_and_compile_error(self):
        with tempfile.TemporaryDirectory() as d:
            r = kizu(os.path.join(EXAMPLES, 'spin.py'), '-o', os.path.join(d, 's.sb3'), '--debug', 'nope')
            self.assertEqual(r.returncode, 1)
            self.assertIn('unknown --debug view', r.stderr)
            bad = os.path.join(d, 'bad.py')
            with open(bad, 'w') as fh:
                fh.write('x = undefined_name\n')
            r = kizu(bad, '-o', os.path.join(d, 'b.sb3'))
            self.assertEqual(r.returncode, 1)
            self.assertIn("undefined name 'undefined_name'", r.stderr)

    def test_build_note_and_version(self):
        r = kizu('--version')
        self.assertEqual(r.stdout.strip(), f'Kizu {VERSION}')
        with tempfile.TemporaryDirectory() as d:
            notes = []
            for extra in ([], ['--no-note']):
                out = os.path.join(d, f'n{len(extra)}.sb3')
                r = kizu(os.path.join(EXAMPLES, 'spin.py'), '-o', out, *extra)
                self.assertEqual(r.returncode, 0, r.stderr)
                proj = json.loads(zipfile.ZipFile(out).read('project.json'))
                notes.append(proj['targets'][0]['comments'].get('kizu_build'))
            self.assertIn(f'Built with Kizu {VERSION}', notes[0]['text'])
            self.assertIn('source: spin.py', notes[0]['text'])
            self.assertIsNone(notes[1])


if __name__ == '__main__':
    unittest.main()
