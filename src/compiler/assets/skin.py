"""Bone weights (.skin) and bone animations (.anim): JSON files written by a Blender export.

.skin: {"bones": B, "vertices": [[x, y, z, bone, weight, bone, weight, ...], ...]}, one entry
per vertex of the matching .obj, in its order, at the rest pose (Kizu axes, Y up).
.anim: {"fps": F, "frames": N, "bones": B, "matrices": [...]}, per frame and bone the 12
numbers (3 rows of 4) of the matrix taking a rest position to its posed position.
"""
import json


class SkinError(Exception):
    pass


def _read(path):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        raise SkinError(f'{path}: {e}')


def read_skin(path):
    """(vertices, bones, numbers): per vertex rest x y z, n, then n pairs (bone * 12, weight)."""
    doc = _read(path)
    bones = doc['bones']
    values = []
    for v in doc['vertices']:
        pairs = v[3:]
        if len(v) < 3 or len(pairs) % 2:
            raise SkinError(f'{path}: a vertex needs x y z then bone, weight pairs')
        values += v[:3] + [len(pairs) // 2]
        for k in range(0, len(pairs), 2):
            if not 0 <= pairs[k] < bones:
                raise SkinError(f'{path}: bone {pairs[k]} out of range (bones: {bones})')
            values += [pairs[k] * 12, pairs[k + 1]]
    return len(doc['vertices']), bones, values


def read_anim(path):
    """(frames, bones, fps, numbers)."""
    doc = _read(path)
    frames, bones = doc['frames'], doc['bones']
    if len(doc['matrices']) != frames * bones * 12:
        raise SkinError(f'{path}: expected {frames * bones * 12} numbers, '
                        f'got {len(doc["matrices"])}')
    return frames, bones, doc['fps'], doc['matrices']
