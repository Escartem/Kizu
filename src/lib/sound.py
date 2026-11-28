"""Sound effects and music on independent channels, with a master volume, fades and
positional sound. Call sound_update() once per frame. See TECHNICAL.md.

Channel 0 plays the music; effects take turns on the others, so several can play at
once with their own volume, pitch and pan. Set SOUND_CHANNELS = n at the top of the
program for more channels (default 4).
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
_snd_music = 0              # the music sound, 0 for none
_snd_music_volume = 100
_snd_music_end = 0
_snd_last = {}              # effect sound: clock of its last start


def sound_volume(volume):
    """Master volume from 0 to 100, for effects and music."""
    global _snd_level, _snd_fade_time
    _snd_level = volume
    _snd_fade_time = 0
    _snd_music_apply()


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
    _snd_music_apply()


def sound_master():
    """The volume effects and music play at right now, from 0 to 100."""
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
        _snd_next = _snd_next % (SOUND_CHANNELS - 1) + 1
        play_sound_on(_snd_next, s, volume * sound_master() / 100, pitch, pan)


def sfx_at(s, x, y, z):
    """Play an effect from a point of the r3d scene: quieter with distance from the camera,
    and panned to the side it is on."""
    v = _view
    rx = v[0] * x + v[1] * y + v[2] * z + v[3]
    dx = x - _cam_x
    dy = y - _cam_y
    dz = z - _cam_z
    d = sqrt(dx * dx + dy * dy + dz * dz)
    volume = 100 * min(1, SOUND_RANGE / max(d, 0.001))
    pan = min(max(rx / max(d, 0.001) * 100, -100), 100)
    if volume > 2:
        sfx_with(s, volume, 0, pan)


def music_play(s, volume):
    """Loop s on channel 0 at volume (0 to 100), until music_stop."""
    global _snd_music, _snd_music_volume, _snd_music_end
    _snd_music = s
    _snd_music_volume = volume
    _snd_music_end = clock() + sound_length(s)
    play_sound_on(0, s, volume * sound_master() / 100, 0, 0)


def music_stop():
    """Silence the music. Scratch cannot stop one sound, so it plays on muted until it ends."""
    global _snd_music
    _snd_music = 0
    play_sound_on(0, None, 0, 0, 0)


def music_volume(volume):
    """Change the music volume while it plays."""
    global _snd_music_volume
    _snd_music_volume = volume
    _snd_music_apply()


def _snd_music_apply():
    if _snd_music:
        play_sound_on(0, None, _snd_music_volume * sound_master() / 100, 0, 0)


def sound_update():
    """Run the fades and loop the music. Call once per frame."""
    global _snd_level, _snd_fade_time, _snd_music_end
    if _snd_fade_time > 0:
        k = min((clock() - _snd_fade_start) / _snd_fade_time, 1)
        _snd_level = _snd_fade_from + (_snd_fade_to - _snd_fade_from) * k
        if k >= 1:
            _snd_fade_time = 0
        _snd_music_apply()
    if _snd_music and clock() >= _snd_music_end:
        _snd_music_end += sound_length(_snd_music)
        play_sound_on(0, _snd_music, _snd_music_volume * sound_master() / 100, 0, 0)
