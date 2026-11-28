"""Heap internals for the prelude and the sys library, and panic()."""


class MemoryIntrinsics:
    def bi__heap_len(self, n):
        self.argv(n, 0)
        return self.mem_len()

    def bi__heap_push(self, n):
        """Append one word to the first bank that is not full."""
        (v,) = self.argv(n, 1)
        v = self.stable(v)
        out = []
        for b in reversed(range(self.banks)):
            add = self.p.mk('data_addtolist', {'ITEM': self.J(v, 10)}, self.lf(self.bank(b)))
            if not out:
                out = [add]
                continue
            size = ('blk', self.p.mk('data_lengthoflist', fields=self.lf(self.bank(b))))
            out = [self.if_else(self.cmp('lt', size, ('num', self.consts['LIST_LIMIT'])), [add], out)]
        self.emit(out[0])

    def bi__heap_pop(self, n):
        """Remove the last word of the last bank that is not empty."""
        self.argv(n, 0)
        out = []
        for b in range(self.banks):
            drop = self.p.mk('data_deleteoflist', {'INDEX': [1, [7, 'last']]}, self.lf(self.bank(b)))
            if not out:
                out = [drop]
                continue
            size = ('blk', self.p.mk('data_lengthoflist', fields=self.lf(self.bank(b))))
            out = [self.if_else(self.cmp('gt', size, ('num', 0)), [drop], out)]
        self.emit(out[0])

    def bi__rom_size(self, n):
        """Words of static data, set by the green flag script once the data is final."""
        self.argv(n, 0)
        return ('var', '_romsz')

    def bi__stack_depth(self, n):
        self.argv(n, 0)
        self.use_stack()
        return self.stack_len()

    def bi_panic(self, n):
        """Show msg in an `error` monitor and stop the project."""
        (msg,) = self.argv(n, 1)
        self.p.names.setdefault('_panic', 'error')
        self.emit(self.set_var('_panic', msg))
        self.emit(self.p.mk('data_showvariable', fields={'VARIABLE': self.p.vref('_panic')}))
        self.emit(self.p.mk('control_stop', fields={'STOP_OPTION': ['all', None]},
                            mutation={'tagName': 'mutation', 'children': [], 'hasnext': 'false'}))
