"""Reads sound file headers for the project entry. The audio is stored unchanged.

Supports WAV (PCM, IMA ADPCM, float) and MP3, which is what Scratch accepts.
"""
import struct



class AudioError(Exception):
    pass


def probe(data, ext):
    """Return (dataFormat, rate, sampleCount)."""
    if ext == '.wav':
        return ('wav',) + _wav(data)
    if ext == '.mp3':
        return ('mp3',) + _mp3(data)
    raise AudioError(f'unsupported sound format {ext!r} (use .wav or .mp3)')


def _wav(d):
    if d[:4] != b'RIFF' or d[8:12] != b'WAVE':
        raise AudioError('not a RIFF/WAVE file')
    pos, fmt, data_size, fact = 12, None, None, None
    while pos + 8 <= len(d):
        cid, size = d[pos:pos + 4], struct.unpack('<I', d[pos + 4:pos + 8])[0]
        body = d[pos + 8:pos + 8 + size]
        if cid == b'fmt ':
            fmt = struct.unpack('<HHIIHH', body[:16])
        elif cid == b'data':
            data_size = size
        elif cid == b'fact':
            fact = struct.unpack('<I', body[:4])[0]
        pos += 8 + size + (size & 1)
    if fmt is None or data_size is None:
        raise AudioError('WAV without fmt/data chunk')
    tag, channels, rate, _, block, bits = fmt
    if fact is not None:
        samples = fact
    elif tag == 0x11:              # IMA ADPCM samples per block
        per_block = (block - 4 * channels) * 2 // channels + 1
        samples = data_size // block * per_block
    else:
        samples = data_size // max(1, block)
    return rate, samples


_BITRATES = {  # bitrates in kbit/s: MPEG1 layer III, then MPEG2 and 2.5 layer III
    1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0],
    2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],
}
_RATES = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}


def _mp3(d):
    """Rate and sample count, from walking every frame: one bitrate estimate is wrong for
    variable bitrate files."""
    pos = 0
    if d[:3] == b'ID3':                # skip an ID3v2 tag
        size = d[6] << 21 | d[7] << 14 | d[8] << 7 | d[9]
        pos = 10 + size
    rate = 0
    samples = 0
    trim = 0
    first = True
    while pos + 4 <= len(d):
        h = _mp3_frame(d, pos)
        if h is None:
            pos += 1
            continue
        r, n, length = h
        if rate and r != rate:         # a false sync inside the audio data
            pos += 1
            continue
        rate = r
        info = _mp3_info(d, pos, length) if first else None
        first = False
        if info is None:
            samples += n
        else:
            trim = info                # an info frame holds no sound
        pos += length
    if not rate:
        raise AudioError('no MP3 frame header found')
    return rate, max(samples - trim, 1)


def _mp3_info(d, pos, length):
    """For a Xing or Info frame, the encoder delay plus padding from its LAME tag (the
    silence the encoder added, which browsers drop when decoding), else None."""
    frame = d[pos:pos + length]
    k = max(frame.find(b'Xing'), frame.find(b'Info'))
    if k < 0:
        return None
    lame = k + 120
    if frame[lame:lame + 4] != b'LAME' and frame[lame:lame + 4] != b'Lavc':
        return 0
    a, b, c = frame[lame + 21:lame + 24]
    return (a << 4 | b >> 4) + ((b & 15) << 8 | c)


def _mp3_frame(d, pos):
    """(rate, samples, length in bytes) of a Layer III frame header at pos, or None."""
    if d[pos] != 0xFF or d[pos + 1] & 0xE0 != 0xE0:
        return None
    ver = (d[pos + 1] >> 3) & 3        # 3 MPEG-1, 2 MPEG-2, 0 MPEG-2.5
    layer = (d[pos + 1] >> 1) & 3      # 1 is Layer III
    br = (d[pos + 2] >> 4) & 15
    sr = (d[pos + 2] >> 2) & 3
    pad = (d[pos + 2] >> 1) & 1
    if ver == 1 or layer != 1 or sr == 3 or not 0 < br < 15:
        return None
    rate = _RATES[ver][sr]
    kbps = _BITRATES[1 if ver == 3 else 2][br]
    if ver == 3:
        return rate, 1152, 144000 * kbps // rate + pad
    return rate, 576, 72000 * kbps // rate + pad


def synth_wav(wave, f0, f1, seconds, volume, rate=22050):
    """A generated sound: (wav bytes, rate, sample count). The frequency slides from f0 to
    f1 on a log scale, with a 5 ms attack and a fade to silence."""
    import math
    import random
    if wave not in ('sine', 'square', 'saw', 'triangle', 'noise'):
        raise ValueError(f'unknown wave {wave!r} (sine, square, saw, triangle, noise)')
    if not 0 < seconds <= 10 or f0 <= 0 or f1 <= 0:
        raise ValueError('frequencies must be above 0 and seconds between 0 and 10')
    rnd = random.Random(f'{wave}{f0}{f1}{seconds}')       # the same sound on every build
    n = max(1, int(seconds * rate))
    out = []
    phase = 0
    hold = 0
    for i in range(n):
        t = i / n
        f = f0 * (f1 / f0) ** t
        phase = (phase + f / rate) % 1
        if wave == 'sine':
            s = math.sin(phase * 2 * math.pi)
        elif wave == 'square':
            s = 1 if phase < 0.5 else -1
        elif wave == 'saw':
            s = phase * 2 - 1
        elif wave == 'triangle':
            s = 1 - 4 * abs(phase - 0.5)
        else:
            # noise held for one period of f, so its pitch slides too
            if phase < f / rate:
                hold = rnd.uniform(-1, 1)
            s = hold
        env = min(1, i / (0.005 * rate)) * (1 - t) ** 1.5
        out.append(s * env * volume)
    return wav_bytes(out, rate), rate, n


def wav_bytes(samples, rate=22050):
    """16-bit mono PCM WAV from samples between -1 and 1."""
    pcm = b''.join(struct.pack('<h', max(-32767, min(32767, int(s * 32767)))) for s in samples)
    return (b'RIFF' + struct.pack('<I', 36 + len(pcm)) + b'WAVE'
            + b'fmt ' + struct.pack('<IHHIIHH', 16, 1, 1, rate, rate * 2, 2, 16)
            + b'data' + struct.pack('<I', len(pcm)) + pcm)
