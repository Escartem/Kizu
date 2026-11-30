"""The compiler: combines the passes and runs them."""
import ast
import datetime
import json
import os

from compiler.assets.system import ASSET_KINDS, AssetMixin
from compiler.backend.optimize import optimize
from compiler.backend.project import Project
from compiler.codegen.calls import CallMixin
from compiler.codegen.emit import EmitMixin
from compiler.codegen.exprs import ExprMixin
from compiler.codegen.intrinsics import IntrinsicsMixin
from compiler.codegen.stmts import StmtMixin
from compiler.frontend.loader import LoaderMixin
from compiler.frontend.typesys import TypesMixin
from compiler.model import CompileError
from compiler.tables import LIB_DIR, LIST_LIMIT, PRELUDE


class Compiler(LoaderMixin, TypesMixin, EmitMixin, ExprMixin, CallMixin, IntrinsicsMixin, StmtMixin, AssetMixin):
    """Loads the sources, resolves types, then emits the main script and the used functions."""

    def __init__(self, entry, minify=True, optimize=True, keep_globals=False, keep=(), heap_banks=1, note=True):
        self.p = Project(minify)
        self.note = note
        self.entry = os.path.abspath(entry)
        self.optimize = optimize
        self.keep_globals = keep_globals
        self.keep = set(keep)
        self.lazy = {}          # constant name: (static call node, path), built on first use
        self.funcs = {}
        self.structs = {}
        if heap_banks < 1:
            raise CompileError(f'heap banks must be at least 1, got {heap_banks}')
        self.banks = heap_banks
        self.arrays = {'_free', '_texels', '_ui_text', '_anim'}   # Scratch lists, 0-indexed in the source
        if heap_banks == 1:
            self.arrays.add('mem')
        self.dicts = set()
        self.consts = {}
        self.gvars = []
        self.gtypes = {}
        self.main = []          # (statement, path) pairs
        self.queue = []
        self.fn = None
        self.buf = []
        self.tmp = 0
        self.hidden = 0
        self.nproc = 0
        self.rom = [0]          # static data segment; mem[0] is the null word
        self.paths = {'LIB': LIB_DIR}   # path constants, LIB is the bundled lib folder
        self.assets = []        # loaded assets, for --debug assets
        self.asset_cache = {}   # (path, options): pointer
        self.ui_ids = {}        # .ui pointer: {element id: element pointer}
        self.costume_patches = []   # (rom index, bitmap index), resolved to costume numbers at the end
        self.node_here = None
        self.path = entry
        self.loaded = set()
        self.next_y = 20
        for kind, code in ASSET_KINDS.items():
            self.consts['ASSET_' + kind.upper()] = code
        self.consts['STAGE_W'] = 480
        self.consts['STAGE_H'] = 360
        self.consts['TW_HQ'] = 0
        self.consts['SOUND_CHANNELS'] = 4
        self.consts['SOUND_LOOPS'] = 1
        self.consts['LIST_LIMIT'] = LIST_LIMIT
        self.consts['HEAP_BANKS'] = heap_banks
        self.consts['HEAP_LIMIT'] = heap_banks * LIST_LIMIT
        self.load(PRELUDE)
        self.load(entry)
        self.prepare()

    def prologue(self):
        """Green-flag setup: reset globals, rebuild memory from the static segment."""
        self.fn = None
        self.buf = []
        for g in self.gvars:
            self.emit(self.set_var(g, ('num', 0)))
        for g in ('_spitch', '_span'):          # sound effects, which Scratch resets too
            if g in self.p.vars:
                self.emit(self.set_var(g, ('num', 0)))
        if any(self.bank(b) in self.p.lists for b in range(self.banks)):
            if len(self.rom) > self.banks * LIST_LIMIT:
                raise CompileError(f'static data needs {len(self.rom)} words, more than the heap holds '
                                   f'({self.banks * LIST_LIMIT}): compile with more --heap-banks')
            for b in range(self.banks):
                self.emit(self.p.mk('data_deletealloflist', fields=self.lf(self.bank(b))))
            for b in range(self.banks):
                self.copy_rom(b, self.rom[b * LIST_LIMIT:(b + 1) * LIST_LIMIT])
        if '_romsz' in self.p.vars:
            self.emit(self.set_var('_romsz', ('num', len(self.rom))))
        for name in ('_free', '_stack'):
            if name in self.p.lists:
                self.emit(self.p.mk('data_deletealloflist', fields=self.lf(name)))
        return self.buf

    def copy_rom(self, b, words):
        """Fill bank b with its part of the static segment."""
        mem = self.lf(self.bank(b))
        if len(words) == 1:
            self.emit(self.p.mk('data_addtolist', {'ITEM': self.J(('num', words[0]), 10)}, mem))
        if len(words) < 2:
            return
        name = '_rom' if b == 0 else f'_rom{b}'
        self.p.list_init[name] = words
        rom = self.lf(name)
        self.emit(self.set_var('_rc', ('num', 0)))
        body = [self.change_var('_rc', ('num', 1)),
                self.p.mk('data_addtolist', {'ITEM': self.J(('blk', self.p.mk(
                    'data_itemoflist', {'INDEX': self.J(('var', '_rc'), 7)}, rom)), 10)}, mem)]
        count = ('blk', self.p.mk('data_lengthoflist', fields=rom))
        self.emit(self.p.mk('control_repeat', dict({'TIMES': self.J(count, 6)},
                                                    **self.stack('SUBSTACK', body))))

    def compile_func_body(self, f):
        self.fn = f
        self.path = f.path
        self.buf = []
        self.hidden = 0
        for x in f.params:
            if x in f.promoted:
                self.tmp = 0
                self.emit(self.set_var(self.local_name(f, x), ('arg', x)))
        pre = self.buf
        ids = pre + self.body(f.body, tail=True)
        self.fn = None
        return ids

    def build_function(self, f):
        before = len(self.p.blocks)
        if f.recursive:
            snap = set(self.p.blocks)
            self.compile_func_body(f)      # first pass counts the temps
            for k in [k for k in self.p.blocks if k not in snap]:
                del self.p.blocks[k]
            f.saved = [self.local_name(f, x) for x in f.locals] + \
                      [f'{f.name}._t{i}' for i in range(f.max_temps)]
        ids = self.compile_func_body(f)
        self.fn = f                        # argument names resolve through f.argmap
        reps = {}
        for aid, name in zip(f.argids, f.params):
            reps[aid] = [1, self.p.mk('argument_reporter_string_number',
                                      fields={'VALUE': [f.argmap[name], None]}, shadow=True)]
        self.fn = None
        names = [f.argmap[x] for x in f.params]
        mut = {'tagName': 'mutation', 'children': [], 'proccode': f.proccode,
               'argumentids': json.dumps(f.argids, separators=(',', ':')),
               'argumentnames': json.dumps(names, separators=(',', ':')),
               'argumentdefaults': json.dumps([''] * len(f.params), separators=(',', ':')),
               'warp': 'true' if f.warp else 'false'}
        proto = self.p.mk('procedures_prototype', reps, mutation=mut, shadow=True)
        d = self.p.mk('procedures_definition', {'custom_block': [1, proto]},
                      top=True, pos=(560, self.next_y))
        self.p.chain([d] + ids)
        self.next_y += max(200, 14 * (len(self.p.blocks) - before))

    def compile_all(self):
        self.fn = None
        self.buf = []
        self.hidden = 0
        for s, path in self.main:
            self.path = path
            self.stmt(s)
        body = self.buf
        self.next_y = 20 + 40 * (len(body) + 8)
        while self.queue:
            self.build_function(self.queue.pop(0))
        # costume numbers are final only now, since ord() may add glyph costumes
        for idx, k in self.costume_patches:
            self.rom[idx] = self.p.first_bitmap_costume() + k
        ids = self.prologue() + body
        self.buf = []
        hat = self.p.mk('event_whenflagclicked', top=True, pos=(20, 20))
        self.p.chain([hat] + ids)
        if self.optimize:
            self.p.stats = optimize(self.p, self.kept_names())
        self.p.compiler = self          # for --debug views
        if self.note:
            self.p.note = {'source': os.path.basename(self.entry), 'rom': len(self.rom), 'banks': self.banks,
                           'time': datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %z')}
        return self.p

    def kept_names(self):
        """Names the cleanup must keep. With keep_globals, that includes the entry file's globals."""
        names = {k for n in self.keep for k in (n, n + '.k', n + '.v')} | {'_panic'}
        if not self.keep_globals:
            return names
        for s, path in self.main:
            if os.path.abspath(path) != self.entry:
                continue
            for n in ast.walk(s):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    names |= {n.id, n.id + '.k', n.id + '.v'}
        return names


def compile_file(path, minify=True, optimize=True, keep_globals=False, keep=(), heap_banks=1, note=True):
    return Compiler(path, minify, optimize, keep_globals, keep, heap_banks, note).compile_all()
