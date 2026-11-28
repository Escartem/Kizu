"""Pen and motion built-ins."""


class PenIntrinsics:
    def bi_pen_down(self, n):
        self.argv(n, 0)
        self.emit(self.p.mk('pen_penDown'))

    def bi_pen_up(self, n):
        self.argv(n, 0)
        self.emit(self.p.mk('pen_penUp'))

    def bi_pen_clear(self, n):
        self.argv(n, 0)
        self.emit(self.p.mk('pen_clear'))

    def bi_stamp(self, n):
        self.argv(n, 0)
        self.emit(self.p.mk('pen_stamp'))

    def bi_pen_size(self, n):
        (s,) = self.argv(n, 1)
        self.emit(self.p.mk('pen_setPenSizeTo', {'SIZE': self.J(s)}))

    def bi_pen_color(self, n):
        """pen_color(0xRRGGBB), or 0xAARRGGBB with an alpha byte from 1 to 255."""
        (c,) = self.argv(n, 1)
        self.emit(self.p.mk('pen_setPenColorToColor', {'COLOR': self.color_input(c)}))

    def bi_pen_rgb(self, n):
        r, g, b = self.argv(n, 3)
        c = self.arith('add', self.arith('add', self.arith('mul', r, ('num', 65536)),
                                         self.arith('mul', g, ('num', 256))), b)
        self.emit(self.p.mk('pen_setPenColorToColor', {'COLOR': self.color_input(c)}))

    def color_input(self, c):
        if c[0] == 'num' and 0 <= c[1] <= 0xFFFFFF:
            return [1, [9, '#%06x' % int(c[1])]]
        if c[0] == 'num':
            return [1, [4, str(int(c[1]))]]      # keeps the alpha byte
        return self.J(c, 9, '#000000')

    def bi_goto(self, n):
        x, y = self.argv(n, 2)
        self.emit(self.p.mk('motion_gotoxy', {'X': self.J(x), 'Y': self.J(y)}))
