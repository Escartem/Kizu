"""The pen sprite: costumes, size, direction, effects and fencing."""
from compiler.backend.project import SIZER_COSTUME


class SpriteIntrinsics:
    def switch_costume(self, op):
        menu = self.p.mk('looks_costume', fields={'COSTUME': ['costume1', None]}, shadow=True)
        if op is None:
            return self.p.mk('looks_switchcostumeto', {'COSTUME': [1, menu]})
        return self.p.mk('looks_switchcostumeto', {'COSTUME': [3, op[1], menu]})

    def costume_number(self, k):
        menu = self.p.mk('looks_costume', fields={'COSTUME': ['costume1', None]}, shadow=True)
        num = self.p.mk('operator_add', {'NUM1': [1, [4, str(k)]], 'NUM2': [1, [4, '0']]})
        return self.p.mk('looks_switchcostumeto', {'COSTUME': [3, num, menu]})

    def bi_x_position(self, n):
        self.argv(n, 0)
        return ('blk', self.p.mk('motion_xposition'))

    def bi_y_position(self, n):
        self.argv(n, 0)
        return ('blk', self.p.mk('motion_yposition'))

    def bi_unfence(self, n):
        """Lift sprite fencing so the pen can go anywhere (see TECHNICAL.md)."""
        self.argv(n, 0)
        self.emit(self.costume_number(SIZER_COSTUME))
        self.emit(self.p.mk('looks_setsizeto', {'SIZE': [1, [4, '1000000']]}))
        self.emit(self.costume_number(1))

    def bi_costume(self, n):
        """costume(k): switch to costume number k, where 1 is the pen costume."""
        (k,) = self.argv(n, 1)
        menu = self.p.mk('looks_costume', fields={'COSTUME': ['costume1', None]}, shadow=True)
        if k[0] != 'blk':     # must reach the block as a number, so wrap it in an add
            k = ('blk', self.p.mk('operator_add', {'NUM1': self.J(k), 'NUM2': [1, [4, '0']]}))
        self.emit(self.p.mk('looks_switchcostumeto', {'COSTUME': [3, k[1], menu]}))

    def bi_set_size(self, n):
        (s,) = self.argv(n, 1)
        self.emit(self.p.mk('looks_setsizeto', {'SIZE': self.J(s)}))

    def bi_point(self, n):
        """point(direction): Scratch direction in degrees, 90 is right and 0 is up."""
        (d,) = self.argv(n, 1)
        self.emit(self.p.mk('motion_pointindirection', {'DIRECTION': self.J(d, 8)}))

    def bi_set_ghost(self, n):
        """set_ghost(v): transparency from 0 (opaque) to 100 (invisible)."""
        (v,) = self.argv(n, 1)
        self.emit(self.p.mk('looks_seteffectto', {'VALUE': self.J(v)},
                            {'EFFECT': ['GHOST', None]}))

    def bi_set_brightness(self, n):
        (v,) = self.argv(n, 1)
        self.emit(self.p.mk('looks_seteffectto', {'VALUE': self.J(v)},
                            {'EFFECT': ['BRIGHTNESS', None]}))
