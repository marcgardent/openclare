"""Where two lines of points cross: nothing of Blender, numpy only (`pins`
finds the crossings of the loops with it, and the soft pins)."""

import math

import numpy

# Two crossings of two loops nearer than this many steps are one.
SAME_CROSSING = 1.0
# How many segments of a line a box of `blocks` holds.
BLOCK = 32
# The most pairs of blocks looked at, and of crossings kept, for two lines:
# far over what two drawn lines need, it bounds the time and the memory lines
# no one drew would take.
MOST_LOOKS = 20_000
MOST_PLACES = 1000


class Looks:
    """How many pairs of blocks may still be looked at."""

    def __init__(self, left=MOST_LOOKS):
        self.left = left

    def taken(self, count):
        """How many of `count` pairs may be looked at, now taken."""
        count = min(count, self.left)
        self.left -= count
        return count


def blocks(starts, ends, near):
    """The boxes of the segments (`starts`, `ends`) by runs of BLOCK, grown
    by `near`: (lows, highs), one row a run."""
    count = -(-len(starts) // BLOCK)
    pad = count * BLOCK - len(starts)
    low = numpy.minimum(starts, ends)
    high = numpy.maximum(starts, ends)
    if pad:
        low = numpy.concatenate([low, numpy.repeat(low[-1:], pad, axis=0)])
        high = numpy.concatenate([high, numpy.repeat(high[-1:], pad, axis=0)])
    return low.reshape(count, BLOCK, 3).min(axis=1) - near, high.reshape(count, BLOCK, 3).max(axis=1) + near


def overlapping(first, second, looks):
    """The pairs of a box of `first` and one of `second` (`blocks`) that
    meet, no more than `looks` allows: one box of `first` at a time, so that
    lines of any length fit in memory."""
    for i, (low, high) in enumerate(zip(*first)):
        met = numpy.nonzero(((low <= second[1]) & (second[0] <= high)).all(-1))[0]
        for j in met[:looks.taken(len(met))]:
            yield i, j
        if not looks.left:
            return


def crossings(first, first_closed, second, second_closed, near, looks=None):
    """Where two lines (arrays of n by 3) cross: the places where a segment
    of each passes nearer than `near` to one of the other, between their
    ends, one for each crossing; those found within `looks` (`Looks`), which
    several calls may share."""
    looks = looks or Looks()

    def segments(points, closed):
        points = numpy.asarray(points, numpy.float64)
        ends = numpy.roll(points, -1, axis=0) if closed else points[1:]
        return (points if closed else points[:-1]), ends

    a0, a1 = segments(first, first_closed)
    b0, b1 = segments(second, second_closed)
    if not len(a0) or not len(b0):
        return []
    d1, d2 = a1 - a0, b1 - b0
    hits = []
    # Only the blocks of segments whose boxes, grown by `near`, overlap are
    # looked at: two lines cross in a few places, and most of their pairs of
    # segments are far apart.
    a_blocks, b_blocks = blocks(a0, a1, near), blocks(b0, b1, near)
    for i0, j0 in overlapping(a_blocks, b_blocks, looks):
        a_part = slice(i0 * BLOCK, (i0 + 1) * BLOCK)
        b_part = slice(j0 * BLOCK, (j0 + 1) * BLOCK)
        p, u = a0[a_part, None, :], d1[a_part, None, :]
        q, v = b0[None, b_part, :], d2[None, b_part, :]
        r = p - q
        aa, bb = (u * u).sum(-1), (v * v).sum(-1)
        ab, ar, br = (u * v).sum(-1), (u * r).sum(-1), (v * r).sum(-1)
        det = aa * bb - ab * ab
        with numpy.errstate(divide="ignore", invalid="ignore"):
            s = (ab * br - bb * ar) / det
            t = (aa * br - ab * ar) / det
        ok = (det > 1e-12 * aa * bb) & (s >= 0.0) & (s <= 1.0) & (t >= 0.0) & (t <= 1.0)
        on_a = p + s[..., None] * u
        on_b = q + t[..., None] * v
        gap = numpy.linalg.norm(on_a - on_b, axis=-1)
        for i, j in zip(*numpy.nonzero(ok & (gap < near))):
            hits.append((gap[i, j], tuple(0.5 * (on_a[i, j] + on_b[i, j]))))
    out = []
    for _, place in sorted(hits):
        if all(math.dist(place, other) > SAME_CROSSING * near for other in out):
            out.append(place)
            if len(out) == MOST_PLACES:
                break
    return out
