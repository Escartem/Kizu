"""Block emission helpers, operands, arithmetic, memory access and name resolution."""
import ast

from compiler.backend.project import fmt
from compiler.tables import ARITH, BINOPS, CMP_FOLD, CONSTS, FOLD1, FOLD2, LIST_LIMIT


class EmitMixin:
    def emit(self, bid):
        self.buf.append(bid)

    def capture(self, fn):
        saved, self.buf = self.buf, []
        try:
            r = fn()
            return r, self.buf
        finally:
            self.buf = saved

    def body(self, stmts, tail=False):
        saved, self.buf = self.buf, []
        try:
            for i, s in enumerate(stmts):
                self.stmt(s, tail and i == len(stmts) - 1)
            return self.buf
        finally:
            self.buf = saved

    def stack(self, key, ids):
        """Input entry holding a statement list."""
        if not ids:
            return {}
        return {key: [2, self.p.chain(ids)]}

    def new_temp(self):
        name = f'{self.fn.name}._t{self.tmp}' if self.fn else f'_t{self.tmp}'
        self.tmp += 1
        if self.fn:
            self.fn.max_temps = max(self.fn.max_temps, self.tmp)
        self.p.var(name)
        return name

    def hidden_var(self):
        """A loop counter that lives across the loop body."""
        name = f'_i{self.hidden}'
        self.hidden += 1
        if self.fn:
            if name not in self.fn.locals:
                self.fn.locals.append(name)
            name = self.local_name(self.fn, name)
        self.p.var(name)
        return name

    def lf(self, name):
        return {'LIST': self.p.lref(name)}

    def J(self, op, t=4, d=''):
        """Scratch input array for an operand."""
        k, v = op
        if k == 'num':
            return [1, [t, fmt(v)]]
        if k == 'str':
            return [1, [10, v]]
        if k == 'var':
            return [3, [12] + self.p.vref(v), [t, d]]
        if k == 'arg':
            rid = self.p.mk('argument_reporter_string_number',
                            fields={'VALUE': [self.fn.argmap[v], None]})
            return [3, rid, [t, d]]
        if k == 'blk':
            return [3, v, [t, d]]
        raise AssertionError(op)

    def set_var(self, name, op):
        return self.p.mk('data_setvariableto', {'VALUE': self.J(op, 10)},
                         {'VARIABLE': self.p.vref(name)})

    def change_var(self, name, op):
        return self.p.mk('data_changevariableby', {'VALUE': self.J(op)},
                         {'VARIABLE': self.p.vref(name)})

    def stable(self, op):
        """Make an operand safe to use twice, since reporter blocks cannot be shared."""
        if op[0] == 'blk':
            t = self.new_temp()
            self.emit(self.set_var(t, op))
            return ('var', t)
        return op

    def bb(self, opcode, inputs, fields=None):
        bid = self.p.mk(opcode, inputs, fields)
        self.p.boolean.add(bid)
        return bid

    def not_(self, bid):
        return self.bb('operator_not', {'OPERAND': [2, bid]})

    def cmp(self, op, a, b):
        if op == 'ne':
            return self.not_(self.cmp('eq', a, b))
        if op == 'le':
            return self.not_(self.cmp('gt', a, b))
        if op == 'ge':
            return self.not_(self.cmp('lt', a, b))
        code = {'eq': 'operator_equals', 'lt': 'operator_lt', 'gt': 'operator_gt'}[op]
        return self.bb(code, {'OPERAND1': self.J(a, 10), 'OPERAND2': self.J(b, 10)})

    def as_bool(self, op):
        if op[0] == 'blk' and op[1] in self.p.boolean:
            return op[1]
        return self.not_(self.cmp('eq', op, ('num', 0)))

    def arith(self, op, a, b):
        if a[0] == 'num' and b[0] == 'num':
            try:
                return ('num', FOLD2[op](a[1], b[1]))
            except (ZeroDivisionError, OverflowError):
                pass
        if op == 'floordiv':
            return self.mathop('floor', self.arith('div', a, b))
        return ('blk', self.p.mk(ARITH[op], {'NUM1': self.J(a), 'NUM2': self.J(b)}))

    def join(self, a, b):
        if a[0] in ('num', 'str') and b[0] in ('num', 'str'):
            return ('str', (a[1] if a[0] == 'str' else fmt(a[1])) + (b[1] if b[0] == 'str' else fmt(b[1])))
        return ('blk', self.p.mk('operator_join', {'STRING1': self.J(a, 10), 'STRING2': self.J(b, 10)}))

    def const_eval(self, n):
        """Value of an expression made only of literals and constants, else None."""
        if isinstance(n, ast.Constant):
            return n.value if isinstance(n.value, (int, float, bool)) else None
        if isinstance(n, ast.Name):
            f = self.fn
            if f and (n.id in f.params or n.id in f.locals) and n.id not in f.globals:
                return None
            return self.consts.get(n.id)
        if isinstance(n, ast.UnaryOp):
            v = self.const_eval(n.operand)
            if v is None:
                return None
            return {ast.Not: lambda: not v, ast.USub: lambda: -v, ast.UAdd: lambda: v}.get(
                type(n.op), lambda: None)()
        if isinstance(n, ast.BoolOp):
            vals = [self.const_eval(x) for x in n.values]
            # fold `CONST and x` when CONST is false
            if isinstance(n.op, ast.And) and any(v is not None and not v for v in vals):
                return False
            if isinstance(n.op, ast.Or) and any(v is not None and v for v in vals):
                return True
            if None in vals:
                return None
            return all(vals) if isinstance(n.op, ast.And) else any(vals)
        if isinstance(n, ast.Compare):
            vals = [self.const_eval(x) for x in [n.left] + n.comparators]
            if None in vals or any(type(o) not in CMP_FOLD for o in n.ops):
                return None
            return all(CMP_FOLD[type(o)](a, b) for o, a, b in zip(n.ops, vals, vals[1:]))
        if isinstance(n, ast.BinOp) and type(n.op) in BINOPS:
            a, b = self.const_eval(n.left), self.const_eval(n.right)
            if a is None or b is None:
                return None
            try:
                return FOLD2[BINOPS[type(n.op)]](a, b)
            except (ZeroDivisionError, OverflowError):
                return None
        return None

    def mathop(self, op, a):
        if a[0] == 'num' and op in FOLD1:
            try:
                return ('num', FOLD1[op](a[1]))
            except ValueError:
                pass
        return ('blk', self.p.mk('operator_mathop', {'NUM': self.J(a)},
                                 {'OPERATOR': [op, None]}))

    # a pointer is a 0-based index into mem: word k of p is Scratch item p + k + 1.
    # With several banks, item i lives in bank (i - 1) // LIST_LIMIT. See TECHNICAL.md.
    def bank(self, b):
        return 'mem' if b == 0 else f'_mem{b}'

    def bank_parts(self, addr):
        """(bank, local index) pairs that may hold item addr."""
        if self.banks == 1:
            return [(0, addr)]
        if addr[0] == 'num':
            b = min(max(int(addr[1] - 1) // LIST_LIMIT, 0), self.banks - 1)
            return [(b, ('num', addr[1] - b * LIST_LIMIT))]
        addr = self.stable(addr)
        return [(b, self.arith('sub', addr, ('num', b * LIST_LIMIT))) for b in range(self.banks)]

    def mem_read(self, addr, text=False):
        # out of range items read as "", so the sum (or join, for text) is the one real item
        out = None
        for b, i in self.bank_parts(addr):
            item = ('blk', self.p.mk('data_itemoflist', {'INDEX': self.J(i, 7)}, self.lf(self.bank(b))))
            if out is None:
                out = item
            elif text:
                out = self.join(out, item)
            else:
                out = self.arith('add', out, item)
        return out

    def mem_write(self, addr, v):
        # replacing an out of range item does nothing, so every bank gets the write
        parts = self.bank_parts(addr)
        if len(parts) > 1:
            v = self.stable(v)
        for b, i in parts:
            self.emit(self.p.mk('data_replaceitemoflist',
                                {'INDEX': self.J(i, 7), 'ITEM': self.J(v, 10)}, self.lf(self.bank(b))))

    def mem_len(self):
        out = None
        for b in range(self.banks):
            n = ('blk', self.p.mk('data_lengthoflist', fields=self.lf(self.bank(b))))
            out = n if out is None else self.arith('add', out, n)
        return out

    def heap_addr(self, base, i):
        """Scratch item index of word i of base."""
        if base[0] == 'num':
            return self.arith('add', ('num', base[1] + 1), i)
        if i[0] == 'num':
            return self.arith('add', base, ('num', i[1] + 1))
        return self.arith('add', self.arith('add', base, i), ('num', 1))

    def field_addr(self, n):
        S = self.struct_of(n.value, n.attr, self.fn)
        return self.heap_addr(self.expr(n.value), ('num', S.off(n.attr)))

    def is_list(self, node):
        return isinstance(node, ast.Name) and node.id in self.arrays

    def is_dict(self, node):
        return isinstance(node, ast.Name) and node.id in self.dicts

    def local_name(self, f, name):
        return f'{f.name}.{name}'

    def load_name(self, name, node):
        f = self.fn
        if f:
            if name in f.params and name not in f.promoted:
                return ('arg', name)
            if name in f.locals and name not in f.globals:
                return ('var', self.local_name(f, name))
        if name in self.arrays or name in self.dicts:
            self.err(node, f'{name!r} is a Scratch list: index it or use len()/methods on it')
        if name in self.paths:
            self.err(node, f'{name!r} is a Path: paths only exist at compile time (pass it to load())')
        if name in self.lazy:
            node, path = self.lazy.pop(name)
            here, self.path = self.path, path
            self.consts[name] = getattr(self, 'bi_' + node.func.id)(node)[1]
            self.path = here
        if name in self.consts:
            return ('num', self.consts[name])
        if name in self.gvars:
            return ('var', name)
        if name in CONSTS:
            return ('num', CONSTS[name])
        if name in self.structs:
            self.err(node, f'struct {name!r} used as a value (call it to allocate one)')
        self.err(node, f'undefined name {name!r}')

    def store_name(self, name, node):
        f = self.fn
        if f and name in f.locals and name not in f.globals:
            return self.local_name(f, name)
        if name in self.arrays or name in self.dicts:
            self.err(node, f'cannot reassign {name!r} (assign to its elements)')
        if name in self.consts or name in self.lazy:
            self.err(node, f'{name!r} is a constant')
        if name in self.gvars:
            if f and name not in f.globals:
                self.err(node, f'assigning to global {name!r} needs a `global {name}` declaration')
            return name
        self.err(node, f'cannot assign to {name!r}')

    def arr_ref(self, node):
        if not self.is_list(node):
            self.err(node, 'expected an array name here')
        return self.lf(node.id)
