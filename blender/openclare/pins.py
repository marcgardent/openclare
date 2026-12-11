"""Pins: control points of loops held on each other (GP3.1, docs/DOM.md,
docs/DRAW_ON_MESH.md section 3 bis).

A pin holds control points of loops together: two or more points, of one
loop or several, are one place, kept on each point by the id of the next
(`OpenclareLoopControl.id`, `pin_target`), round a cycle (A to B to A for
two), never by a position. Dragging one drags the others.

These are the hard pins, declared by the artist and kept in the file; where
two loops cross and no hard pin holds them is a soft pin (`soft_pins`), found
again as the loops move, gone when they no longer cross, made hard by a
lasso round it.

Only points are pinned, two or more, never two of one loop. A lasso
(`keyboard`) pins what it takes: the points inside, and a point put on each
other loop running through it, all at the middle of the points, or with no
point where two loops cross in it. Two ends of lines taken alone are merged,
not pinned: the loops joined, or one closed. A point dragged and dropped on
a point or a loop is pinned, or merged, the same way.

The pins are imposed again after every write of a loop by a tool
(`edit.Session.take` calls `impose` with the loop written), and after the
loops followed a change of the shape or were anchored again (`anchor`): a
point is moved only through its loop's curve, laid on the surface again.
"""

import math

from . import bezier, loops

# The kinds of `pin_kind`: none, or pinned (X); 1 is kept free.
NONE, X = 0, 2
# How many times the pins are imposed in a row, each loop moved telling the
# pins on it.
ROUNDS = 4
# A point nearer its place than this share of the step is left where it is.
STILL = 1e-3
# Two crossings of two loops nearer than this many steps are one.
SAME_CROSSING = 1.0
# A pin being imposed: the writes it makes impose none.
IMPOSING = [False]
# Where each control point was when the pins were last imposed, by the
# address of the mesh: {id: position}. What moved since is what was dragged.
LAST = {}


class quiet:
    """Loops written with no pin imposed meanwhile: the pins are imposed
    once, after (`pin_together`)."""

    def __enter__(self):
        self.was, IMPOSING[0] = IMPOSING[0], True

    def __exit__(self, *_):
        IMPOSING[0] = self.was


def by_id(project):
    """Each control point of `project` by its id: (loop, index, control)."""
    found = {}
    for k, loop in enumerate(project.items):
        for n, control in enumerate(loop.controls):
            if control.id > 0:
                found[control.id] = (k, n, control)
    return found


def any_pin(project):
    import numpy

    for loop in project.items:
        if len(loop.controls):
            kinds = numpy.empty(len(loop.controls), numpy.int32)
            loop.controls.foreach_get("pin_kind", kinds)
            if kinds.any():
                return True
    return False


def unpin(control):
    control.pin_kind, control.pin_target = NONE, 0


def tidy(project, found=None):
    """Pins that name a point no longer there taken away: what `mend` could
    not keep."""
    found = by_id(project) if found is None else found
    for _, _, control in found.values():
        if control.pin_kind == NONE:
            continue
        target = found.get(control.pin_target)
        if control.pin_kind != X or target is None or control.pin_target == control.id:
            unpin(control)
        elif control.pin_kind == X and target[2].pin_kind != X:
            unpin(control)
    return found


def mend(project, order, gone):
    """The pins kept consistent when the control points `gone` (ids, of a
    loop whose points were `order`, ids in order) go: a cycle goes round
    them. `gone` maps each id to its (kind, target) before it went."""
    found = by_id(project)
    for _, _, control in found.values():
        if control.pin_kind == X and control.pin_target in gone:
            target = control.pin_target
            seen = set()
            while target in gone and target not in seen:
                seen.add(target)
                kind, after = gone[target]
                target = after if kind == X else 0
            if target in found and target != control.id:
                control.pin_target = target
            else:
                unpin(control)
    tidy(project)


def forget_loop(project, index):
    """The pins kept consistent before loop `index` of `project` is taken
    away."""
    loop = project.items[index]
    order = [control.id for control in loop.controls]
    gone = {control.id: (control.pin_kind, control.pin_target) for control in loop.controls}
    for control in loop.controls:
        unpin(control)
        control.id = 0
    if any(one > 0 for one in order):
        mend(project, order, gone)


def successor(control):
    return control.pin_target if control.pin_kind == X else control.id


def group_of(found, one):
    """The ids of the X cycle `one` is in (itself alone if none)."""
    group, at = [one], one
    while True:
        at = successor(found[at][2])
        if at == one or at not in found or at in group:
            return group
        group.append(at)


def groups(found):
    """The X cycles: lists of ids."""
    done, out = set(), []
    for one, (_, _, control) in found.items():
        if control.pin_kind == X and one not in done:
            group = group_of(found, one)
            done.update(group)
            out.append(group)
    return out


def tie(found, a, b):
    """The X cycles of the ids `a` and `b` made one: their successors
    swapped. Nothing if they are one already."""
    if b in group_of(found, a):
        return
    first, second = found[a][2], found[b][2]
    after_a, after_b = successor(first), successor(second)
    first.pin_kind, first.pin_target = X, after_b
    second.pin_kind, second.pin_target = X, after_a


def untie(found, one):
    """`one` taken out of its X cycle, the others kept round."""
    control = found[one][2]
    if control.pin_kind != X:
        return
    group = group_of(found, one)
    before = found[group[-1]][2]
    after = control.pin_target
    if after == group[-1] and len(group) == 2:
        unpin(before)
    else:
        before.pin_target = after
    unpin(control)


class Loops:
    """The sessions of the loops of `owner` that pins move, made when first
    needed: each loop's curve, and how it is laid."""

    def __init__(self, context, owner, hurried=False):
        from . import edit

        self.context, self.owner, self.hurried = context, owner, hurried
        self.sessions = {}
        self.edit = edit

    def __getitem__(self, k):
        if k not in self.sessions:
            session = self.edit.Session(self.context, self.owner, k)
            self.sessions[k] = session if session.curve else None
        return self.sessions[k]

    def take(self, k, curve):
        session = self[k]
        return session is not None and session.take(curve, hurried=self.hurried)


def curve_now(project, k):
    loop = project.items[k]
    return loops.curve_of(loop), loop.closed and len(loop.points) > 2


def impose(context, owner, moved, hurried=False, settle=False):
    """The pins of `owner` imposed after the loops `moved` (indices) were
    written: the points pinned with theirs follow; a point
    slides on the loop it rests on. `settle`: every pin put right, as after
    the shape changed. Returns the loops it moved."""
    from . import mirror

    if IMPOSING[0]:
        return set()
    project = owner.data.openclare_loops
    if not any_pin(project) and not mirror.any_held(owner):
        return set()
    with quiet():
        return _impose(context, owner, project, set(moved), hurried, settle)


def remember(owner, found=None):
    """Where the control points of `owner` are now, for the next `impose`."""
    found = by_id(owner.data.openclare_loops) if found is None else found
    LAST[owner.data.as_pointer()] = {one: tuple(control.co) for one, (_, _, control) in found.items()}


def _impose(context, owner, project, changed, hurried, settle):
    from . import draw, mirror

    sessions = Loops(context, owner, hurried)
    step = draw.step_of(owner)
    still = STILL * step
    moved_now = set()
    last = LAST.get(owner.data.as_pointer(), {})

    def moved(one, control):
        return math.dist(control.co, last.get(one, control.co))

    for _ in range(ROUNDS):
        found = tidy(project)
        places = {}  # loop: {index: place}
        for group in groups(found):
            members = [(moved(one, found[one][2]), found[one]) for one in group]
            movers = [m for m in members if m[0] > still]
            spread = max(math.dist(members[0][1][2].co, m[1][2].co) for m in members)
            if movers:
                # The point dragged: the others go with it.
                source = max(movers, key=lambda m: m[0])[1]
            elif spread > still and (settle or any(m[1][0] in changed for m in members)):
                source = next((m[1] for m in members if m[1][0] in changed), members[0][1])
            else:
                continue
            # On the cut of the mirror if a point of it is held there.
            place = mirror.held_place(context, owner, [m[1][2] for m in members], tuple(source[2].co))
            for _, (k, n, control) in members:
                if math.dist(control.co, place) > still:
                    places.setdefault(k, {})[n] = place
        # The points held on the cut that left it, put back on it.
        for (k, n), place in mirror.strays(context, owner).items():
            places.setdefault(k, {}).setdefault(n, place)
        remember(owner, found)
        last = LAST[owner.data.as_pointer()]
        if not places:
            break
        changed = set()
        for k, moves in places.items():
            session = sessions[k]
            if session is None:
                continue
            curve = session.curve
            for n, place in moves.items():
                if n < len(curve):
                    curve = bezier.moved(curve, session.closed, n, place, session.surface)
            if sessions.take(k, curve):
                changed.add(k)
        moved_now |= changed
        if not changed:
            break
    remember(owner)
    return moved_now


# How many segments of a line a box of `blocks` holds.
BLOCK = 32


def blocks(starts, ends, near):
    """The boxes of the segments (`starts`, `ends`) by runs of BLOCK, grown
    by `near`: (lows, highs), one row a run."""
    import numpy

    count = -(-len(starts) // BLOCK)
    pad = count * BLOCK - len(starts)
    low = numpy.minimum(starts, ends)
    high = numpy.maximum(starts, ends)
    if pad:
        low = numpy.concatenate([low, numpy.repeat(low[-1:], pad, axis=0)])
        high = numpy.concatenate([high, numpy.repeat(high[-1:], pad, axis=0)])
    return low.reshape(count, BLOCK, 3).min(axis=1) - near, high.reshape(count, BLOCK, 3).max(axis=1) + near


def overlapping(first, second):
    """Which boxes of `first` meet which of `second` (`blocks`): a matrix of
    booleans."""
    return ((first[0][:, None, :] <= second[1][None, :, :]) & (second[0][None, :, :] <= first[1][:, None, :])).all(-1)


def crossings(first, first_closed, second, second_closed, near):
    """Where two lines (arrays of n by 3) cross: the places where a segment
    of each passes nearer than `near` to one of the other, between their
    ends, one for each crossing."""
    import numpy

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
    for i0, j0 in zip(*numpy.nonzero(overlapping(a_blocks, b_blocks))):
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
    return out


def point_at(session, place, near):
    """The curve of `session` with a control point at `place` of its line,
    put there if none is nearer than `near`; and that curve."""
    curve, closed, surface = session.curve, session.closed, session.surface
    gaps = [math.dist(control[0], place) for control in curve]
    if min(gaps) > near:
        index, t, _ = bezier.nearest_on(curve, closed, place, surface)
        if 0.0 < t < 1.0:
            curve = bezier.added(curve, closed, index, t, surface)
    return curve


def nearest_control(curve, place):
    return min(range(len(curve)), key=lambda n: math.dist(curve[n][0], place))


# The soft pins of each mesh, and what they were found from.
SOFT = {}


def soft_pins(owner):
    """The soft pins of `owner`: the places where two visible loops cross
    and no hard pin holds them, found again whenever the loops are written,
    and gone when the loops no longer cross. A lasso round one makes it a
    hard pin (`pin_inside`). Hard pins are those made by the artist and kept
    in the file."""
    from . import draw

    mesh = owner.data
    items = mesh.openclare_loops.items
    near = 0.5 * draw.step_of(owner)
    hard = [tuple(control.co) for loop in items for control in loop.controls if control.pin_kind]
    # Written by a tool, or moved by a sculpt: the points say it.
    lines = [(loops.points_of(loop), loop.closed and len(loop.points) > 2) if loops.visible(loop) and len(loop.points) >= 2
             else None for loop in items]
    keys = [None if line is None else (line[0].tobytes(), line[1]) for line in lines]
    key = (near, tuple(keys), tuple(hard))
    kept = SOFT.get(mesh.as_pointer())
    if kept is not None and kept[0] == key:
        return kept[2]
    # The crossings of each pair of lines, kept with the two lines they are
    # of: while one loop is dragged, only its pairs are looked at again.
    pairs_before = kept[1] if kept is not None else {}
    pairs, found = {}, []
    for a in range(len(lines)):
        for b in range(a + 1, len(lines)):
            if lines[a] is None or lines[b] is None:
                continue
            pair = (keys[a], keys[b], near)
            places = pairs_before.get(pair)
            if places is None:
                places = crossings(lines[a][0], lines[a][1], lines[b][0], lines[b][1], near)
            pairs[pair] = places
            for place in places:
                if all(math.dist(place, other) > 4.0 * near for other in hard):
                    found.append(place)
    SOFT[mesh.as_pointer()] = (key, pairs, found)
    return found


class Refused(Exception):
    """Why the points chosen cannot be pinned."""


def pin_inside(context, owner, points, lines, keep):
    """What a lasso takes, pinned: `points` the control points inside it
    ({loop: indices}), `lines` the other loops whose line runs through it,
    `keep` whether a place is inside it. Two ends of lines are merged, not
    pinned (`merge_ends`). Otherwise every point taken and a point put on
    each line taken are pinned together, at the middle of the points, or
    with no point where the first two lines cross in the lasso. Two points
    of one loop are never pinned together. Returns what was done, in words;
    raises Refused."""
    from . import draw

    taken = one_per_loop(owner, sorted((k, n) for k, found in points.items() for n in found), lines)
    lines = [k for k in lines if k not in {j for j, _ in taken}]
    if len(taken) + len(lines) < 2:
        raise Refused("A pin takes two points or more, of different loops: points, or loops crossing")
    if taken:
        place = tuple(sum(owner.data.openclare_loops.items[k].controls[n].co[i] for k, n in taken) / len(taken)
                      for i in range(3))
        place = draw.surface_of(draw.surface_tree(context, owner))(place)[0]
        if lines:
            # On the line: the points go to it, not it to them.
            place = on_loop(context, owner, lines[0], place)
    else:
        place = crossing_of(context, owner, lines[0], lines[1], keep)
    return pin_together(context, owner, taken, lines, place)


def one_per_loop(owner, taken, lines):
    """The points of a lasso that can be pinned together (docs/DOM.md P1,
    DOM-19): of several points of one loop, the one nearest the middle of
    all, the others left out; the two ends of one loop, alone of it, kept
    (they close it)."""
    if not taken:
        return taken
    project = owner.data.openclare_loops
    middle = tuple(sum(project.items[k].controls[n].co[i] for k, n in taken) / len(taken) for i in range(3))
    kept = []
    for k in sorted({k for k, _ in taken}):
        mine = [n for j, n in taken if j == k]
        if len(mine) == 2 and k not in lines and all(is_end(owner, k, n) for n in mine):
            kept += [(k, n) for n in mine]
        else:
            kept.append((k, min(mine, key=lambda n: math.dist(project.items[k].controls[n].co, middle))))
    return kept


def pin_dropped(context, owner, point, target, place):
    """A control point dropped (drag and drop, the end of a Draw stroke): on
    another point ("POINT", loop, index), brought to it; on a loop ("LINE",
    loop), brought to a point put on it where it was dropped; then the
    connection rule."""
    k, n = point
    project = owner.data.openclare_loops
    if target[0] == "MIRROR":
        # On the cut of the mirror: put there, held there (M4).
        from . import mirror

        mirror.hold_points(context, owner, {k: {n}})
        return "Pinned the point on the mirror"
    if target[0] == "POINT":
        j, m = target[1:]
        return pin_together(context, owner, [point, (j, m)], [], tuple(project.items[j].controls[m].co))
    if place is None:
        place = tuple(project.items[k].controls[n].co)
    return pin_together(context, owner, [point], [target[1]], on_loop(context, owner, target[1], place))


def on_loop(context, owner, k, place):
    """The place of the line of loop `k` nearest `place`."""
    from . import draw

    curve, closed = curve_now(owner.data.openclare_loops, k)
    paper, step = draw.paper_of(context, owner), draw.step_of(owner)
    along = paper.along(curve, closed, tuple(place), step)
    on = paper.at(curve, closed, *along, step) if along is not None else None
    if on is None:
        raise Refused("No point can be put on that loop")
    return on


def is_end(owner, k, n):
    loop = owner.data.openclare_loops.items[k]
    return not loop.closed and n in (0, len(loop.controls) - 1)


def crossing_of(context, owner, a, b, keep=None):
    """Where the loops `a` and `b` cross (in the lasso, `keep`); raises
    Refused if they do not."""
    from . import draw

    project = owner.data.openclare_loops
    lines = [(loops.points_of(project.items[k]), project.items[k].closed and len(project.items[k].points) > 2)
             for k in (a, b)]
    places = crossings(lines[0][0], lines[0][1], lines[1][0], lines[1][1], 0.5 * draw.step_of(owner))
    places = [place for place in places if keep is None or keep(place)]
    if not places:
        raise Refused("These loops do not cross there")
    return places[0]


def pin_together(context, owner, taken, lines, place):
    """The one meeting of points (docs/PINS.md, the connection rule): the
    control points `taken` ((loop, index)) and a control point put on each
    loop of `lines` at `place`, all brought to `place`, then connected two by
    two by `connect`. Every gesture that brings points together comes here.
    Returns what was done, in words."""
    project = owner.data.openclare_loops
    if len(taken) + len(lines) < 2:
        raise Refused("A pin takes two points or more, of different loops")
    for k in {k for k, _ in taken} | set(lines):
        mine = [n for j, n in taken if j == k]
        if len(mine) + (k in lines) > 1 and not (len(mine) == 2 and k not in lines and all(is_end(owner, k, n) for n in mine)):
            raise Refused("Two points of one loop are never pinned together")
    from . import mirror

    # A pin with a point held on the cut of the mirror is held there (M3).
    place = mirror.held_place(context, owner, [project.items[k].controls[n] for k, n in taken], place)
    sessions = Loops(context, owner)
    remember(owner)
    with quiet():
        ends = list(taken) + [(k, put_on(context, owner, k, place, sessions)) for k in lines]
        # Only the points not there yet are moved: a point already there
        # stays exactly as it was.
        away = {(k, n): tuple(place) for k, n in ends if not same_place(project.items[k].controls[n].co, place)}
        if away and not move_points(context, owner, away):
            raise Refused("The loops cannot be laid with these points together")
    said = resolve(context, owner, [project.items[k].controls[n].id for k, n in ends])
    added = f", {len(lines)} point{'s' if len(lines) != 1 else ''} put on the loops" if lines else ""
    return said + added


def resolve(context, owner, ids):
    """Points of the ids `ids`, at one place, connected in the one order of
    docs/DOM.md P5, whatever their order: the two ends of one loop close it;
    the ends left, of different loops, fuse two by two; what is left (the
    points fused, inner points, an end alone) is pinned as one pin. Returns
    the words of each step."""
    project = owner.data.openclare_loops

    def place_of(one):
        k, n, _ = by_id(project)[one]
        return k, n

    def ends_of(remaining):
        return [one for one in remaining if is_end(owner, *place_of(one))]

    said, remaining = [], list(dict.fromkeys(ids))
    # The two ends of one loop: it closes.
    for one in list(remaining):
        if one not in remaining or one not in ends_of(remaining):
            continue
        other = next((two for two in ends_of(remaining) if two != one and place_of(two)[0] == place_of(one)[0]), None)
        if other is not None:
            kept, words = connect(context, owner, one, other)
            remaining = [kept if two in (one, other) else two for two in remaining]
            remaining = list(dict.fromkeys(remaining))
            said.append(words)
    # The ends left, of different loops: fused two by two.
    while len(ends_of(remaining)) >= 2:
        one, other = ends_of(remaining)[:2]
        kept, words = connect(context, owner, one, other)
        remaining = list(dict.fromkeys(kept if two in (one, other) else two for two in remaining))
        said.append(words)
    # What is left: one pin.
    joined = remaining[0]
    for other in remaining[1:]:
        joined, words = connect(context, owner, joined, other)
        said.append(words)
    return "; ".join(dict.fromkeys(said))


def same_place(a, b):
    return math.dist(a, b) <= 1e-6 * (1.0 + max(map(abs, b)))


def connection(owner, a, b):
    """The connection rule (docs/PINS.md): what the control points `a` and
    `b` ((loop, index)) become brought together: "close" (the two ends of
    one loop), "fuse" (ends of two loops), "pin", or "refuse" (two points of
    one loop, not its two ends)."""
    (k, n), (j, m) = a, b
    if k == j:
        return "close" if n != m and is_end(owner, k, n) and is_end(owner, j, m) else "refuse"
    if is_end(owner, k, n) and is_end(owner, j, m):
        return "pin" if across_cut(owner, a, b) else "fuse"
    return "pin"


def across_cut(owner, a, b):
    """Whether the control points `a` and `b`, ends of two loops, meet on
    the cut of the mirror from its two sides: fused, the one loop would
    cross the cut (docs/DOM.md M2), so they are pinned there instead."""
    from . import mirror

    items = owner.data.openclare_loops.items
    (k, n), (j, m) = a, b
    if not (mirror.on_cut(owner, tuple(items[k].controls[n].co)) and mirror.on_cut(owner, tuple(items[j].controls[m].co))):
        return False
    other = [tuple(control.co) for control in items[j].controls]
    return any(mirror.across_from(owner, other, tuple(control.co)) for control in items[k].controls)


def connect(context, owner, a, b):
    """The control points of ids `a` and `b` connected by the connection
    rule: at the same place, merged (ends) or pinned; apart, a segment
    between two ends, or the loop of A (an end first) completed by a new
    point at B, pinned with it. Returns (the id that stands for the place
    joined, what was done in words)."""
    project = owner.data.openclare_loops
    found = by_id(project)
    (k, n, first), (j, m, second) = found[a], found[b]
    together = same_place(first.co, second.co)
    kind = connection(owner, (k, n), (j, m))
    if kind == "refuse":
        raise Refused("Two points of one loop are never pinned together")
    if kind in ("close", "fuse"):
        said = merge_ends(context, owner, (k, n), (j, m), segment=not together)
        kept = by_id(project)
        return (a if a in kept else b), said
    if not together:
        if not is_end(owner, k, n) and is_end(owner, j, m):
            a, b, (k, n), (j, m), second = b, a, (j, m), (k, n), first
        loop, index = extrude(context, owner, k, n, tuple(second.co))
        a = project.items[loop].controls[index].id
    found = by_id(project)
    tie(found, a, b)
    remember(owner)
    impose(context, owner, {found[a][0], found[b][0]})
    return a, "Pinned the points together"


def extended(curve, end, place):
    """The curve with a control point at `place` after its end `end` (0 or
    the last), the handles of both ends made smooth again."""
    point = (tuple(place), tuple(place), tuple(place), False)
    curve = [point] + list(curve) if end == 0 else list(curve) + [point]
    new, old = (0, 1) if end == 0 else (len(curve) - 1, len(curve) - 2)
    for index in (old, new):
        curve = bezier.typed(curve, False, index, "AUTOMATIC")
    return curve, new


def session_of(context, owner, k, sessions=None):
    session = (sessions or Loops(context, owner))[k]
    if session is None:
        raise Refused("A loop without a curve cannot be edited so: edit it once")
    return session


def put_on(context, owner, k, place, sessions=None):
    """A control point put on loop `k` where its line passes nearest
    `place` (one already that near is taken): its index. Alt+click, and each
    loop a pin takes."""
    from . import draw

    session = session_of(context, owner, k, sessions)
    on = on_loop(context, owner, k, place)
    with quiet():
        if not session.take(point_at(session, on, 0.5 * draw.step_of(owner))):
            raise Refused("The loop cannot be laid with a point there")
    return nearest_control(session.curve, on)


def extrude(context, owner, k, n, place=None):
    """The one extrusion (docs/PINS.md UC3, UC4): a new point joined to
    control point `n` of loop `k`, at `place` or a little out: from an end
    the loop goes on; from inside a loop, a new loop from the point, pinned
    to it. Ctrl+click, E and F. Returns (loop, index) of the new point."""
    from . import mirror

    session = session_of(context, owner, k)
    loop = owner.data.openclare_loops.items[k]
    if (place is not None and is_end(owner, k, n) and mirror.on_cut(owner, tuple(loop.controls[n].co))
            and mirror.across_from(owner, [tuple(control.co) for control in loop.controls], place)):
        # From an end on the cut of the mirror to its other side: a new loop
        # from the point, which may go either side (docs/DOM.md DOM-24),
        # rather than the loop going on and stopping on the cut.
        return branch(context, owner, k, n, session, place), 1
    if is_end(owner, k, n):
        if place is None:
            point, left, right, _ = session.curve[n]
            away = bezier.sub(left, point) if n == 0 else bezier.sub(right, point)
            out = bezier.scale(away, 0.5) if bezier.norm(away) > 1e-12 else (session.step, 0.0, 0.0)
            place = session.surface(bezier.add(point, out))[0]
        curve, new = extended(session.curve, n, place)
        with quiet():
            if not session.take(curve):
                raise Refused("The loop cannot be laid there: it stays where it was")
        return k, new
    return branch(context, owner, k, n, session, place), 1


def branch(context, owner, k, n, session, to=None):
    """A new open loop from control point `n` of loop `k` to `to`, or a
    little out across it, its first point pinned to that one: the index of
    the new loop."""
    project = owner.data.openclare_loops
    point, left, right, _ = session.curve[n]
    if to is None:
        along = bezier.sub(right, left)
        normal = session.surface(point)[1]
        across = bezier.cross(normal, along) if bezier.norm(along) > 1e-12 else (1.0, 0.0, 0.0)
        out = bezier.scale(bezier.unit(across), 2.0 * session.step) if bezier.norm(across) > 1e-12 else (session.step, 0, 0)
        to = bezier.add(point, out)
    place = session.surface(tuple(to))[0]
    loops.add(owner.data, [point, place], False, loops.marks_of(project.items[k]))
    new = len(project.items) - 1
    curve = [(tuple(point),) * 3 + (False,), (tuple(place),) * 3 + (False,)]
    for index in (0, 1):
        curve = bezier.typed(curve, False, index, "AUTOMATIC")
    with quiet():
        fresh = Loops(context, owner)[new]
        if fresh is None or not fresh.take(curve):
            project.items.remove(new)
            raise Refused("A loop cannot be laid from there")
    connect(context, owner, project.items[k].controls[n].id, project.items[new].controls[0].id)
    return new


def drawn_pins(owner, points, closed, reach, skip=None):
    """Where a stroke under way, `points` (n by 3, in the space of the
    object), would connect once let go (`pin_drawn`): its crossings with
    the other visible loops, and each end within `reach` of one, each with
    the word of the connection rule ("Pin", or "Fuse" for an end on an end).
    [(place, word)], for the Draw mode to light before the release
    (docs/PINS.md UC7)."""
    import numpy

    from . import draw

    points = numpy.asarray(points, numpy.float64).reshape(-1, 3)
    if len(points) < 2:
        return []
    near = 0.5 * draw.step_of(owner)
    found = []
    ends = [] if closed else [points[0], points[-1]]
    for j, loop in enumerate(owner.data.openclare_loops.items):
        if j == skip or not loops.visible(loop) or len(loop.points) < 2:
            continue
        line = loops.points_of(loop).astype(numpy.float64)
        found += [(place, "Pin") for place in crossings(points, closed, line, loop.closed and len(line) > 2, near)]
        controls = numpy.array([tuple(control.co) for control in loop.controls], numpy.float64).reshape(-1, 3)
        for end in ends:
            if len(controls):
                gaps = numpy.linalg.norm(controls - end, axis=1)
                m = int(gaps.argmin())
                if gaps[m] <= reach:
                    # A stroke's end is an end: on an end, the loops fuse.
                    found.append((tuple(controls[m]), "Fuse" if is_end(owner, j, m) else "Pin"))
                    continue
            gaps = numpy.linalg.norm(line - end, axis=1)
            if gaps.min() <= reach:
                found.append((tuple(line[int(gaps.argmin())]), "Pin"))
    return found


def pin_drawn(context, owner, k, reach):
    """Loop `k`, just drawn, pinned to the others: each end that stops
    within `reach` of another loop snapped onto it and pinned there (to its
    control point if one is that near), and a pin at each crossing with
    another loop. Returns what was done, in words, or None."""
    from . import draw

    project = owner.data.openclare_loops
    items = project.items
    if not 0 <= k < len(items) or len(items[k].controls) < 2:
        return None
    pinned = crossed = 0
    # The stroke's points by their ids: a fuse moves its loop in the list.
    mine = [control.id for control in items[k].controls]
    ends = [] if items[k].closed else [mine[0], mine[-1]]
    places = []

    def located(ids):
        found = by_id(project)
        return next((found[one][:2] for one in ids if one in found), None)

    for end_id in ends:
        where = located([end_id])
        if where is None:
            continue
        k, n = where
        end = tuple(items[k].controls[n].co)
        best = None
        for j, loop in enumerate(items):
            if j == k or not loops.visible(loop) or len(loop.controls) < 2:
                continue
            controls = [tuple(control.co) for control in loop.controls]
            m = min(range(len(controls)), key=lambda m: math.dist(controls[m], end))
            if math.dist(controls[m], end) <= reach and (best is None or math.dist(controls[m], end) < best[0]):
                best = (math.dist(controls[m], end), ("POINT", j, m))
            try:
                on = on_loop(context, owner, j, end)
            except Refused:
                continue
            if math.dist(on, end) <= reach and (best is None or math.dist(on, end) < best[0] - 1e-9):
                best = (math.dist(on, end), ("LINE", j))
        if best is None:
            continue
        try:
            target = best[1]
            place = (tuple(items[target[1]].controls[target[2]].co) if target[0] == "POINT"
                     else on_loop(context, owner, target[1], end))
            pin_dropped(context, owner, (k, n), target, place)
            places.append(place)
            pinned += 1
        except Refused:
            continue
    near = 0.5 * draw.step_of(owner)
    where = located(mine)
    if where is None:
        return None
    k = where[0]
    for j in range(len(items)):
        if j == k or not loops.visible(items[j]) or len(items[j].controls) < 2:
            continue
        lines = [(loops.points_of(items[i]), items[i].closed and len(items[i].points) > 2) for i in (k, j)]
        for place in crossings(lines[0][0], lines[0][1], lines[1][0], lines[1][1], near):
            if any(math.dist(place, other) <= reach for other in places):
                continue  # an end pinned there already
            try:
                pin_together(context, owner, [], [k, j], place)
                places.append(place)
                crossed += 1
            except Refused:
                continue
    if not pinned and not crossed:
        return None
    return f"Pinned the loop drawn: {pinned} end{'s' if pinned != 1 else ''}, {crossed} crossing{'s' if crossed != 1 else ''}"


def alt_click(context, owner, k, place):
    """Alt+click on the line of loop `k` at `place` (docs/DOM.md DOM-12): a
    point put there, whatever is chosen. Returns (the point put, the words)."""
    return (k, put_on(context, owner, k, place)), "Put a point on the loop"


def land(context, owner, point, reach):
    """A point just extruded (Ctrl+click, E) that lands within `reach` of a
    control point of another loop, or of the other end of its own: the two
    brought together and connected by the rule; else within `reach` of the
    line of another loop: pinned to a point put on it there (docs/DOM.md P2).
    Returns the words, or None if it landed on nothing."""
    project = owner.data.openclare_loops
    k, n = point
    here = tuple(project.items[k].controls[n].co)
    best = None
    for j, loop in enumerate(project.items):
        if not loops.visible(loop):
            continue
        for m, control in enumerate(loop.controls):
            if j == k and (m == n or not (is_end(owner, k, n) and is_end(owner, j, m))):
                continue
            gap = math.dist(control.co, here)
            if gap <= reach and (best is None or gap < best[0]):
                best = (gap, (j, m))
    if best is not None:
        j, m = best[1]
        return pin_together(context, owner, [point, (j, m)], [], tuple(project.items[j].controls[m].co))
    line = line_near(context, owner, k, here, reach)
    if line is not None:
        return pin_together(context, owner, [point], [line[0]], line[1])
    # Near the cut of the mirror: put on it, held there (M4).
    from . import mirror

    return mirror.land(context, owner, point, reach)


def line_near(context, owner, k, here, reach):
    """The loop other than `k` whose line passes nearest `here`, within
    `reach`, and the place on it: (loop, place), or None."""
    from . import draw

    best = None
    for j, loop in enumerate(owner.data.openclare_loops.items):
        if j == k or not loops.visible(loop) or len(loop.points) < 2:
            continue
        # The sampled line first, a step apart, to look closer only near it.
        if min(math.dist(here, tuple(at)) for at in loops.points_of(loop)) > reach + draw.step_of(owner):
            continue
        try:
            on = on_loop(context, owner, j, here)
        except Refused:
            continue
        gap = math.dist(here, tuple(on))
        if gap <= reach and (best is None or gap < best[0]):
            best = (gap, j, tuple(on))
    return None if best is None else best[1:]


def join(context, owner, a, b):
    """F on two points ((loop, index)): the connection rule, the points
    where they are. Returns what was done, in words; raises Refused."""
    project = owner.data.openclare_loops
    ids = [project.items[k].controls[n].id for k, n in (a, b)]
    return connect(context, owner, *ids)[1]


def merge_ends(context, owner, a, b, segment=False):
    """Two ends of open loops made one point, at their middle, without a pin:
    the two loops joined into one, or one loop closed. `segment` (F, as in
    Blender): the ends kept, a segment made between them."""
    from . import draw

    project = owner.data.openclare_loops
    (k, n), (j, m) = a, b
    surface = draw.surface_of(draw.surface_tree(context, owner))
    first, second = project.items[k].controls[n], project.items[j].controls[m]
    place = surface(bezier.scale(bezier.add(tuple(first.co), tuple(second.co)), 0.5))[0]
    # Held on the cut of the mirror if either was: the point merged stays there.
    held = max(first.mirror_axis, second.mirror_axis)
    sessions = Loops(context, owner)
    if k == j and segment:
        # Both ends of one loop: a segment from the last to the first.
        loop, session = project.items[k], sessions[k]
        if session is None or len(session.curve) < 3:
            raise Refused("A loop of three points or more can be closed")
        curve = list(session.curve)
        for index in (0, len(curve) - 1):
            curve = bezier.typed(curve, True, index, "AUTOMATIC")
        line, torn = session.lay(curve, True)
        if torn or len(line) < 2:
            raise Refused("The loop cannot be closed there")
        loops.set_curve(loop, curve, line, True, list(range(len(curve))))
        return "Closed the loop"
    if k == j:
        # Both ends of one loop: it closes, its last point going into its first.
        loop = project.items[k]
        session = sessions[k]
        last = len(session.curve) - 1
        gone = {loop.controls[last].id: (loop.controls[last].pin_kind, loop.controls[last].pin_target)}
        curve = list(session.curve[:-1])
        curve[0] = (curve[0][0], session.curve[last][1], curve[0][2], curve[0][3])
        loops.put(loop, "closed", True)
        session.closed = len(curve) > 2
        curve = bezier.moved(curve, session.closed, 0, place, session.surface)
        if len(curve) < 3:
            loops.put(loop, "closed", False)
            raise Refused("A loop of three points or more can be closed")
        line, torn = session.lay(curve, True)
        if torn or len(line) < 2:
            loops.put(loop, "closed", False)
            raise Refused("The loop cannot be closed there")
        # Each point left keeps its id and pin, the first too though it moved.
        loops.set_curve(loop, curve, line, True, list(range(len(curve))))
        loop.controls[0].mirror_axis = held
        mend(project, list(gone), gone)
        return "Closed the loop: its two ends merged"
    # Two loops: the first's end last, the second's end first, as one.
    one, other = sessions[k], sessions[j]
    if one is None or other is None:
        raise Refused("A loop without a curve cannot be merged: edit it once")
    head = list(one.curve) if n == len(one.curve) - 1 else reversed_curve(one.curve)
    tail = list(other.curve) if m == 0 else reversed_curve(other.curve)
    keep_head = list(range(len(one.curve))) if n == len(one.curve) - 1 else list(reversed(range(len(one.curve))))
    tail_controls = [project.items[j].controls[i] for i in (range(len(tail)) if m == 0 else reversed(range(len(tail))))]
    carried = [(control.id, control.pin_kind, control.pin_target) for control in tail_controls]
    tail_axes = [control.mirror_axis for control in tail_controls]
    if segment:
        curve = head + tail
        for index in (len(head) - 1, len(head)):
            curve = bezier.typed(curve, False, index, "AUTOMATIC")
    else:
        merged = (place, head[-1][1], tail[0][2], head[-1][3] or tail[0][3])
        curve = head[:-1] + [merged] + tail[1:]
    line, torn = one.lay(curve, False)
    if torn or len(line) < 2:
        raise Refused("The loops cannot be laid joined there")
    loops.set_curve(project.items[k], curve, line, False, keep_head + [None] * (len(curve) - len(head)))
    if not segment:
        project.items[k].controls[len(head) - 1].mirror_axis = held
    moved = carried if segment else carried[1:]
    axes = tail_axes if segment else tail_axes[1:]
    for control, (one_id, kind, target), axis in zip(list(project.items[k].controls)[len(head):], moved, axes):
        control.id, control.pin_kind, control.pin_target, control.mirror_axis = one_id, kind, target, axis
    gone = {} if segment else {carried[0][0]: carried[0][1:]}
    # The second loop goes; its points are the first's now.
    for control in project.items[j].controls:
        control.id = 0
        unpin(control)
    project.items.remove(j)
    if project.active >= len(project.items):
        loops.put(project, "active", len(project.items) - 1)
    if gone:
        mend(project, list(gone), gone)
    return "Joined the two ends: the loops are one" if segment else "Merged the two ends: the loops are one"


def reversed_curve(curve):
    """The curve run the other way: its points backwards, each one's handles
    swapped."""
    return [(point, right, left, corner) for point, left, right, corner in reversed(curve)]


def move_points(context, owner, places):
    """Control points moved, {(loop, index): place}, each loop laid again
    once; whether all could be."""
    sessions = Loops(context, owner)
    done = True
    for k in sorted({k for k, _ in places}):
        session = sessions[k]
        if session is None:
            return False
        curve = session.curve
        for (j, n), place in places.items():
            if j == k:
                curve = bezier.moved(curve, session.closed, n, place, session.surface)
        done &= sessions.take(k, curve)
    return done


def unpin_chosen(owner, chosen):
    """The pins of the points `chosen` taken away, their pins on the cut of
    the mirror too: how many points were pinned."""
    project = owner.data.openclare_loops
    found = by_id(project)
    count = 0
    for k, points in chosen.items():
        for n in points:
            control = project.items[k].controls[n]
            was = control.pin_kind == X or control.mirror_axis
            if control.pin_kind == X:
                untie(found, control.id)
            control.mirror_axis = 0
            count += bool(was)
    return count
