"""Static types: None for numbers and raw pointers, STR, a struct name, or ('list', struct)."""
import ast

from compiler.tables import NUMBER_TYPES, STR


class TypesMixin:
    def parse_type(self, ann):
        if ann is None:
            return None
        if isinstance(ann, ast.Constant) and isinstance(ann.value, str):
            try:
                ann = ast.parse(ann.value, mode='eval').body
            except SyntaxError:
                self.err(ann, f'bad type {ann.value!r}')
        if isinstance(ann, ast.Name):
            if ann.id == STR:
                return STR
            if ann.id in self.structs:
                return ann.id
            if ann.id in NUMBER_TYPES:
                return None
            self.err(ann, f'unknown type {ann.id!r}')
        if (isinstance(ann, ast.Subscript) and isinstance(ann.value, ast.Name)
                and ann.value.id in ('list', 'array')):
            inner = self.parse_type(ann.slice)
            if isinstance(inner, str):
                return ('list', inner)
            if inner is None:
                return None
        self.err(ann, 'unsupported type annotation (use a struct name, list[Struct] or int/float)')

    def set_type(self, env, name, t, node):
        if t is None:
            return False
        cur = env.get(name)
        if cur is None:
            env[name] = t
            return True
        if cur != t:
            self.err(node, f'{name!r} is used as both {cur} and {t}')
        return False

    def resolve_types(self):
        for S in self.structs.values():
            self.path = S.path
            for fld in S.fields:
                S.types[fld] = self.parse_type(S.ann.get(fld))
        for f in self.funcs.values():
            self.path = f.path
            for a in f.node.args.args:
                t = self.parse_type(a.annotation)
                if t:
                    f.vtypes[a.arg] = t
            if f.owner and f.params[0] not in f.vtypes:
                f.vtypes[f.params[0]] = f.owner.name
            f.rtype = self.parse_type(f.node.returns)
            for n in ast.walk(f.node):
                if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                    env = self.gtypes if n.target.id in f.globals else f.vtypes
                    self.set_type(env, n.target.id, self.parse_type(n.annotation), n)
        for s, path in self.main:
            self.path = path
            for n in ast.walk(s):
                if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                    self.set_type(self.gtypes, n.target.id, self.parse_type(n.annotation), n)
        # propagate through plain assignments until nothing changes
        for _ in range(10):
            changed = False
            for s, path in self.main:
                self.path = path
                for n in ast.walk(s):
                    if isinstance(n, ast.Assign):
                        t = self.typeof(n.value, None)
                        for tg in n.targets:
                            if isinstance(tg, ast.Name):
                                changed |= self.set_type(self.gtypes, tg.id, t, n)
            for f in self.funcs.values():
                self.path = f.path
                for n in ast.walk(f.node):
                    if isinstance(n, ast.Assign):
                        t = self.typeof(n.value, f)
                        for tg in n.targets:
                            if isinstance(tg, ast.Name):
                                env = self.gtypes if tg.id in f.globals else f.vtypes
                                changed |= self.set_type(env, tg.id, t, n)
            if not changed:
                break

    def is_struct(self, t):
        return isinstance(t, str) and t in self.structs

    def typeof(self, n, f):
        if isinstance(n, ast.Constant):
            return STR if isinstance(n.value, str) else None
        if isinstance(n, ast.JoinedStr):
            return STR
        if isinstance(n, ast.BinOp):
            if isinstance(n.op, ast.Add) and STR in (self.typeof(n.left, f), self.typeof(n.right, f)):
                return STR
            return None
        if isinstance(n, ast.Name):
            if f and n.id not in f.globals and (n.id in f.params or n.id in f.locals):
                return f.vtypes.get(n.id)
            return self.gtypes.get(n.id)
        if isinstance(n, ast.Call):
            fn = n.func
            if isinstance(fn, ast.Name):
                if fn.id in ('str', 'chr'):
                    return STR
                if fn.id in self.structs:
                    return fn.id
                if fn.id in self.funcs:
                    return self.funcs[fn.id].rtype
                return None
            if isinstance(fn, ast.Attribute):
                v = fn.value
                if isinstance(v, ast.Name) and v.id in self.structs:
                    if fn.attr == 'array':
                        return ('list', v.id)
                    m = self.structs[v.id].methods.get(fn.attr)
                    return m.rtype if m else None
                if isinstance(v, ast.Name) and (v.id in self.arrays or v.id in self.dicts
                                                or v.id == 'math'):
                    return None
                m = self.find_method(v, fn.attr, f, quiet=True)
                return m.rtype if m else None
            return None
        if isinstance(n, ast.Attribute):
            S = self.struct_of(n.value, n.attr, f, quiet=True)
            return S.types.get(n.attr) if S else None
        if isinstance(n, ast.Subscript):
            t = self.typeof(n.value, f)
            if t == STR:
                return STR
            return t[1] if isinstance(t, tuple) else None
        if isinstance(n, ast.IfExp):
            return self.typeof(n.body, f) or self.typeof(n.orelse, f)
        return None

    def struct_of(self, base, attr, f, quiet=False):
        """The struct that `base.attr` refers to."""
        t = self.typeof(base, f)
        if self.is_struct(t):
            S = self.structs[t]
            if attr in S.fields:
                return S
            if quiet:
                return None
            self.err(base, f'struct {t} has no field {attr!r}')
        cands = [S for S in self.structs.values() if attr in S.fields]
        if len(cands) == 1:
            return cands[0]
        if quiet:
            return None
        if not cands:
            self.err(base, f'no struct has a field {attr!r}')
        self.err(base, f'field {attr!r} exists in several structs '
                       f'({", ".join(S.name for S in cands)}): annotate the variable\'s type')

    def find_method(self, base, attr, f, quiet=False):
        t = self.typeof(base, f)
        if self.is_struct(t):
            m = self.structs[t].methods.get(attr)
            if m or quiet:
                return m
            self.err(base, f'struct {t} has no method {attr!r}')
        cands = [S.methods[attr] for S in self.structs.values() if attr in S.methods]
        if len(cands) == 1:
            return cands[0]
        if quiet:
            return None
        if not cands:
            self.err(base, f'unknown method {attr!r}')
        self.err(base, f'method {attr!r} exists in several structs: annotate the variable\'s type')
