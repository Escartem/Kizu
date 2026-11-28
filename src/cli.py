"""Command line interface. Run through kizu.py at the project root."""
import argparse
import json
import os
import sys

from compiler.driver import compile_file
from compiler.model import CompileError
from compiler.version import VERSION


def main(argv=None):
    ap = argparse.ArgumentParser(description='Compile a Python-subset program to a Scratch 3 .sb3')
    ap.add_argument('--version', action='version', version=f'Kizu {VERSION}')
    ap.add_argument('source')
    ap.add_argument('-o', '--output')
    ap.add_argument('--json', action='store_true', help='also write project.json next to the sb3')
    ap.add_argument('--names', action='store_true',
                    help='keep readable variable/procedure names (default: minified)')
    ap.add_argument('--keep-vars', action='store_true',
                    help="keep the main file's globals even if never read (for monitors)")
    ap.add_argument('--heap-banks', type=int, default=1, metavar='N',
                    help='split the heap over N lists of 200,000 words each (default 1)')
    ap.add_argument('--no-note', action='store_true',
                    help='leave out the build note (version, time, stats) on the stage')
    ap.add_argument('--no-opt', action='store_true', help='skip dead code/variable cleanup')
    ap.add_argument('--debug', default='',
                    help='comma-separated views: py (lowered source), pseudo (decompiled final blocks), '
                         'assets, or all')
    ap.add_argument('--debug-dir', help='folder for the --debug files (default: next to the .sb3)')
    args = ap.parse_args(argv)
    out = args.output or os.path.splitext(args.source)[0] + '.sb3'
    try:
        proj = compile_file(args.source, minify=not args.names, optimize=not args.no_opt,
                            keep_globals=args.keep_vars, heap_banks=args.heap_banks, note=not args.no_note)
    except CompileError as e:
        print(f'error: {e}', file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    proj.write_sb3(out)
    if args.debug:
        from compiler.debug import VIEWS
        views = list(VIEWS) if args.debug == 'all' else args.debug.split(',')
        bad = [v for v in views if v not in VIEWS]
        if bad:
            print(f'error: unknown --debug view(s) {", ".join(bad)} ({", ".join(VIEWS)}, all)', file=sys.stderr)
            return 1
        stem = os.path.splitext(os.path.basename(out))[0]
        folder = args.debug_dir or os.path.dirname(out) or '.'
        os.makedirs(folder, exist_ok=True)
        for v in views:
            path = os.path.join(folder, f'{stem}.debug.{v}')
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write(VIEWS[v](proj.compiler, proj) + '\n')
            print(f'  debug: {path}')
    if args.json:
        with open(os.path.splitext(out)[0] + '.json', 'w') as fh:
            json.dump(proj.project_json()[0], fh, indent=1)
    size = os.path.getsize(out)
    extra = ''
    if proj.stats:
        extra = f' (cleanup removed {proj.stats["blocks"]} blocks, {proj.stats["declarations"]} vars/lists)'
    print(f'{out}: {len(proj.blocks)} blocks, {len(proj.vars)} variables, '
          f'{len(proj.lists)} lists, {size / 1024:.1f} KiB{extra}')
    return 0
