"""Strings: conversions and character codes."""
from compiler.backend.project import SIZER_COSTUME, fmt
from compiler.tables import PRINTABLE


class StringIntrinsics:
    def bi_str(self, n):
        (v,) = self.argv(n, 1)
        return ('str', fmt(v[1])) if v[0] == 'num' else v

    def bi_float(self, n):
        (v,) = self.argv(n, 1)
        return self.arith('add', v, ('num', 0))

    def bi_int(self, n):
        """Truncate toward zero, like Python."""
        (v,) = self.argv(n, 1)
        if v[0] == 'num':
            return ('num', int(v[1]))
        v = self.stable(self.arith('add', v, ('num', 0)))
        t = self.new_temp()
        self.emit(self.if_else(self.cmp('lt', v, ('num', 0)),
                               [self.set_var(t, self.mathop('ceiling', v))],
                               [self.set_var(t, self.mathop('floor', v))]))
        return ('var', t)

    def bi_chr(self, n):
        (v,) = self.argv(n, 1)
        if v[0] == 'num':
            return ('str', chr(int(v[1])))
        return ('blk', self.p.mk('operator_letter_of', {
            'LETTER': self.J(self.arith('sub', v, ('num', 31)), 6), 'STRING': [1, [10, PRINTABLE]]}))

    def bi_ord(self, n):
        """Character code of a printable ASCII char, 32 for anything else.

        Costume names are the only case-sensitive lookup in Scratch, so this switches
        to the costume named after the char and reads back its number."""
        (c,) = self.argv(n, 1)
        if c[0] == 'str' and len(c[1]) == 1:
            return ('num', ord(c[1]) if c[1] in PRINTABLE else 32)
        self.p.glyph_costumes = True
        self.emit(self.costume_number(SIZER_COSTUME))     # an unknown name leaves the sizer costume on
        c = self.join(c, ('str', ''))          # look digits up by name, not by number
        if c[0] != 'blk':
            c = ('blk', self.p.mk('operator_join', {'STRING1': self.J(c, 10), 'STRING2': [1, [10, '']]}))
        self.emit(self.switch_costume(c))
        t = self.new_temp()
        num = ('blk', self.p.mk('looks_costumenumbername', fields={'NUMBER_NAME': ['number', None]}))
        self.emit(self.set_var(t, self.arith('add', num, ('num', 32 - SIZER_COSTUME))))
        self.emit(self.switch_costume(None))
        return ('var', t)
