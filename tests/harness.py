"""Test harness: compile with Kizu, run in scratch-vm under node, compare the results.

    python -m unittest discover tests

Plain programs also run under CPython and every global must match. Needs node and the
packages in src/tools (cd src/tools && pnpm install).
"""
import json
import math
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
sys.path.insert(0, SRC)

from compiler import CONST_NAME, CompileError, compile_file  # noqa: E402

TOOLS = os.path.join(SRC, 'tools')
VMRUN = os.path.join(TOOLS, 'vmrun.js')
RENDER = os.path.join(TOOLS, 'render.py')
EXAMPLES = os.path.join(ROOT, 'examples')

__all__ = ['VMTestCase', 'run_vm', 'run_python', 'compile_src', 'CompileError', 'ROOT', 'EXAMPLES',
           'RENDER', 'VMRUN']


# CPython reference
def _sin(x):
    return round(math.sin(math.radians(x)) * 1e10) / 1e10


def _cos(x):
    return round(math.cos(math.radians(x)) * 1e10) / 1e10


_stack = []
SHIM = {
    'array': lambda a: list(a) if isinstance(a, list) else [0] * int(a),
    'recursive': lambda f: f,
    'floor': math.floor, 'ceil': math.ceil, 'sqrt': math.sqrt,
    'inf': math.inf, 'exp': math.exp, 'ln': math.log,
    'sin': _sin, 'cos': _cos,
    'round': lambda x: math.floor(x + 0.5),
    'push': lambda v: _stack.append(v),
    'pop': lambda: _stack.pop(),
    'append': lambda a, v: a.append(v),
    'pen_clear': lambda: None, 'pen_down': lambda: None, 'pen_up': lambda: None,
}


def run_python(src):
    ns = dict(SHIM)
    del _stack[:]
    exec(compile(src, 'prog', 'exec'), ns)
    return {k: v for k, v in ns.items()
            if not k.startswith('_') and k not in SHIM and not callable(v) and not isinstance(v, dict)}


# scratch-vm
def compile_src(src, folder, name='p', **options):
    path = os.path.join(folder, name + '.py')
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(textwrap.dedent(src))
    return path, compile_file(path, **options)


def run_vm(src, ms=None, io=None, folder=None, **options):
    """Compile and run in scratch-vm. Returns (result, project), with result['vars'] and
    result['lists'] keyed by source names."""
    options.setdefault('keep_globals', True)          # tests read the globals back
    with tempfile.TemporaryDirectory() as tmp:
        d = folder or tmp
        _, proj = compile_src(src, d, **options)
        sb, js = os.path.join(d, 'p.sb3'), os.path.join(d, 'o.json')
        proj.write_sb3(sb)
        cmd = ['node', VMRUN, sb, '--out', js]
        if ms:
            cmd += ['--ms', str(ms)]
        if io:
            cmd += ['--io', io]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise RuntimeError(r.stderr[-800:])
        with open(js) as fh:
            out = json.load(fh)
    back = {v: k for k, v in proj.symbols().items()}
    out['vars'] = {back.get(k, k): v for k, v in out['vars'].items()}
    out['lists'] = {back.get(k, k): v for k, v in out['lists'].items()}
    return out, proj


def _num(v):
    return float(v)


class VMTestCase(unittest.TestCase):
    maxDiff = None

    def check(self, src, expect=None, ignore=()):
        """Run src in scratch-vm. Every global must equal `expect`, or the CPython result."""
        src = textwrap.dedent(src)
        want = expect if expect is not None else run_python(src)
        got, _ = run_vm(src)
        self.assertTrue(got['finished'], 'program did not finish')
        problems = []
        for k, v in want.items():
            if k in ignore or CONST_NAME.match(k):       # constants are folded away
                continue
            if isinstance(v, list):
                g = got['lists'].get(k)
                if g is None or len(g) != len(v) or any(abs(_num(a) - _num(b)) > 1e-9 for a, b in zip(g, v)):
                    problems.append(f'list {k}: want {v} got {g}')
            elif isinstance(v, str):
                g = got['vars'].get(k)
                if str(g) != v:
                    problems.append(f'{k}: want {v!r} got {g!r}')
            else:
                g = got['vars'].get(k)
                if g is None or abs(_num(g) - _num(v)) > 1e-9 * max(1, abs(_num(v))):
                    problems.append(f'{k}: want {v} got {g}')
        self.assertFalse(problems, '\n' + '\n'.join(problems))
