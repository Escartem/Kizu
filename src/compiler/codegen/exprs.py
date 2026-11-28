"""Expressions (x_* handlers)."""
import ast

from compiler.frontend.astutil import is_last_index
from compiler.tables import BINOPS, CMPOPS, CONSTS, STR


class ExprMixin:
    def expr(self, n, direct=False):
        m = getattr(self, 'x_' + type(n).__name__, None)
        if m is None:
            self.err(n, f'unsupported expression: {type(n).__name__}')
        if isinstance(n, ast.Call):
            return m(n, direct)
        return m(n)

    def cond(self, n):
        return self.as_bool(self.expr(n))

    def x_Constant(self, n):
        v = n.value
        if isinstance(v, bool):
            return ('num', 1 if v else 0)
        if isinstance(v, (int, float)):
            return ('num', v)
        if isinstance(v, str):
            return ('str', v)
        if v is None:
            return ('num', 0)
        self.err(n, f'unsupported constant {v!r}')

    def x_Name(self, n):
        return self.load_name(n.id, n)

    def x_Attribute(self, n):
        v = n.value
        if isinstance(v, ast.Name):
            if v.id == 'math' and n.attr in CONSTS:
                return ('num', CONSTS[n.attr])
            if v.id in self.structs:
                if n.attr == 'size':
                    return ('num', self.structs[v.id].size)
                self.err(n, f'{v.id}.{n.attr}: only .size and .array(n) exist on a struct type')
        return self.mem_read(self.field_addr(n), self.typeof(n, self.fn) == STR)

    def x_UnaryOp(self, n):
        a = self.expr(n.operand)
        if isinstance(n.op, ast.USub):
            return self.arith('sub', ('num', 0), a)
        if isinstance(n.op, ast.UAdd):
            return a
        if isinstance(n.op, ast.Not):
            return ('blk', self.not_(self.as_bool(a)))
        self.err(n, 'unsupported unary operator')

    def x_BinOp(self, n):
        if isinstance(n.op, ast.Pow):
            return self.power(n)
        op = BINOPS.get(type(n.op))
        if op is None:
            self.err(n, f'unsupported operator {type(n.op).__name__} (no bitwise ops in Scratch)')
        a = self.expr(n.left)
        b = self.expr(n.right)
        if op == 'add' and self.typeof(n, self.fn) == STR:
            return self.join(a, b)
        return self.arith(op, a, b)

    def x_JoinedStr(self, n):
        acc = ('str', '')
        for v in n.values:
            if isinstance(v, ast.FormattedValue):
                if v.format_spec is not None or v.conversion not in (-1, ord('s')):
                    self.err(n, 'f-string format specs/conversions are not supported')
                v = v.value
            acc = self.join(acc, self.expr(v))
        return acc

    def power(self, n):
        """x ** k: small integers multiply out, 0.5 is sqrt, other exponents use
        exp(k * ln x), which needs x > 0."""
        a = self.expr(n.left)
        e = self.expr(n.right)
        if a[0] == 'num' and e[0] == 'num':
            return ('num', a[1] ** e[1])
        if e[0] == 'num':
            k = e[1]
            if k == 0:
                return ('num', 1)
            if k == 0.5:
                return self.mathop('sqrt', a)
            if k == int(k) and 1 <= k <= 8:
                a = self.stable(a)
                r = a
                for _ in range(int(k) - 1):
                    r = self.arith('mul', r, a)
                return r
            if k == int(k) and -8 <= k <= -1:
                a = self.stable(a)
                r = a
                for _ in range(-int(k) - 1):
                    r = self.arith('mul', r, a)
                return self.arith('div', ('num', 1), r)
        return self.mathop('e ^', self.arith('mul', e, self.mathop('ln', a)))

    def x_BoolOp(self, n):
        code = 'operator_and' if isinstance(n.op, ast.And) else 'operator_or'
        ids = [self.as_bool(self.expr(v)) for v in n.values]
        acc = ids[0]
        for b in ids[1:]:
            acc = self.bb(code, {'OPERAND1': [2, acc], 'OPERAND2': [2, b]})
        return ('blk', acc)

    def x_Compare(self, n):
        if any(isinstance(o, (ast.In, ast.NotIn)) for o in n.ops):
            if len(n.ops) != 1:
                self.err(n, '`in` cannot be chained')
            right = n.comparators[0]
            if self.is_dict(right):
                lst = right.id + '.k'
            elif self.is_list(right):
                lst = right.id
            else:
                self.err(n, '`in` works on arrays and dicts')
            v = self.expr(n.left)
            b = self.bb('data_listcontainsitem', {'ITEM': self.J(v, 10)}, self.lf(lst))
            return ('blk', self.not_(b) if isinstance(n.ops[0], ast.NotIn) else b)
        for o in n.ops:
            if type(o) not in CMPOPS:
                self.err(n, f'unsupported comparison {type(o).__name__}')
        vals = [self.expr(x) for x in [n.left] + n.comparators]
        if len(n.ops) > 1:
            vals = [self.stable(v) for v in vals]
        terms = [self.cmp(CMPOPS[type(o)], vals[i], vals[i + 1]) for i, o in enumerate(n.ops)]
        acc = terms[0]
        for t in terms[1:]:
            acc = self.bb('operator_and', {'OPERAND1': [2, acc], 'OPERAND2': [2, t]})
        return ('blk', acc)

    def x_IfExp(self, n):
        v = self.const_eval(n.test)
        if v is not None:
            return self.expr(n.body if v else n.orelse)
        c = self.cond(n.test)
        t = self.new_temp()

        def branch(node):
            def f():
                self.emit(self.set_var(t, self.expr(node)))
            return self.capture(f)[1]
        a, b = branch(n.body), branch(n.orelse)
        self.emit(self.if_else(c, a, b))
        return ('var', t)

    def if_else(self, cond, then, els):
        inputs = {'CONDITION': [2, cond]}
        inputs.update(self.stack('SUBSTACK', then))
        if els:
            inputs.update(self.stack('SUBSTACK2', els))
            return self.p.mk('control_if_else', inputs)
        return self.p.mk('control_if', inputs)

    def idx(self, node):
        """1-based Scratch index for a 0-based index, with -1 as last."""
        if is_last_index(node):
            return ('str', 'last')
        i = self.expr(node)
        return self.arith('add', i, ('num', 1))

    def x_Subscript(self, n):
        v = n.value
        if self.is_list(v):
            return ('blk', self.p.mk('data_itemoflist', {'INDEX': self.J(self.idx(n.slice), 7)},
                                     self.lf(v.id)))
        if self.is_dict(v):
            return self.dict_get(v.id, self.expr(n.slice))
        t = self.typeof(v, self.fn)
        base = self.expr(v)
        if t == STR:
            return ('blk', self.p.mk('operator_letter_of', {'LETTER': self.J(self.idx(n.slice), 6),
                                                            'STRING': self.J(base, 10)}))
        i = self.expr(n.slice)
        if isinstance(t, tuple):          # array of structs: element address, no load
            size = self.structs[t[1]].size
            return self.arith('add', base, self.arith('mul', i, ('num', size)) if size != 1 else i)
        return self.mem_read(self.heap_addr(base, i))

    def x_Call(self, n, direct=False):
        return self.call(n, direct, False)
