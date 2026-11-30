"""Sound effects, music and ambience loops on independent channels, with a master volume,
fades and positional sound. Call sound_update() once per frame. See TECHNICAL.md.

The first SOUND_LOOPS channels play loops: channel 0 is the music, the next ones are
ambience such as wind or rain. Effects take turns on the other channels, so several can
play at once with their own volume, pitch and pan. Set SOUND_CHANNELS = n and
SOUND_LOOPS = n at the top of the program to change them (defaults 4 and 1).
"""

from r3d import *

SFX_GAP = 0.05              # the same effect is not restarted sooner than this, in seconds
SOUND_RANGE = 6             # positional sounds keep full volume up to this distance

_snd_next = 0               # last effect channel used
_snd_level = 100            # master volume
_snd_muted = 0
_snd_fade_from = 100
_snd_fade_to = 100
_snd_fade_start = 0
_snd_fade_time = 0
_snd_last = {}              # effect sound: clock of its last start
_snd_loop = array(SOUND_LOOPS)          # per loop channel: the sound, 0 for none
_snd_loop_vol = array(SOUND_LOOPS)      # volume now
_snd_loop_from = array(SOUND_LOOPS)     # fade: start volume, end volume, start time, length
_snd_loop_to = array(SOUND_LOOPS)
_snd_loop_t0 = array(SOUND_LOOPS)
_snd_loop_len = array(SOUND_LOOPS)
_snd_loop_end = array(SOUND_LOOPS)      # clock when the sound ends and starts again


def sound_volume(volume):
    """Master volume from 0 to 100, for effects and loops."""
    global _snd_level, _snd_fade_time
    _snd_level = volume
    _snd_fade_time = 0
    _snd_loops_apply()


def sound_fade(volume, seconds):
    """Move the master volume to volume over seconds, during sound_update."""
    global _snd_fade_from, _snd_fade_to, _snd_fade_start, _snd_fade_time
    _snd_fade_from = _snd_level
    _snd_fade_to = volume
    _snd_fade_start = clock()
    _snd_fade_time = max(seconds, 0.001)


def sound_mute(on):
    """1 silences everything without forgetting the volume, 0 brings it back."""
    global _snd_muted
    _snd_muted = on
    _snd_loops_apply()


def sound_master():
    """The volume effects and loops play at right now, from 0 to 100."""
    return _snd_level * (1 - _snd_muted)


def sfx(s):
    """Play an effect at full volume."""
    sfx_with(s, 100, 0, 0)


def sfx_varied(s, spread):
    """Play an effect with a random pitch, up to spread tenths of a semitone either way,
    so repeated sounds do not all sound the same."""
    sfx_with(s, 100, random(-spread, spread * 1.0), 0)


def sfx_with(s, volume, pitch, pan):
    """Play an effect on the next free channel with its own volume (0 to 100), pitch
    (10 per semitone) and pan (-100 left to 100 right)."""
    global _snd_next
    now = clock()
    if s not in _snd_last or now - _snd_last[s] >= SFX_GAP:
        _snd_last[s] = now
        _snd_next = (_snd_next - SOUND_LOOPS + 1) % (SOUND_CHANNELS - SOUND_LOOPS) + SOUND_LOOPS
        play_sound_on(_snd_next, s, volume * sound_master() / 100, pitch, pan)


def sfx_at(s, x, y, z):
    """Play an effect from a point of the r3d scene: quieter with distance from the camera,
    and panned to the side it is on."""
    sfx_at_with(s, x, y, z, 100, 0)


def sfx_at_with(s, x, y, z, volume, pitch):
    """sfx_at with its own volume (0 to 100) and pitch (10 per semitone)."""
    v = _view
    rx = v[0] * x + v[1] * y + v[2] * z + v[3]
    dx = x - _cam_x
    dy = y - _cam_y
    dz = z - _cam_z
    d = sqrt(dx * dx + dy * dy + dz * dz)
    volume = volume * min(1, SOUND_RANGE / max(d, 0.001))
    pan = min(max(rx / max(d, 0.001) * 100, -100), 100)
    if volume > 2:
        sfx_with(s, volume, pitch, pan)


def loop_play(k, s, volume):
    """Loop s on loop channel k (0 is the music) at volume, from 0 to 100."""
    _snd_loop[k] = s
    _snd_loop_vol[k] = volume
    _snd_loop_to[k] = volume
    _snd_loop_len[k] = 0
    _snd_loop_end[k] = clock() + sound_length(s)
    play_sound_on(k, s, volume * sound_master() / 100, 0, 0)


def loop_fade(k, volume, seconds):
    """Move loop k to volume over seconds. Starting the same fade again changes nothing,
    so it can be called every frame."""
    if _snd_loop_to[k] != volume:
        _snd_loop_from[k] = _snd_loop_vol[k]
        _snd_loop_to[k] = volume
        _snd_loop_t0[k] = clock()
        _snd_loop_len[k] = max(seconds, 0.001)


def loop_stop(k):
    """Silence loop k. Scratch cannot stop one sound, so it plays on muted until it ends."""
    _snd_loop[k] = 0
    play_sound_on(k, None, 0, 0, 0)


def loop_volume(k):
    """Volume of loop k right now."""
    return _snd_loop_vol[k]


def music_play(s, volume):
    """Loop s as music, on loop channel 0."""
    loop_play(0, s, volume)


def music_stop():
    loop_stop(0)


def music_volume(volume):
    """Change the music volume while it plays."""
    _snd_loop_vol[0] = volume
    _snd_loop_to[0] = volume
    _snd_loop_len[0] = 0
    _snd_loops_apply()


def _snd_loops_apply():
    for k in range(SOUND_LOOPS):
        if _snd_loop[k]:
            play_sound_on(k, None, _snd_loop_vol[k] * sound_master() / 100, 0, 0)


def sound_update():
    """Run the fades and restart the loops. Call once per frame."""
    global _snd_level, _snd_fade_time
    now = clock()
    changed = 0
    if _snd_fade_time > 0:
        f = min((now - _snd_fade_start) / _snd_fade_time, 1)
        _snd_level = _snd_fade_from + (_snd_fade_to - _snd_fade_from) * f
        if f >= 1:
            _snd_fade_time = 0
        changed = 1
    for k in range(SOUND_LOOPS):
        if _snd_loop_len[k] > 0:
            f = min((now - _snd_loop_t0[k]) / _snd_loop_len[k], 1)
            _snd_loop_vol[k] = _snd_loop_from[k] + (_snd_loop_to[k] - _snd_loop_from[k]) * f
            if f >= 1:
                _snd_loop_len[k] = 0
            changed = 1
        if _snd_loop[k] and now >= _snd_loop_end[k]:
            _snd_loop_end[k] += sound_length(_snd_loop[k])
            play_sound_on(k, _snd_loop[k], _snd_loop_vol[k] * sound_master() / 100, 0, 0)
    if changed:
        _snd_loops_apply()
