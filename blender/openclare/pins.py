"""Pins: control points of loops held on each other (GP3.1, docs/GP3_1.md,
docs/DRAW_ON_MESH.md section 3 bis).

A pin is kept on the control point it holds, by the ids of the points it
names (`OpenclareLoopControl.id`), never by a position:

- **T**: the point rests on another loop, on the segment that starts at the
  control point `pin_target`, `pin_along` of the way along its line (0 to 1,
  by length, `engine.Surface.at` and `along`). When that loop moves, the point
  follows; when the point is dragged, it slides along the loop.
- **X**: two or more points, of one loop or several, are one place. Each
  names the next round a cycle (A to B to A for two). Dragging one drags the
  others.

One action makes them from what is chosen (`pin_chosen`): two points make an
X, one point and a whole loop a T, two whole loops an X at each of their
crossings, a control point put in each loop there.

The pins are imposed again after every write of a loop by a tool
(`edit.Session.take` calls `impose` with the loop written), and after the
loops followed a change of the shape or were anchored again (`anchor`): a
point is moved only through its loop's curve, laid on the surface again.
"""

import math

from . import bezier, loops

NONE, T, X = 0, 1, 2
# How many times the pins are imposed in a row, each loop moved telling the
# pins on it; a cycle of T pins settles in a few.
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
    control.pin_kind, control.pin_target, control.pin_along = NONE, 0, 0.0


def tidy(project, found=None):
    """Pins that name a point no longer there taken away: what `mend` could
    not keep."""
    found = by_id(project) if found is None else found
    for _, _, control in found.values():
        if control.pin_kind == NONE:
            continue
        target = found.get(control.pin_target)
        if target is None or control.pin_target == control.id:
            unpin(control)
        elif control.pin_kind == X and target[2].pin_kind != X:
            unpin(control)
    return found


def mend(project, order, gone):
    """The pins kept consistent when the control points `gone` (ids, of a
    loop whose points were `order`, ids in order) go: a cycle of X goes round
    them; a T that rested on a segment starting at one rests on the segment
    before, and finds its place on it again; a T pin of a point gone goes with
    it. `gone` maps each id to its (kind, target) before it went."""
    found = by_id(project)
    kept = [one for one in order if one not in gone]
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
        elif control.pin_kind == T and control.pin_target in gone:
            at = order.index(control.pin_target)
            before = [one for one in order[:at] if one in kept]
            if before or kept:
                control.pin_target = before[-1] if before else kept[0]
                control.pin_along = -1.0  # found again by `along`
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
    written: the points pinned on them follow; a point of them pinned T
    slides on the loop it rests on. `settle`: every pin put right, as after
    the shape changed. Returns the loops it moved."""
    if IMPOSING[0]:
        return set()
    project = owner.data.openclare_loops
    if not any_pin(project):
        return set()
    IMPOSING[0] = True
    try:
        return _impose(context, owner, project, set(moved), hurried, settle)
    finally:
        IMPOSING[0] = False


def remember(owner, found=None):
    """Where the control points of `owner` are now, for the next `impose`."""
    found = by_id(owner.data.openclare_loops) if found is None else found
    LAST[owner.data.as_pointer()] = {one: tuple(control.co) for one, (_, _, control) in found.items()}


def _impose(context, owner, project, changed, hurried, settle):
    from . import draw

    sessions = Loops(context, owner, hurried)
    paper = draw.paper_of(context, owner)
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
            place = tuple(source[2].co)
            for _, (k, n, control) in members:
                if (k, n) != source[:2] and math.dist(control.co, place) > still:
                    places.setdefault(k, {})[n] = place
        for one in [one for one in found if found[one][2].pin_kind == T]:
            k, n, control = found[one]
            target = found[control.pin_target]
            curve, closed = curve_now(project, target[0])
            if target[0] == k and target[1] in (n, (n - 1) % len(curve)):
                unpin(control)  # resting on a segment of its own: no more a pin
                continue
            if control.pin_along < 0.0 or moved(one, control) > still:
                # The point dragged, or the segment lost: it slides on the loop.
                along = paper.along(curve, closed, tuple(control.co), step)
                if along is None:
                    continue
                control.pin_target = project.items[target[0]].controls[along[0]].id
                control.pin_along = along[1]
                segment, s = along
            elif target[0] in changed or settle or k in changed:
                segment, s = target[1], control.pin_along
            else:
                continue
            place = paper.at(curve, closed, segment, s, step)
            if place is not None and math.dist(control.co, place) > still:
                places.setdefault(k, {})[n] = place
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
    for start in range(0, len(a0), 256):
        p, u = a0[start:start + 256, None, :], d1[start:start + 256, None, :]
        r = p - b0[None, :, :]
        aa, bb = (u * u).sum(-1), (d2 * d2).sum(-1)[None, :]
        ab, ar, br = (u * d2[None]).sum(-1), (u * r).sum(-1), (d2[None] * r).sum(-1)
        det = aa * bb - ab * ab
        with numpy.errstate(divide="ignore", invalid="ignore"):
            s = (ab * br - bb * ar) / det
            t = (aa * br - ab * ar) / det
        ok = (det > 1e-12 * aa * bb) & (s >= 0.0) & (s <= 1.0) & (t >= 0.0) & (t <= 1.0)
        on_a = p + s[..., None] * u
        on_b = b0[None] + t[..., None] * d2[None]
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


class Refused(Exception):
    """Why the points chosen cannot be pinned."""


def pin_chosen(context, owner, chosen):
    """The pin the points `chosen` ({loop: indices}) ask for, made: two
    points an X, a point and a whole loop a T, two whole loops an X at each
    crossing. Returns what was done, in words; raises Refused."""
    project = owner.data.openclare_loops
    items = project.items
    loops.give_ids(project)
    whole = sorted(k for k, points in chosen.items() if len(points) == len(items[k].controls) and len(points) >= 2)
    points = sorted((k, n) for k, found in chosen.items() if k not in whole for n in found)
    for k in chosen:
        if not len(items[k].controls):
            raise Refused("A loop without a curve cannot be pinned: edit it once")
    if len(whole) == 2 and not points:
        return pin_crossings(context, owner, *whole)
    if len(whole) == 1 and len(points) == 1:
        return pin_on(context, owner, points[0], whole[0])
    if not whole and len(points) == 2:
        return pin_points(context, owner, *points)
    if len(whole) == 1 and not points and len(items[whole[0]].controls) == 2:
        return pin_points(context, owner, (whole[0], 0), (whole[0], 1))
    raise Refused("Pin takes two points, a point and a loop, or two loops")


def pin_inside(context, owner, points, lines, keep):
    """The pin a lasso asks for: `points` the control points inside it
    ({loop: indices}), `lines` the other loops whose line runs through it,
    `keep` whether a place is inside it. Two points an X; a point and a
    line a T; two lines an X at their crossings inside the lasso; else as
    `pin_chosen`."""
    count = sum(len(found) for found in points.values())
    if count == 2 and not lines:
        a, b = sorted((k, n) for k, found in points.items() for n in found)
        return pin_points(context, owner, a, b)
    if count == 1 and len(lines) == 1:
        (k, found), = points.items()
        return pin_on(context, owner, (k, next(iter(found))), lines[0])
    if count == 0 and len(lines) == 2:
        return pin_crossings(context, owner, *sorted(lines), keep=keep)
    if not count and not lines:
        raise Refused("Nothing inside the lasso to pin")
    return pin_chosen(context, owner, points)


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


def pin_points(context, owner, a, b):
    """Two control points made one place, the middle of them: an X."""
    project = owner.data.openclare_loops
    first, second = (project.items[k].controls[n] for k, n in (a, b))
    if T in (first.pin_kind, second.pin_kind):
        raise Refused("A point pinned on a loop cannot also be pinned on a point: unpin it first (Alt+P)")
    found = by_id(project)
    if second.id in group_of(found, first.id):
        raise Refused("These points are pinned together already")
    from . import draw

    surface = draw.surface_of(draw.surface_tree(context, owner))
    place = surface(bezier.scale(bezier.add(tuple(first.co), tuple(second.co)), 0.5))[0]
    remember(owner)
    IMPOSING[0] = True
    try:
        if not move_points(context, owner, {a: place, b: place}):
            raise Refused("The loops cannot be laid with these points together")
    finally:
        IMPOSING[0] = False
    found = by_id(project)
    first, second = (project.items[k].controls[n] for k, n in (a, b))
    tie(found, first.id, second.id)
    # The others of their cycles, if any, go with them.
    impose(context, owner, {a[0], b[0]})
    return "Pinned the two points together (X)"


def pin_on(context, owner, point, other):
    """A control point put on the loop `other`, where it is nearest, and
    pinned there: a T."""
    from . import draw

    project = owner.data.openclare_loops
    k, n = point
    control = project.items[k].controls[n]
    if control.pin_kind == X:
        raise Refused("A point pinned on a point cannot also be pinned on a loop: unpin it first (Alt+P)")
    curve, closed = curve_now(project, other)
    paper, step = draw.paper_of(context, owner), draw.step_of(owner)
    along = paper.along(curve, closed, tuple(control.co), step)
    place = paper.at(curve, closed, *along, step) if along is not None else None
    if place is None:
        raise Refused("The point cannot be put on that loop")
    IMPOSING[0] = True
    try:
        if not move_points(context, owner, {point: place}):
            raise Refused("The loop cannot be laid with its point there")
    finally:
        IMPOSING[0] = False
    control = project.items[k].controls[n]
    control.pin_kind, control.pin_target, control.pin_along = T, project.items[other].controls[along[0]].id, along[1]
    remember(owner)
    return "Pinned the point on the loop (T): it slides along it"


def pin_crossings(context, owner, a, b, keep=None):
    """A control point put in each of the loops `a` and `b` where they
    cross, and each pair pinned: an X at each crossing, or at those `keep`
    (a place) says yes to."""
    from . import draw

    project = owner.data.openclare_loops
    step = draw.step_of(owner)
    near = 0.5 * step
    lines = [(loops.points_of(project.items[k]), project.items[k].closed and len(project.items[k].points) > 2)
             for k in (a, b)]
    places = crossings(lines[0][0], lines[0][1], lines[1][0], lines[1][1], near)
    if keep is not None:
        places = [place for place in places if keep(place)]
    if not places:
        raise Refused("These loops do not cross")
    sessions = Loops(context, owner)
    IMPOSING[0] = True
    try:
        for k in (a, b):
            session = sessions[k]
            if session is None:
                raise Refused("A loop without a curve cannot be pinned: edit it once")
            curve = session.curve
            for place in places:
                session.curve = curve = point_at(session, place, near)
            for place in places:
                curve = bezier.moved(curve, session.closed, nearest_control(curve, place), place, session.surface)
            if not sessions.take(k, curve):
                raise Refused("The loops cannot be laid with points at their crossings")
    finally:
        IMPOSING[0] = False
    found = by_id(project)
    tied = 0
    for place in places:
        ends = [project.items[k].controls[nearest_control(loops.curve_of(project.items[k]), place)] for k in (a, b)]
        if T in (ends[0].pin_kind, ends[1].pin_kind):
            continue
        tie(found, ends[0].id, ends[1].id)
        tied += 1
    remember(owner)
    return f"Pinned {tied} crossing{'s' if tied != 1 else ''} of the two loops (X)"


def unpin_chosen(owner, chosen):
    """The pins of the points `chosen` taken away: how many."""
    project = owner.data.openclare_loops
    found = by_id(project)
    count = 0
    for k, points in chosen.items():
        for n in points:
            control = project.items[k].controls[n]
            if control.pin_kind == X:
                untie(found, control.id)
                count += 1
            elif control.pin_kind == T:
                unpin(control)
                count += 1
    return count
