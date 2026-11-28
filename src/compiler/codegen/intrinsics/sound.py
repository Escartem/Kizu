"""Sound playback for sounds loaded with load()."""


class SoundIntrinsics:
    def sound_input(self, s):
        if not self.p.sounds:
            self.err(self.node_here, 'no sounds loaded: load(Path("file.wav")) first')
        menu = self.p.mk('sound_sounds_menu', fields={'SOUND_MENU': [self.p.sounds[0]['name'], None]},
                         shadow=True)
        num = self.mem_read(self.heap_addr(s, ('num', 0)))
        num = ('blk', self.p.mk('operator_add', {'NUM1': self.J(num), 'NUM2': [1, [4, '0']]}))
        return [3, num[1], menu]

    def bi_play_sound_on(self, n):
        """play_sound_on(channel, sound, volume, pitch, pan): play on a channel sprite with
        its own volume (0 to 100), pitch (10 per semitone) and pan (-100 to 100). A sound
        of None only changes the channel's settings. Does not wait. One channel starts at
        most one sound per frame."""
        self.node_here = n
        ch, s, vol, pitch, pan = self.argv(n, 5)
        if not self.p.sounds:
            self.err(n, 'no sounds loaded: load(Path("file.wav")) or synth(...) first')
        count = self.consts['SOUND_CHANNELS']
        if ch[0] == 'num' and not 0 <= ch[1] < count:
            self.err(n, f'channel {ch[1]} out of range (SOUND_CHANNELS is {count})')
        self.p.channels = count
        self.p.list_init['_snd'] = [0] * (count * 4)
        self.keep.add('_snd')                   # read by the channel sprites only
        lf = self.lf('_snd')
        ch = self.stable(ch)
        # with no sound (None), only the settings change: a sound still waiting to start
        # in this frame is kept
        keep_sound = s[0] == 'num' and s[1] == 0
        num = ('num', 0) if keep_sound else self.mem_read(self.heap_addr(s, ('num', 0)))
        for i, v in enumerate((num, vol, pitch, pan)):
            if i == 0 and keep_sound:
                continue
            index = self.arith('add', self.arith('mul', ch, ('num', 4)), ('num', i + 1))
            self.emit(self.p.mk('data_replaceitemoflist', {'INDEX': self.J(index, 7), 'ITEM': self.J(v, 10)}, lf))
        if ch[0] == 'num':
            k = int(ch[1])
            msg = [1, [11, f'kizu sound {k}', f'kizu_sound_{k}']]
        else:
            name = self.p.mk('operator_join', {'STRING1': [1, [10, 'kizu sound ']], 'STRING2': self.J(ch, 10)})
            msg = [3, name, [11, 'kizu sound 0', 'kizu_sound_0']]
        self.emit(self.p.mk('event_broadcast', {'BROADCAST_INPUT': msg}))

    def bi_play_sound(self, n):
        """Start a sound and carry on."""
        self.node_here = n
        (s,) = self.argv(n, 1)
        self.emit(self.p.mk('sound_play', {'SOUND_MENU': self.sound_input(s)}))

    def bi_play_sound_wait(self, n):
        """Play a sound and wait for its end. Use from main code or @nowarp functions."""
        self.node_here = n
        (s,) = self.argv(n, 1)
        self.emit(self.p.mk('sound_playuntildone', {'SOUND_MENU': self.sound_input(s)}))

    def bi_stop_sounds(self, n):
        self.argv(n, 0)
        self.emit(self.p.mk('sound_stopallsounds'))

    # Scratch's set volume and set effect blocks wait for the next frame, so the screen
    # would show a half drawn frame. They only run when the value changes.
    def bi_set_volume(self, n):
        """Volume from 0 to 100, for all sounds."""
        (v,) = self.argv(n, 1)
        v = self.stable(v)
        vol = ('blk', self.p.mk('sound_volume'))
        if v[0] == 'num':
            keep = self.cmp('eq', vol, ('num', min(max(v[1], 0), 100)))
            self.emit(self.if_else(self.not_(keep), [self.p.mk('sound_setvolumeto', {'VOLUME': self.J(v)})], []))
            return
        same = self.cmp('eq', vol, v)
        clamped = self.bb('operator_or', {
            'OPERAND1': [2, self.bb('operator_and', {'OPERAND1': [2, self.cmp('gt', v, ('num', 100))],
                                                     'OPERAND2': [2, self.cmp('eq', ('blk', self.p.mk('sound_volume')), ('num', 100))]})],
            'OPERAND2': [2, self.bb('operator_and', {'OPERAND1': [2, self.cmp('lt', v, ('num', 0))],
                                                     'OPERAND2': [2, self.cmp('eq', ('blk', self.p.mk('sound_volume')), ('num', 0))]})]})
        keep = self.bb('operator_or', {'OPERAND1': [2, same], 'OPERAND2': [2, clamped]})
        self.emit(self.if_else(self.not_(keep), [self.p.mk('sound_setvolumeto', {'VOLUME': self.J(v)})], []))

    def bi_set_pitch(self, n):
        """Pitch effect: 0 is normal, 10 per semitone, from -360 to 360."""
        (v,) = self.argv(n, 1)
        self.set_effect('PITCH', '_spitch', v)

    def bi_set_pan(self, n):
        """Pan from -100 (left) to 100 (right)."""
        (v,) = self.argv(n, 1)
        self.set_effect('PAN', '_span', v)

    def set_effect(self, effect, last, v):
        """Set a sound effect when it differs from the last value set. Scratch resets effects
        at the green flag, and so does the prologue for these variables."""
        v = self.stable(v)
        body = [self.p.mk('sound_seteffectto', {'VALUE': self.J(v)}, {'EFFECT': [effect, None]}),
                self.set_var(last, v)]
        self.emit(self.if_else(self.not_(self.cmp('eq', ('var', last), v)), body, []))

    def bi_sound_length(self, n):
        """Duration of a loaded sound, in seconds."""
        (s,) = self.argv(n, 1)
        return self.mem_read(self.heap_addr(s, ('num', 1)))
