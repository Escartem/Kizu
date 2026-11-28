"""Math, random, lists, the stack and static data."""
import ast
import math

from compiler.backend.project import fmt


class CoreIntrinsics:
    def bi_round(self, n):
        (a,) = self.argv(n, 1)
        if a[0] == 'num':
            return ('num', math.floor(a[1] + 0.5))
        return ('blk', self.p.mk('operator_round', {'NUM': self.J(a)}))

    def random_input(self, op, node):
        # Scratch returns whole numbers unless an input looks fractional, so keep 1.0 as 1.0
        if op[0] == 'num' and isinstance(op[1], float) and op[1].is_integer():
            return [1, [4, f'{op[1]:.1f}']]
        if op[0] == 'num' and isinstance(node, ast.Constant) and isinstance(node.value, float):
            return [1, [4, repr(float(op[1]))]]
        return self.J(op)

    def bi_random(self, n):
        """random(a, b), inclusive. Whole numbers unless an argument is a float."""
        a, b = self.argv(n, 2)
        return ('blk', self.p.mk('operator_random', {'FROM': self.random_input(a, n.args[0]),
                                                     'TO': self.random_input(b, n.args[1])}))

    def bi_rnd(self, n):
        """Random float between 0 and 1."""
        self.argv(n, 0)
        return ('blk', self.p.mk('operator_random', {'FROM': [1, [4, '0']], 'TO': [1, [4, '1.0']]}))

    def bi_min(self, n):
        return self.minmax(n, 'lt')

    def bi_max(self, n):
        return self.minmax(n, 'gt')

    def minmax(self, n, c):
        if len(n.args) < 2:
            self.err(n, 'needs at least 2 arguments')
        ops = [self.stable(self.expr(a)) for a in n.args]
        acc = ops[0]
        for o in ops[1:]:
            if acc[0] == 'num' and o[0] == 'num':
                acc = ('num', min(acc[1], o[1]) if c == 'lt' else max(acc[1], o[1]))
                continue
            t = self.new_temp()
            cond = self.cmp(c, acc, o)
            self.emit(self.if_else(cond, [self.set_var(t, acc)], [self.set_var(t, o)]))
            acc = ('var', t)
        return acc

    def bi_len(self, n):
        if len(n.args) != 1:
            self.err(n, 'len() takes one array or dict')
        a = n.args[0]
        if self.is_dict(a):
            return ('blk', self.p.mk('data_lengthoflist', fields=self.lf(a.id + '.k')))
        if self.is_list(a):
            return ('blk', self.p.mk('data_lengthoflist', fields=self.arr_ref(a)))
        v = self.expr(a)                       # a string, or the digits of a number
        if v[0] in ('str', 'num'):
            return ('num', len(v[1] if v[0] == 'str' else fmt(v[1])))
        return ('blk', self.p.mk('operator_length', {'STRING': self.J(v, 10)}))

    def bi_append(self, n):
        if len(n.args) != 2:
            self.err(n, 'append(array, value)')
        lf = self.arr_ref(n.args[0])
        v = self.expr(n.args[1])
        self.emit(self.p.mk('data_addtolist', {'ITEM': self.J(v, 10)}, lf))

    def bi_push(self, n):
        (v,) = self.argv(n, 1)
        self.use_stack()
        self.emit(self.p.mk('data_addtolist', {'ITEM': self.J(v, 10)}, self.lf('_stack')))

    def bi_pop(self, n):
        self.argv(n, 0)
        self.use_stack()
        t = self.new_temp()
        self.emit(self.set_var(t, self.stack_top()))
        self.emit(self.stack_drop())
        return ('var', t)

    def bi_sizeof(self, n):
        if len(n.args) != 1 or not isinstance(n.args[0], ast.Name) or n.args[0].id not in self.structs:
            self.err(n, 'sizeof(StructName)')
        return ('num', self.structs[n.args[0].id].size)

    def const_args(self, n, what):
        out = []
        for a in n.args:
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                out.append(a.value)
                continue
            v = self.expr(a)
            if v[0] != 'num':
                self.err(n, f'{what}: arguments must be compile-time constants')
            out.append(v[1])
        return out

    def static_data(self, values):
        ptr = len(self.rom)
        self.rom.extend(values)
        return ('num', ptr)

    def bi_static(self, n):
        """static([1, 2, 3]): pointer to constant data stored in the project."""
        if len(n.args) != 1 or not isinstance(n.args[0], (ast.List, ast.Tuple)):
            self.err(n, 'static([numbers...])')
        vals = []
        for e in n.args[0].elts:
            v = self.expr(e)
            if v[0] != 'num':
                self.err(e, 'static() data must be numeric constants')
            vals.append(v[1])
        return self.static_data(vals)
