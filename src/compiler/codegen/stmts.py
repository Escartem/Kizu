"""Statements (st_* handlers)."""
import ast

from compiler.frontend.astutil import is_array_decl, is_dict_decl
from compiler.tables import BINOPS, LIST_LIMIT, STR


class StmtMixin:
    def stmt(self, n, tail=False):
        self.tmp = 0
        m = getattr(self, 'st_' + type(n).__name__, None)
        if m is None:
            self.err(n, f'unsupported statement: {type(n).__name__}')
        m(n, tail)

    def st_Pass(self, n, tail):
        pass

    def st_Global(self, n, tail):
        pass

    def st_Break(self, n, tail):
        self.err(n, 'break/continue are not supported (restructure with a flag)')

    def st_Expr(self, n, tail):
        if self.is_tw_config(n):
            self.err(n, 'tw_config(...) must be a top-level statement')
        v = n.value
        if isinstance(v, ast.Constant):
            return
        if not isinstance(v, ast.Call):
            self.err(n, 'expression statement has no effect')
        r = self.call(v, False, True)
        if r and r[0] == 'blk':
            self.p.drop(r[1])

    def assign(self, tgt, op):
        if isinstance(tgt, ast.Name):
            self.emit(self.set_var(self.store_name(tgt.id, tgt), op))
        elif isinstance(tgt, ast.Subscript):
            v = tgt.value
            if self.is_list(v):
                self.emit(self.p.mk('data_replaceitemoflist',
                                    {'INDEX': self.J(self.idx(tgt.slice), 7), 'ITEM': self.J(op, 10)},
                                    self.lf(v.id)))
            elif self.is_dict(v):
                self.dict_set(v.id, self.expr(tgt.slice), op)
            else:
                if isinstance(self.typeof(v, self.fn), tuple):
                    self.err(tgt, 'cannot assign a whole struct: assign its fields')
                if self.typeof(v, self.fn) == STR:
                    self.err(tgt, 'strings are immutable')
                addr = self.heap_addr(self.expr(v), self.expr(tgt.slice))
                self.mem_write(addr, op)
        elif isinstance(tgt, ast.Attribute):
            self.mem_write(self.field_addr(tgt), op)
        else:
            self.err(tgt, 'unsupported assignment target')

    def st_Assign(self, n, tail):
        if is_array_decl(n) or is_dict_decl(n):
            if self.fn:
                self.err(n, 'arrays and dicts must be declared at module level '
                            '(use alloc()/Struct.array() for local storage)')
            return self.declare_array(n) if is_array_decl(n) else self.declare_dict(n)
        if len(n.targets) == 1 and isinstance(n.targets[0], ast.Tuple):
            return self.tuple_assign(n.targets[0], n.value)
        op = self.expr(n.value, direct=isinstance(n.value, ast.Call))
        if len(n.targets) > 1:
            op = self.stable(op)
        for t in n.targets:
            self.assign(t, op)

    def st_AnnAssign(self, n, tail):
        if n.value is None:
            return
        self.assign(n.target, self.expr(n.value, direct=isinstance(n.value, ast.Call)))

    def declare_array(self, n):
        name = n.targets[0].id
        lf = self.lf(name)
        if len(n.value.args) != 1:
            self.err(n, 'array(size) or array([items])')
        a = n.value.args[0]
        size = None if isinstance(a, ast.List) else self.expr(a)
        if size and size[0] == 'num' and size[1] > LIST_LIMIT:
            # adding items stops at the list limit, so the project file holds the zeros and
            # the start resets them by replacing items, which has no limit
            self.p.list_init[name] = [0] * int(size[1])
            self.emit(self.set_var('_rc', ('num', 0)))
            body = [self.change_var('_rc', ('num', 1)),
                    self.p.mk('data_replaceitemoflist', {'INDEX': self.J(('var', '_rc'), 7),
                                                          'ITEM': [1, [10, '0']]}, lf)]
            self.emit(self.p.mk('control_repeat', dict({'TIMES': self.J(size, 6)},
                                                        **self.stack('SUBSTACK', body))))
            return
        self.emit(self.p.mk('data_deletealloflist', fields=lf))
        if isinstance(a, ast.List):
            for e in a.elts:
                self.emit(self.p.mk('data_addtolist', {'ITEM': self.J(self.expr(e), 10)}, lf))
        else:
            add = self.p.mk('data_addtolist', {'ITEM': [1, [10, '0']]}, lf)
            self.emit(self.p.mk('control_repeat', {'TIMES': self.J(size, 6), 'SUBSTACK': [2, add]}))

    def declare_dict(self, n):
        name = n.targets[0].id
        K, V = self.lf(name + '.k'), self.lf(name + '.v')
        self.emit(self.p.mk('data_deletealloflist', fields=K))
        self.emit(self.p.mk('data_deletealloflist', fields=V))
        if isinstance(n.value, ast.Dict):
            for k, v in zip(n.value.keys, n.value.values):
                if k is None:
                    self.err(n, '** in dict literals is not supported')
                self.emit(self.p.mk('data_addtolist', {'ITEM': self.J(self.expr(k), 10)}, K))
                self.emit(self.p.mk('data_addtolist', {'ITEM': self.J(self.expr(v), 10)}, V))

    def tuple_assign(self, tgt, value):
        if not isinstance(value, ast.Tuple) or len(value.elts) != len(tgt.elts):
            self.err(tgt, 'tuple assignment needs a tuple of the same length on the right')
        ops = []
        for e in value.elts:
            o = self.expr(e)
            if o[0] in ('blk', 'var'):
                t = self.new_temp()
                self.emit(self.set_var(t, o))
                o = ('var', t)
            ops.append(o)
        for t, o in zip(tgt.elts, ops):
            self.assign(t, o)

    def st_AugAssign(self, n, tail):
        op = BINOPS.get(type(n.op))
        if op is None:
            self.err(n, f'unsupported operator {type(n.op).__name__}')
        t = n.target
        rhs = self.expr(n.value)
        if isinstance(t, ast.Name):
            name = self.store_name(t.id, t)
            if op == 'add' and STR in (self.typeof(t, self.fn), self.typeof(n.value, self.fn)):
                self.emit(self.set_var(name, self.join(('var', name), rhs)))
            elif op == 'add':
                self.emit(self.change_var(name, rhs))
            elif op == 'sub' and rhs[0] == 'num':
                self.emit(self.change_var(name, ('num', -rhs[1])))
            else:
                self.emit(self.set_var(name, self.arith(op, ('var', name), rhs)))
        elif isinstance(t, ast.Subscript) and self.is_dict(t.value):
            rhs = self.stable(rhs)
            self.dict_update(t.value.id, self.expr(t.slice),
                             lambda old: self.arith(op, old() if old else ('num', 0), rhs))
        elif isinstance(t, ast.Subscript) and self.is_list(t.value):
            lf = self.lf(t.value.id)
            rhs = self.stable(rhs)
            i = self.stable(self.idx(t.slice))
            cur = ('blk', self.p.mk('data_itemoflist', {'INDEX': self.J(i, 7)}, lf))
            new = self.arith(op, cur, rhs)
            self.emit(self.p.mk('data_replaceitemoflist',
                                {'INDEX': self.J(i, 7), 'ITEM': self.J(new, 10)}, lf))
        elif isinstance(t, (ast.Subscript, ast.Attribute)):
            rhs = self.stable(rhs)
            if isinstance(t, ast.Attribute):
                addr = self.field_addr(t)
            else:
                if isinstance(self.typeof(t.value, self.fn), tuple):
                    self.err(t, 'cannot update a whole struct: update its fields')
                addr = self.heap_addr(self.expr(t.value), self.expr(t.slice))
            addr = self.stable(addr)
            self.mem_write(addr, self.arith(op, self.mem_read(addr, self.typeof(t, self.fn) == STR), rhs))
        else:
            self.err(n, 'unsupported augmented assignment target')

    def st_Delete(self, n, tail):
        for t in n.targets:
            if not isinstance(t, ast.Subscript):
                self.err(n, 'only `del array[i]` / `del dict[key]` are supported')
            if self.is_list(t.value):
                self.emit(self.p.mk('data_deleteoflist', {'INDEX': self.J(self.idx(t.slice), 7)},
                                    self.lf(t.value.id)))
            elif self.is_dict(t.value):
                self.dict_del(t.value.id, self.expr(t.slice))
            else:
                self.err(n, 'only `del array[i]` / `del dict[key]` are supported')

    def st_If(self, n, tail):
        v = self.const_eval(n.test)
        if v is not None:             # constant condition: compile one branch only
            for b in self.body(n.body if v else n.orelse, tail):
                self.emit(b)
            return
        c = self.cond(n.test)
        then = self.body(n.body, tail)
        els = self.body(n.orelse, tail)
        self.emit(self.if_else(c, then, els))

    def st_While(self, n, tail):
        if n.orelse:
            self.err(n, 'while/else is not supported')
        t = n.test
        if self.const_eval(t) is not None and not self.const_eval(t):
            return
        if isinstance(t, ast.Constant) and t.value:
            body = self.body(n.body)
            self.emit(self.p.mk('control_forever', self.stack('SUBSTACK', body)))
            return
        c, pre = self.capture(lambda: self.cond(t))
        for i in pre:
            self.emit(i)
        body = self.body(n.body)
        if pre:   # the condition needed statements: run them again each iteration
            self.tmp = 0
            c2, pre2 = self.capture(lambda: self.cond(t))
            self.p.drop(c2)
            body = body + pre2
        inputs = {'CONDITION': [2, self.not_(c)]}
        inputs.update(self.stack('SUBSTACK', body))
        self.emit(self.p.mk('control_repeat_until', inputs))

    def st_For(self, n, tail):
        if n.orelse:
            self.err(n, 'for/else is not supported')
        it = n.iter
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == 'range':
            return self.for_range(n)
        if self.is_list(it):
            return self.for_each(n, [it.id], [n.target])
        if self.is_dict(it):
            return self.for_each(n, [it.id + '.k'], [n.target])
        if (isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute)
                and self.is_dict(it.func.value) and not it.args):
            d, a = it.func.value.id, it.func.attr
            if a == 'keys':
                return self.for_each(n, [d + '.k'], [n.target])
            if a == 'values':
                return self.for_each(n, [d + '.v'], [n.target])
            if a == 'items':
                if not (isinstance(n.target, ast.Tuple) and len(n.target.elts) == 2):
                    self.err(n, 'for k, v in d.items()')
                return self.for_each(n, [d + '.k', d + '.v'], n.target.elts)
        self.err(n, 'can only iterate over range(...), an array, or a dict (keys/values/items)')

    def for_each(self, n, lists, targets):
        """Loop over Scratch lists by index. The length is read once."""
        iv = self.hidden_var()
        self.emit(self.set_var(iv, ('num', 0)))
        count = ('blk', self.p.mk('data_lengthoflist', fields=self.lf(lists[0])))

        def loads():
            for lst, t in zip(lists, targets):
                self.assign(t, ('blk', self.p.mk('data_itemoflist', {'INDEX': self.J(('var', iv), 7)},
                                                 self.lf(lst))))
        _, pre = self.capture(loads)
        body = [self.change_var(iv, ('num', 1))] + pre + self.body(n.body)
        self.emit(self.p.mk('control_repeat', dict({'TIMES': self.J(count, 6)},
                                                    **self.stack('SUBSTACK', body))))

    def for_range(self, n):
        it = n.iter
        if not isinstance(n.target, ast.Name) or not 1 <= len(it.args) <= 3:
            self.err(n, 'only `for name in range(...)` is supported')
        a = it.args
        if len(a) == 1:
            start, stop, step = ('num', 0), self.expr(a[0]), ('num', 1)
        else:
            start, stop = self.expr(a[0]), self.expr(a[1])
            step = self.expr(a[2]) if len(a) == 3 else ('num', 1)
        if step[0] == 'num' and step[1] == 0:
            self.err(n, 'range() step must not be zero')
        start = self.stable(start)
        step = self.stable(step)     # a zero step would loop forever
        diff = stop if start == ('num', 0) else self.arith('sub', stop, start)
        if step == ('num', 1):
            count = diff
        else:
            count = self.mathop('ceiling', self.arith('div', diff, step))
        var = self.store_name(n.target.id, n.target)
        self.emit(self.set_var(var, self.arith('sub', start, step)))
        body = [self.change_var(var, step)] + self.body(n.body)
        self.emit(self.p.mk('control_repeat', dict({'TIMES': self.J(count, 6)},
                                                    **self.stack('SUBSTACK', body))))

    def st_Return(self, n, tail):
        if not self.fn:
            self.err(n, 'return outside a function')
        if not tail:
            self.err(n, 'return must be the last statement of the function or of an '
                        'if/else branch (not inside a loop)')
        if n.value is not None:
            self.emit(self.set_var(self.fn.ret, self.expr(n.value)))

    st_Continue = st_Break
