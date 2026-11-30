"""Reading source files: modules, structs, functions, constants and globals."""
import ast
import copy
import os

from compiler.backend.project import short
from compiler.frontend.astutil import _single_name_assign, const_value, is_array_decl, is_dict_decl, tailify
from compiler.model import CompileError, Func, Struct
from compiler.tables import CONST_NAME, LIB_DIR, NUMBER_TYPES, STATIC_CALLS, STR


class LoaderMixin:
    def err(self, node, msg):
        raise CompileError(f'{self.path}:{getattr(node, "lineno", "?")}: {msg}')

    def find_module(self, name, frm, node):
        # look next to the importing file, then in the bundled lib folder
        for d in (os.path.dirname(frm), LIB_DIR):
            base = os.path.join(d, name.replace('.', os.sep))
            for cand in (base + '.py', os.path.join(base, '__init__.py')):
                if os.path.exists(cand) and os.path.abspath(cand) != os.path.abspath(frm):
                    return cand
        self.path = frm
        self.err(node, f'cannot find module {name!r}')

    def load(self, path):
        path = os.path.abspath(path)
        if path in self.loaded:
            return
        self.loaded.add(path)
        with open(path, encoding='utf-8') as fh:
            src = fh.read()
        try:
            tree = ast.parse(src, path)
        except SyntaxError as e:
            raise CompileError(f'{path}:{e.lineno}: {e.msg}')
        for s in tree.body:
            if isinstance(s, ast.ImportFrom):
                if s.module != 'math':
                    self.load(self.find_module(s.module, path, s))
            elif isinstance(s, ast.Import):
                for a in s.names:
                    if a.name != 'math':
                        self.load(self.find_module(a.name, path, s))
            elif isinstance(s, ast.FunctionDef):
                self.add_func(s, path)
            elif isinstance(s, ast.ClassDef):
                self.add_struct(s, path)
            elif (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                  and isinstance(s.value.value, str)):
                continue
            else:
                self.main.append((s, path))

    def check_new_name(self, node, name):
        if name in self.funcs or name in self.structs:
            self.err(node, f'{name!r} defined twice')

    def add_struct(self, node, path):
        self.path = path
        self.check_new_name(node, node.name)
        if node.bases or node.keywords or node.decorator_list:
            self.err(node, 'structs are plain `class Name:` blocks (no bases/decorators)')
        if node.name in NUMBER_TYPES or node.name == STR:
            self.err(node, f'{node.name!r} is a built-in type name')
        S = Struct(node, path)
        self.structs[node.name] = S
        methods = []
        for s in node.body:
            if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name):
                name, ann, val = s.target.id, s.annotation, s.value
            elif _single_name_assign(s):
                name, ann, val = s.targets[0].id, None, s.value
            elif isinstance(s, ast.FunctionDef):
                methods.append(s)
                continue
            elif isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)):
                continue
            else:
                self.err(s, 'a struct body may only hold fields (`x: float = 0`) and methods')
            if name in S.fields:
                self.err(s, f'field {name!r} declared twice')
            S.fields.append(name)
            if ann is not None:
                S.ann[name] = ann
            if val is not None:
                c = const_value(val)
                if c is None:
                    self.err(s, 'field defaults must be numeric constants')
                S.defaults[name] = c
        for m in methods:
            if not m.args.args:
                self.err(m, 'methods need a `self` parameter')
            f = self.add_func(m, path, S)
            S.methods[m.name] = f

    def add_func(self, node, path, owner=None):
        self.path = path
        f = Func(node, path, owner)
        self.check_new_name(node, f.name)
        a = node.args
        if a.defaults or a.kwonlyargs or a.vararg or a.kwarg or a.posonlyargs:
            self.err(node, 'only plain positional parameters are supported')
        for d in node.decorator_list:
            if isinstance(d, ast.Name) and d.id == 'recursive':
                f.recursive = True
            elif isinstance(d, ast.Name) and d.id == 'nowarp':
                f.warp = False
            else:
                self.err(node, 'only the @recursive and @nowarp decorators are supported')
        f.argids = [self.p.uid('a') for _ in f.params]
        if self.p.minify:
            f.proccode = short(self.nproc) + ' %s' * len(f.params)
            f.argmap = {x: short(i) for i, x in enumerate(f.params)}
        else:
            f.proccode = f.name + ' %s' * len(f.params)
            f.argmap = {x: x for x in f.params}
        self.nproc += 1
        f.body = tailify(copy.deepcopy(node.body))
        for n in ast.walk(node):
            if n is not node and isinstance(n, (ast.FunctionDef, ast.Lambda, ast.ClassDef)):
                self.err(n, 'nested functions/classes are not supported')
            if isinstance(n, ast.Global):
                f.globals.update(n.names)
        for n in ast.walk(node):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                if n.id not in f.globals and n.id not in f.locals:
                    f.locals.append(n.id)
        f.promoted = {x for x in f.params if x in f.locals}
        self.funcs[f.name] = f
        return f

    def prepare(self):
        for s, path in self.main:
            if is_array_decl(s):
                self.arrays.add(s.targets[0].id)
            elif is_dict_decl(s):
                self.dicts.add(s.targets[0].id)

        # ALL_CAPS names assigned once with a constant are folded into the code
        stores = {}

        def count(n):
            stores[n] = stores.get(n, 0) + 1
        for s, _ in self.main:
            for n in ast.walk(s):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    count(n.id)
        for f in self.funcs.values():
            for n in ast.walk(f.node):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id in f.globals:
                    count(n.id)
        kept = []
        for s, path in self.main:
            if self.is_tw_config(s):
                self.path = path
                self.tw_config(s.value)
                continue
            if _single_name_assign(s) and self.is_path_expr(s.value) and stores.get(s.targets[0].id) == 1:
                self.path = path                  # path constants exist at compile time only
                self.paths[s.targets[0].id] = self.path_eval(s.value)
                continue
            if _single_name_assign(s):
                name = s.targets[0].id
                v = const_value(s.value)
                if v is None and CONST_NAME.match(name):
                    v = self.const_eval(s.value)     # constant expressions such as STAGE_W // 2
                ok = (CONST_NAME.match(name) and stores.get(name) == 1
                      and name not in self.arrays and name not in self.dicts)
                if (ok and v is None and isinstance(s.value, ast.Call)
                        and isinstance(s.value.func, ast.Name) and s.value.func.id in STATIC_CALLS):
                    # NAME = load(...) is only built if NAME is used
                    self.lazy[name] = (s.value, path)
                    continue
                if ok and v is not None:
                    self.consts[name] = v
                    continue
            kept.append((s, path))
        self.main = kept
        self.count_assets()

        names = []
        for s, _ in self.main:
            for n in ast.walk(s):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    names.append(n.id)
        for f in self.funcs.values():
            names.extend(sorted(f.globals))
        for n in names:
            if (n not in self.gvars and n not in self.arrays and n not in self.dicts
                    and n not in self.consts):
                self.gvars.append(n)
        self.resolve_types()

    def all_nodes(self):
        for s, _ in self.main:
            yield from ast.walk(s)
        for f in self.funcs.values():
            yield from ast.walk(f.node)
        for node, _ in self.lazy.values():
            yield from ast.walk(node)

    def count_assets(self):
        """Set the TEXTURES, VECTOR_FONTS and SOUNDS constants to the number of used assets."""
        used = {n.id for n in self.all_nodes() if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        counts = {'texture': 0, 'vector_font': 0, 'sound': 0}
        lazy_nodes = set()
        for name, (node, path) in self.lazy.items():
            lazy_nodes.add(id(node))
            if name in used:
                self.path = path
                k = self.asset_kind_of(node)
                if k in counts:
                    counts[k] += 1
        for n in self.all_nodes():
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and id(n) not in lazy_nodes
                    and n.func.id in ('load', 'load_texture', 'synth')):
                k = self.asset_kind_of(n)
                if k in counts:
                    counts[k] += 1
        self.consts['TEXTURES'] = counts['texture']
        self.consts['VECTOR_FONTS'] = counts['vector_font']
        self.consts['SOUNDS'] = counts['sound']

    def is_tw_config(self, s):
        return (isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                and isinstance(s.value.func, ast.Name) and s.value.func.id == 'tw_config')

    def tw_config(self, n):
        """tw_config(...): TurboWarp project settings, as keyword arguments."""
        if n.args:
            self.err(n, 'tw_config takes keyword arguments only')
        top = {'framerate': 'framerate', 'turbo': 'turbo', 'interpolation': 'interpolation',
               'hq': 'hq', 'width': 'width', 'height': 'height'}
        runtime = {'fencing': 'fencing', 'max_clones': 'maxClones', 'misc_limits': 'miscLimits'}
        opts = {}
        for kw in n.keywords:
            v = const_value(kw.value)
            if kw.arg not in top and kw.arg not in runtime or v is None:
                self.err(n, f'tw_config: unknown option or non-constant value {kw.arg!r}')
            if kw.arg in runtime:
                opts.setdefault('runtimeOptions', {})[runtime[kw.arg]] = v
            else:
                opts[top[kw.arg]] = v
        self.p.tw_options.update(opts)
        self.consts['STAGE_W'] = opts.get('width', self.consts['STAGE_W'])
        self.consts['STAGE_H'] = opts.get('height', self.consts['STAGE_H'])
        self.consts['TW_HQ'] = int(bool(opts.get('hq', self.consts['TW_HQ'])))
