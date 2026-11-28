"""Time, mouse, keyboard and text prompts."""


class InputIntrinsics:
    def bi_wait(self, n):
        (s,) = self.argv(n, 1)
        self.emit(self.p.mk('control_wait', {'DURATION': self.J(s, 5)}))

    def bi_clock(self, n):
        """Wall clock time in seconds. Unlike timer(), it changes within a frame."""
        self.argv(n, 0)
        return self.arith('mul', ('blk', self.p.mk('sensing_dayssince2000')), ('num', 86400))

    def bi_mouse_x(self, n):
        self.argv(n, 0)
        return ('blk', self.p.mk('sensing_mousex'))

    def bi_mouse_y(self, n):
        self.argv(n, 0)
        return ('blk', self.p.mk('sensing_mousey'))

    def bi_mouse_down(self, n):
        self.argv(n, 0)
        return ('blk', self.bb('sensing_mousedown', {}))

    def bi_key_pressed(self, n):
        """key_pressed("space"): key name as a string."""
        (k,) = self.argv(n, 1)
        if k[0] == 'str':
            menu = self.p.mk('sensing_keyoptions', fields={'KEY_OPTION': [k[1], None]}, shadow=True)
            return ('blk', self.bb('sensing_keypressed', {'KEY_OPTION': [1, menu]}))
        menu = self.p.mk('sensing_keyoptions', fields={'KEY_OPTION': ['space', None]}, shadow=True)
        k = self.join(k, ('str', ''))
        if k[0] != 'blk':
            k = ('blk', self.p.mk('operator_join', {'STRING1': self.J(k, 10), 'STRING2': [1, [10, '']]}))
        return ('blk', self.bb('sensing_keypressed', {'KEY_OPTION': [3, k[1], menu]}))

    def bi_ask(self, n):
        """ask("question"): show Scratch's prompt and return the answer. Call it from main
        code or a @nowarp function."""
        (q,) = self.argv(n, 1)
        self.emit(self.p.mk('sensing_askandwait', {'QUESTION': self.J(q, 10)}))
        t = self.new_temp()
        self.emit(self.set_var(t, ('blk', self.p.mk('sensing_answer'))))
        return ('var', t)

    def bi_timer(self, n):
        self.argv(n, 0)
        return ('blk', self.p.mk('sensing_timer'))
