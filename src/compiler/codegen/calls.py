"""Calls: user functions, methods, constructors, list and dict methods."""
import ast
import json

from compiler.tables import MATHOPS


class CallMixin:
    def call(self, n, direct, stmt):
        if n.keywords and not (isinstance(n.func, ast.Name) and n.func.id in ('tw_config', 'load')):
            self.err(n, 'keyword arguments are not supported')
        fn = n.func
        if isinstance(fn, ast.Attribute):
            v = fn.value
            if isinstance(v, ast.Name):
                if v.id == 'math':
                    return self.builtin(n, fn.attr, stmt)
                if v.id in self.structs:
                    return self.struct_call(n, self.structs[v.id], fn.attr, direct, stmt)
                if v.id in self.arrays:
                    return self.list_method(n, stmt)
                if v.id in self.dicts:
                    return self.dict_method(n, stmt)
            m = self.find_method(v, fn.attr, self.fn)
            args = [self.expr(v)] + [self.expr(a) for a in n.args]
            if len(args) != len(m.params):
                self.err(n, f'{m.name}() takes {len(m.params) - 1} argument(s), got {len(n.args)}')
            return self.invoke(m, args, direct, stmt)
        if not isinstance(fn, ast.Name):
            self.err(n, 'unsupported call target')
        name = fn.id
        if name in self.structs:
            return self.construct(n, self.structs[name])
        if name in self.funcs:
            f = self.funcs[name]
            if len(n.args) != len(f.params):
                self.err(n, f'{f.name}() takes {len(f.params)} argument(s), got {len(n.args)}')
            return self.invoke(f, [self.expr(a) for a in n.args], direct, stmt)
        return self.builtin(n, name, stmt)

    def builtin(self, n, name, stmt):
        if name in MATHOPS:
            (a,) = self.argv(n, 1)
            return self.mathop(MATHOPS[name], a)
        m = getattr(self, 'bi_' + name, None)
        if m is None:
            self.err(n, f'unknown function {name!r}')
        r = m(n)
        if r is None and not stmt:
            self.err(n, f'{name}() has no value')
        return r

    def argv(self, n, count):
        if len(n.args) != count:
            self.err(n, f'expected {count} argument(s), got {len(n.args)}')
        return [self.expr(a) for a in n.args]

    def invoke(self, f, args, direct, stmt):
        if not f.queued:
            f.queued = True
            self.queue.append(f)
        save = bool(self.fn and self.fn.recursive and f.recursive and self.fn.saved)
        if save:
            self.use_stack()
            for v in self.fn.saved:
                self.emit(self.p.mk('data_addtolist', {'ITEM': self.J(('var', v), 10)},
                                    self.lf('_stack')))
        inputs = {aid: self.J(a, 10) for aid, a in zip(f.argids, args)}
        mut = {'tagName': 'mutation', 'children': [], 'proccode': f.proccode,
               'argumentids': json.dumps(f.argids, separators=(',', ':')),
               'warp': 'true' if f.warp else 'false'}
        self.emit(self.p.mk('procedures_call', inputs, mutation=mut))
        res = ('var', f.ret)
        self.p.var(f.ret)
        if save:
            self.emit(self.set_var('_r', res))
            for v in reversed(self.fn.saved):
                self.emit(self.set_var(v, self.stack_top()))
                self.emit(self.stack_drop())
            res = ('var', '_r')
        if stmt or direct:
            return res
        t = self.new_temp()
        self.emit(self.set_var(t, res))
        return ('var', t)

    def construct(self, n, S):
        """Struct(a, b, ...): allocate, then write the given fields."""
        if len(n.args) > S.size:
            self.err(n, f'{S.name} has {S.size} field(s), got {len(n.args)} argument(s)')
        ops = [self.expr(a) for a in n.args]
        p = self.invoke(self.funcs['alloc'], [('num', S.size)], False, False)
        for i, name in enumerate(S.fields):
            if i < len(ops):
                v = ops[i]
            elif S.defaults.get(name):
                v = ('num', S.defaults[name])
            else:
                continue
            self.emit(self.mem_write(self.heap_addr(p, ('num', i)), v))
        return p

    def struct_call(self, n, S, attr, direct, stmt):
        if attr == 'array':
            (k,) = self.argv(n, 1)
            size = self.arith('mul', k, ('num', S.size))
            return self.invoke(self.funcs['alloc'], [size], direct, stmt)
        m = S.methods.get(attr)
        if m is None:
            self.err(n, f'struct {S.name} has no method {attr!r}')
        if len(n.args) != len(m.params):
            self.err(n, f'{m.name}() takes {len(m.params)} argument(s) here (self included)')
        return self.invoke(m, [self.expr(a) for a in n.args], direct, stmt)

    def use_stack(self):
        self.p.lst('_stack')

    def stack_len(self):
        return ('blk', self.p.mk('data_lengthoflist', fields=self.lf('_stack')))

    def stack_top(self):
        return ('blk', self.p.mk('data_itemoflist', {'INDEX': [1, [7, 'last']]}, self.lf('_stack')))

    def stack_drop(self):
        return self.p.mk('data_deleteoflist', {'INDEX': [1, [7, 'last']]}, self.lf('_stack'))

    def list_method(self, n, stmt):
        fn = n.func
        name = fn.value.id
        lf = self.lf(name)
        if fn.attr == 'append':
            (v,) = self.argv(n, 1)
            self.emit(self.p.mk('data_addtolist', {'ITEM': self.J(v, 10)}, lf))
        elif fn.attr == 'clear':
            self.argv(n, 0)
            self.emit(self.p.mk('data_deletealloflist', fields=lf))
        elif fn.attr == 'insert':
            i, v = self.argv(n, 2)
            self.emit(self.p.mk('data_insertatlist',
                                {'INDEX': self.J(self.arith('add', i, ('num', 1)), 7),
                                 'ITEM': self.J(v, 10)}, lf))
        elif fn.attr == 'pop':
            self.argv(n, 0)
            last = [1, [7, 'last']]
            res = None
            if not stmt:
                t = self.new_temp()
                self.emit(self.set_var(t, ('blk', self.p.mk('data_itemoflist', {'INDEX': last}, lf))))
                res = ('var', t)
            self.emit(self.p.mk('data_deleteoflist', {'INDEX': [1, [7, 'last']]}, lf))
            return res
        elif fn.attr == 'index':
            (v,) = self.argv(n, 1)
            pos = ('blk', self.p.mk('data_itemnumoflist', {'ITEM': self.J(v, 10)}, lf))
            return self.arith('sub', pos, ('num', 1))
        else:
            self.err(n, f'unsupported array method {fn.attr!r} (append, clear, insert, pop, index)')
        return None

    def dict_index(self, name, k):
        return ('blk', self.p.mk('data_itemnumoflist', {'ITEM': self.J(k, 10)},
                                 self.lf(name + '.k')))

    def dict_get(self, name, k):
        return ('blk', self.p.mk('data_itemoflist', {'INDEX': self.J(self.dict_index(name, k), 7)},
                                 self.lf(name + '.v')))

    def dict_get_default(self, name, k, d):
        i = self.stable(self.dict_index(name, k))
        t = self.new_temp()
        found = self.set_var(t, ('blk', self.p.mk('data_itemoflist', {'INDEX': self.J(i, 7)},
                                                  self.lf(name + '.v'))))
        self.emit(self.if_else(self.cmp('eq', i, ('num', 0)), [self.set_var(t, d)], [found]))
        return ('var', t)

    def dict_update(self, name, k, new_value):
        """d[k] = new_value(old). old() reads the current value, or is None for a new key."""
        k = self.stable(k)
        i = self.stable(self.dict_index(name, k))
        K, V = self.lf(name + '.k'), self.lf(name + '.v')

        def old():
            return ('blk', self.p.mk('data_itemoflist', {'INDEX': self.J(i, 7)}, V))
        miss = [self.p.mk('data_addtolist', {'ITEM': self.J(k, 10)}, K),
                self.p.mk('data_addtolist', {'ITEM': self.J(new_value(None), 10)}, V)]
        hit = [self.p.mk('data_replaceitemoflist',
                         {'INDEX': self.J(i, 7), 'ITEM': self.J(new_value(old), 10)}, V)]
        self.emit(self.if_else(self.cmp('eq', i, ('num', 0)), miss, hit))

    def dict_set(self, name, k, v):
        v = self.stable(v)
        self.dict_update(name, k, lambda old: v)

    def dict_del(self, name, k):
        i = self.stable(self.dict_index(name, k))
        ops = [self.p.mk('data_deleteoflist', {'INDEX': self.J(i, 7)}, self.lf(name + '.k')),
               self.p.mk('data_deleteoflist', {'INDEX': self.J(i, 7)}, self.lf(name + '.v'))]
        self.emit(self.if_else(self.cmp('gt', i, ('num', 0)), ops, []))

    def dict_method(self, n, stmt):
        name, attr = n.func.value.id, n.func.attr
        if attr == 'get':
            if len(n.args) not in (1, 2):
                self.err(n, 'd.get(key) or d.get(key, default)')
            k = self.expr(n.args[0])
            d = self.expr(n.args[1]) if len(n.args) == 2 else ('num', 0)
            return self.dict_get_default(name, k, d)
        if attr == 'clear':
            self.argv(n, 0)
            for suffix in ('.k', '.v'):
                self.emit(self.p.mk('data_deletealloflist', fields=self.lf(name + suffix)))
            return None
        self.err(n, f'unsupported dict method {attr!r} here (get, clear; keys/values/items in for)')
