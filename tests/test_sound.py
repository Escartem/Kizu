"""Sound channels, synth() and lib/sound.py (sound starts are recorded by vmrun)."""
import unittest

from harness import CompileError, compile_src, run_vm

PROGRAM = '''
from sound import *
BLIP = synth("square", 880, 1320, 0.12, 0.5)
BOOM = synth("noise", 600, 80, 0.5, 0.8)
LOOP = synth("triangle", 220, 220, 0.5, 0.4)
music_play(LOOP, 60)
sfx(BLIP)
sfx(BLIP)
sfx_with(BOOM, 50, 10, -100)
sound_fade(20, 0.1)
t0 = clock()
while clock() - t0 < 0.3:
    sound_update()
level = sound_master()
loop_n = LOOP[0]
blip_n = BLIP[0]
boom_n = BOOM[0]
'''


class SoundTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got, cls.proj = run_vm(PROGRAM, ms=10000)

    def test_each_channel_keeps_its_settings(self):
        n = {k: int(float(self.got['vars'][k])) for k in ('loop_n', 'blip_n', 'boom_n')}
        plays = sorted(tuple(s) for s in self.got['sounds'])
        music = plays.pop(0)
        # the music starts with the latest settings of its frame: the fade may have begun
        self.assertEqual(music[:2], ('Kizu sound 0', n['loop_n']))
        self.assertTrue(12 <= music[2] <= 60, music)
        self.assertEqual(plays, [('Kizu sound 1', n['blip_n'], 100, 0, 0),    # the second BLIP is
                                 ('Kizu sound 2', n['boom_n'], 50, 10, -100)])  # within SFX_GAP

    def test_fade_and_channel_sprites(self):
        self.assertEqual(float(self.got['vars']['level']), 20)
        names = [t['name'] for t in self.proj.project_json()[0]['targets']]
        self.assertEqual(names[2:], [f'Kizu sound {k}' for k in range(4)])

    def test_synth_errors(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for src, msg in (('S = synth("bell", 440, 440, 1, 1)\nplay_sound(S)', 'unknown wave'),
                             ('S = synth("sine", 440, 440, 20, 1)\nplay_sound(S)', 'seconds'),
                             ('play_sound_on(9, synth("sine", 440, 440, 1, 1), 100, 0, 0)', 'out of range')):
                with self.assertRaises(CompileError) as e:
                    compile_src(src, d)
                self.assertIn(msg, str(e.exception))


    def test_effects_only_when_changed(self):
        # set volume and set effect wait for the next frame in Scratch, which shows a half
        # drawn frame, so they must sit behind a check and only run when the value changes
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            _, proj = compile_src('''
            k = 0
            v = 40
            while k < 3:
                set_volume(v)
                set_volume(70)
                set_pitch(v)
                set_pan(10)
                k += 1
            ''', d)
        blocks = proj.blocks
        for b in blocks.values():
            if b['opcode'] in ('sound_setvolumeto', 'sound_seteffectto'):
                self.assertEqual(blocks[b['parent']]['opcode'], 'control_if')
        got, _ = run_vm('''
        k = 0
        while k < 3:
            set_volume(30)
            set_pitch(20)
            k += 1
        ''')
        self.assertTrue(got['finished'])

    def test_loops_fade_and_keep_their_channels(self):
        got, _ = run_vm('''
        SOUND_CHANNELS = 5
        SOUND_LOOPS = 2
        from sound import *
        HUM = synth("sine", 200, 200, 0.5, 0.4)
        BLIP = synth("square", 900, 900, 0.05, 0.4)
        loop_play(0, HUM, 60)
        loop_play(1, HUM, 80)
        loop_fade(1, 20, 0.2)
        t0 = clock()
        while clock() - t0 < 0.4:
            loop_fade(1, 20, 0.2)
            sound_update()
        sfx(BLIP)
        sfx_with(BLIP, 50, 0, 0)
        wind = loop_volume(1)
        music = loop_volume(0)
        ''')
        v = got['vars']
        self.assertAlmostEqual(float(v['wind']), 20)
        self.assertAlmostEqual(float(v['music']), 60)
        sprites = [s[0] for s in got['sounds']]
        self.assertEqual(sprites[:2], ['Kizu sound 0', 'Kizu sound 1'])
        self.assertTrue(all(s in ('Kizu sound 2', 'Kizu sound 3', 'Kizu sound 4') for s in sprites[2:]))


if __name__ == '__main__':
    unittest.main()
