"""Whether a mesh has a line of edges along a closed curve: how far from the
curve the closest line of edges that goes round it strays. Numpy alone, to be
run in Blender and out of it (test_follow.py)."""

import collections
import heapq

import numpy


def resampled(curve, step):
    """The closed `curve` as points no further than `step` apart."""
    points = []
    for a, b in zip(curve, numpy.roll(curve, -1, axis=0)):
        count = max(1, int(numpy.ceil(numpy.linalg.norm(b - a) / step)))
        points.append(a + (b - a) * (numpy.arange(count) / count)[:, None])
    return numpy.concatenate(points)


def nearest(points, others):
    """For each of `points`, how far the nearest of `others` is, and which."""
    far, which = [], []
    for part in numpy.array_split(points, max(1, len(points) * len(others) // 4_000_000)):
        gaps = numpy.linalg.norm(part[:, None] - others[None], axis=2)
        which.append(gaps.argmin(axis=1))
        far.append(gaps.min(axis=1))
    return numpy.concatenate(far), numpy.concatenate(which)


def goes_round(edges, turn):
    """The index of an edge that closes a line of `edges` round the curve, or
    None. `turn` is the share of the curve each edge runs along: along a line
    of edges that comes back without going round, the shares add to nothing."""
    links = collections.defaultdict(list)
    for k, (a, b) in enumerate(edges):
        links[a].append((b, turn[k], k))
        links[b].append((a, -turn[k], k))
    at = {}
    for start in links:
        if start in at:
            continue
        at[start], queue = 0.0, [start]
        while queue:
            one = queue.pop()
            for other, along, k in links[one]:
                if other not in at:
                    at[other] = at[one] + along
                    queue.append(other)
                elif abs(at[one] + along - at[other]) > 0.5:
                    return k
    return None


def shortest_round(edges, turn, lengths, start):
    """The vertices of the shortest line of `edges` once round the curve from
    `start`, back to it."""
    links = collections.defaultdict(list)
    for (a, b), along, length in zip(edges, turn, lengths):
        links[a].append((b, along, length))
        links[b].append((a, -along, length))
    best, queue = {}, [(0.0, start, 0.0, None)]
    while queue:
        far, one, along, before = heapq.heappop(queue)
        # Which turn round the curve this is, from the start.
        key = (one, round(along, 4))
        if key in best:
            continue
        best[key] = before
        if one == start and abs(abs(along) - 1.0) < 1e-3:
            line = []
            while key is not None:
                line.append(key[0])
                key = best[key]
            return line
        if abs(along) < 1.5:
            for other, more, length in links[one]:
                heapq.heappush(queue, (far + length, other, along + more, key))
    return None


def along_curve(vertices, edges, curve):
    """How the edges of a mesh follow the closed `curve`: {"gap": how far the
    closest closed line of edges round the curve and the curve stray from each
    other, both ways; "quad": the median length of the edges near the curve;
    "edges": how many edges that line has; "line": its vertices}. The gap is
    infinite when no line of edges goes round within two quads of the curve."""
    vertices, curve, edges = (numpy.asarray(one) for one in (vertices, curve, edges))
    vertices, curve = vertices.astype(float), curve.astype(float)
    ends = vertices[edges]
    lengths = numpy.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
    near, _ = nearest(ends.mean(axis=1), resampled(curve, numpy.median(lengths)))
    quad = float(numpy.median(lengths[near < 2.0 * numpy.median(lengths)]))
    points = resampled(curve, quad / 50.0)
    share = numpy.arange(len(points)) / len(points)

    kept = numpy.flatnonzero(near < 3.0 * quad)
    edges, ends, lengths = edges[kept], ends[kept], lengths[kept]
    places = (ends[:, :1] + (ends[:, 1:] - ends[:, :1]) * numpy.linspace(0.0, 1.0, 9)[None, :, None])
    far, which = nearest(places.reshape(-1, 3), points)
    far = far.reshape(len(edges), -1).max(axis=1)
    which = which.reshape(len(edges), -1)
    turn = share[which]
    # From one end of an edge to the other, step by step, the short way.
    steps = (numpy.diff(turn, axis=1) + 0.5) % 1.0 - 0.5
    turn = steps.sum(axis=1)

    # The closest line: the smallest gap within which the edges go round.
    order = numpy.sort(far[far <= 2.0 * quad])
    low, high = 0, len(order)
    while low < high:
        middle = (low + high) // 2
        within = far <= order[middle]
        if goes_round(edges[within], turn[within]) is None:
            low = middle + 1
        else:
            high = middle
    if low == len(order):
        return {"gap": float("inf"), "quad": quad, "edges": 0, "line": []}
    within = far <= order[low]
    closing = goes_round(edges[within], turn[within])
    line = shortest_round(edges[within], turn[within], lengths[within], edges[within][closing][0])
    if line is None:
        return {"gap": float("inf"), "quad": quad, "edges": 0, "line": []}
    drawn = vertices[line]
    drawn = numpy.concatenate([a + (b - a) * (numpy.arange(50) / 50.0)[:, None] for a, b in zip(drawn, drawn[1:])])
    back, _ = nearest(points, drawn)
    return {"gap": float(max(order[low], back.max())), "quad": quad, "edges": len(line) - 1,
            "line": [int(one) for one in line]}
