"""Pins: control points of loops held on each other (docs/MESH_OVERLAY.md,
PIN-01 to PIN-12).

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
(`edit_session.Session.take` calls `impose` with the loop written), and after the
loops followed a change of the shape or were anchored again (`anchor`): a
point is moved only through its loop's curve, laid on the surface again.

Here are the gestures that make and undo pins. Below them: the ids and
cycles of the pins (`pin_cycles`), where two lines cross (`line_crossings`),
and the imposing of the pins after a write (`edit_session.impose`).
"""

import math
from dataclasses import dataclass

import numpy

from ..base import bezier, line_crossings, mesh_surface
from . import edit_session, loops, mirror, pin_cycles, rollback


def point_at(session, place, near):
    """The curve of `session` with a control point at `place` of its line,
    put there if none is nearer than `near`; and that curve."""
    return bezier.with_point(session.curve, session.closed, place, near, session.surface)


# The most pairs of runs of segments looked at for the soft pins of a mesh
# (`line_crossings.Looks`): the soft pins past it are not shown.
MOST_LOOKS = 20_000
# The soft pins of each mesh, and what they were found from.
SOFT = {}


def soft_pins(owner):
    """The soft pins of `owner`: the places where two visible loops cross
    and no hard pin holds them, found again whenever the loops are written,
    and gone when the loops no longer cross. A lasso round one makes it a
    hard pin (`pin_inside`). Hard pins are those made by the artist and kept
    in the file."""
    mesh = owner.data
    if loops.hidden_said(mesh):
        return []
    items = loops.layer(mesh).items
    near = 0.5 * mesh_surface.step_of(owner)
    hard = [tuple(control.co) for loop in items for control in loop.controls if control.pin_kind]
    held = numpy.array(hard, numpy.float64).reshape(-1, 3)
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
    looks = line_crossings.Looks(MOST_LOOKS)
    drawn = [k for k, line in enumerate(lines) if line is not None]
    lows = numpy.array([lines[k][0].min(axis=0) for k in drawn], numpy.float64).reshape(-1, 3) - near
    highs = numpy.array([lines[k][0].max(axis=0) for k in drawn], numpy.float64).reshape(-1, 3) + near
    for n, a in enumerate(drawn):
        # Only the lines whose boxes meet that of `a` can cross it.
        met = ((lows[n + 1:] <= highs[n]) & (lows[n] <= highs[n + 1:])).all(axis=1)
        for b in (drawn[n + 1 + k] for k in numpy.nonzero(met)[0]):
            if not looks.taken(1):
                break
            pair = (keys[a], keys[b], near)
            places = pairs_before.get(pair)
            if places is None:
                places = line_crossings.crossings(lines[a][0], lines[a][1], lines[b][0], lines[b][1], near, looks)
            pairs[pair] = places
            for place in places:
                if not len(held) or numpy.linalg.norm(held - place, axis=1).min() > 4.0 * near:
                    found.append(place)
    SOFT[mesh.as_pointer()] = (key, pairs, found)
    return found


class Refused(Exception):
    """Why a gesture does nothing."""


TWO_OF_ONE = "Two points of one curve are never pinned together"


def refuse_hidden(owner):
    """Refused when the overlay to draw in is hidden (docs/MESH_OVERLAY.md
    CAL-11): the curve would be made unseen."""
    said = loops.hidden_said(owner.data)
    if said:
        raise Refused(said)


def settled_points(context, owner, taken):
    """The points `taken` ((loop, index)) where they are once their loops that
    cross the cut of the mirror have been cut there (`edit_session.settled_sides`);
    raises Refused if one went with the side not kept."""
    loops.give_ids(loops.layer(owner.data))
    items = loops.layer(owner.data).items
    if not any(mirror.crossed_side(owner, items[k]) for k in {k for k, _ in taken}):
        return list(taken)
    ids = [items[k].controls[n].id for k, n in taken]
    found = {}
    for k, n in taken:
        found.setdefault(k, set()).add(n)
    edit_session.settled_sides(context, owner, found)
    there = pin_cycles.by_id(loops.layer(owner.data))
    if any(one not in there for one in ids):
        raise Refused("That point was across the mirror from most of its curve, which was cut there")
    return [there[one][:2] for one in ids]


@rollback.whole
def pin_inside(context, owner, points, lines, keep, met=None):
    """What a lasso takes, pinned: `points` the control points inside it
    ({loop: indices}), `lines` the other loops whose line runs through it,
    `keep` whether a place is inside it. Two ends of lines are merged, not
    pinned (`merge_ends`). Otherwise every point taken and a point put on
    each line taken are pinned together, at the middle of the points, or
    with no point where the first two lines cross in the lasso. Two points
    of one loop are never pinned together. Returns what was done, in words;
    raises Refused."""
    taken = one_per_loop(owner, sorted((k, n) for k, found in points.items() for n in found), lines)
    lines = [k for k in lines if k not in {j for j, _ in taken}]
    if len(taken) + len(lines) < 2:
        raise Refused("A pin takes two points or more, of different curves: points, or curves crossing")
    if taken:
        place = tuple(sum(loops.layer(owner.data).items[k].controls[n].co[i] for k, n in taken) / len(taken)
                      for i in range(3))
        place = mesh_surface.surface_of(mesh_surface.surface_tree(context, owner))(place)[0]
    else:
        place = crossing_of(context, owner, lines[0], lines[1], keep)
    return pin_together(context, owner, taken, lines, place, met)


def one_per_loop(owner, taken, lines):
    """The points of a lasso that can be pinned together (docs/MESH_OVERLAY.md CON-09,
    CON-18): of several points of one loop, the one nearest the middle of
    all, the others left out; the two ends of one loop, alone of it, kept
    (they close it)."""
    if not taken:
        return taken
    project = loops.layer(owner.data)
    middle = tuple(sum(project.items[k].controls[n].co[i] for k, n in taken) / len(taken) for i in range(3))
    kept = []
    for k in sorted({k for k, _ in taken}):
        mine = [n for j, n in taken if j == k]
        if len(mine) == 2 and k not in lines and all(is_end(owner, k, n) for n in mine):
            kept += [(k, n) for n in mine]
        else:
            kept.append((k, min(mine, key=lambda n: math.dist(project.items[k].controls[n].co, middle))))
    return kept


@rollback.whole
def pin_dropped(context, owner, point, target, place, met=None):
    """A control point dropped (drag and drop, the end of a Draw stroke): on
    another point ("POINT", loop, index), brought to it; on a loop ("LINE",
    loop), brought to a point put on it where it was dropped; then the
    connection rule."""
    k, n = point = settled_points(context, owner, [point])[0]
    project = loops.layer(owner.data)
    if target[0] == "MIRROR":
        # On the cut of the mirror: put there, held there (MIR-17).
        hold_points(context, owner, {k: {n}})
        if met is not None:
            met.add(project.items[k].controls[n].id)
        return "Pinned the point on the mirror"
    if target[0] == "POINT":
        j, m = target[1:]
        return pin_together(context, owner, [point, (j, m)], [], tuple(project.items[j].controls[m].co), met)
    if place is None:
        place = tuple(project.items[k].controls[n].co)
    return pin_together(context, owner, [point], [target[1]], on_loop(context, owner, target[1], place), met)


def on_loop(context, owner, k, place):
    """The place of the line of loop `k` nearest `place`."""
    curve, closed = edit_session.curve_now(loops.layer(owner.data), k)
    paper, step = mesh_surface.paper_of(context, owner), mesh_surface.step_of(owner)
    along = paper.along(curve, closed, tuple(place), step)
    on = paper.at(curve, closed, *along, step) if along is not None else None
    if on is None:
        raise Refused("No point can be put on that curve")
    return on


def is_end(owner, k, n):
    loop = loops.layer(owner.data).items[k]
    return not loop.closed and n in (0, len(loop.controls) - 1)


def crossing_of(context, owner, a, b, keep=None):
    """Where the loops `a` and `b` cross (in the lasso, `keep`); raises
    Refused if they do not."""
    project = loops.layer(owner.data)
    lines = [(loops.points_of(project.items[k]), project.items[k].closed and len(project.items[k].points) > 2)
             for k in (a, b)]
    places = line_crossings.crossings(lines[0][0], lines[0][1], lines[1][0], lines[1][1], 0.5 * mesh_surface.step_of(owner))
    places = [place for place in places if keep is None or keep(place)]
    if not places:
        raise Refused("These curves do not cross there")
    return places[0]


@rollback.whole
def pin_together(context, owner, taken, lines, place, met=None):
    """The one meeting of points (docs/MESH_OVERLAY.md CON-06, the connection rule): the
    control points `taken` ((loop, index)) and a control point put on each
    loop of `lines` at `place`, all brought to `place`, then connected two by
    two by `connect`. Every gesture that brings points together comes here.
    Returns what was done, in words; `met`, if given, gets the ids of the
    points brought together."""
    project = loops.layer(owner.data)
    if len(taken) + len(lines) < 2:
        raise Refused("A pin takes two points or more, of different curves")
    for k in {k for k, _ in taken} | set(lines):
        mine = [n for j, n in taken if j == k]
        if len(mine) + (k in lines) > 1 and not (len(mine) == 2 and k not in lines and all(is_end(owner, k, n) for n in mine)):
            raise Refused(TWO_OF_ONE)
    if doubled(context, owner, taken, lines, place):
        raise Refused(TWO_OF_ONE + ": the pins of these points hold two of one")
    taken = settled_points(context, owner, taken)
    # A pin with a point held on the cut of the mirror is held there (MIR-12).
    place = mirror.held_place(context, owner, [project.items[k].controls[n] for k, n in taken], place)
    sessions = edit_session.Loops(context, owner)
    edit_session.remember(owner)
    with edit_session.quiet():
        ends = list(taken) + [(k, put_on(context, owner, k, place, sessions)) for k in lines]
        # Only the points not there yet are moved: a point already there
        # stays exactly as it was.
        away = {(k, n): tuple(place) for k, n in ends if not same_place(project.items[k].controls[n].co, place)}
        if away and not move_points(context, owner, away):
            raise Refused("The curves cannot be laid with these points together")
    ids = [project.items[k].controls[n].id for k, n in ends]
    if met is not None:
        met.update(ids)
    said = resolve(context, owner, ids)
    added = f", {len(lines)} point{'s' if len(lines) != 1 else ''} put on the curves" if lines else ""
    return said + added


def doubled(context, owner, taken, lines, place):
    """Whether the points `taken` and those the loops `lines` get at `place`,
    connected as `resolve` does, would leave two points of one curve in a pin:
    their pins become one (docs/MESH_OVERLAY.md PIN-10), which is then refused
    (CON-05), before anything moved. The curves that fuse count as one, and a
    pin that holds two points of it goes (PIN-12)."""
    project = loops.layer(owner.data)
    found = pin_cycles.by_id(project)
    near = 0.5 * mesh_surface.step_of(owner)
    # The curve each loop is part of once the ends are fused.
    curve_of = {k: k for k in range(len(project.items))}
    met = [(k, n) for k, n in taken]
    for k in lines:
        curve, on = edit_session.curve_now(project, k)[0], on_loop(context, owner, k, place)
        # The point there already, if one is that near, or one put on it.
        n = bezier.nearest_control(curve, on) if curve else None
        met.append((k, n if n is not None and math.dist(curve[n][0], on) <= near else None))

    def is_an_end(point):
        return point[1] is not None and is_end(owner, *point)

    def others(point):
        """The loops of the other points of the pin of `point`."""
        control = project.items[point[0]].controls[point[1]] if point[1] is not None else None
        if control is None or not control.pin_kind or control.id not in found:
            return []
        return [found[one][0] for one in pin_cycles.group_of(found, control.id) if one != control.id]

    # The two ends of one loop: one point.
    left = []
    for point in met:
        if not (is_an_end(point) and any(is_an_end(other) and other[0] == point[0] for other in left)):
            left.append(point)
    # The ends left, fused two by two, but across the cut of the mirror.
    closing = {k for k, _ in met if sum(is_an_end(other) and other[0] == k for other in met) == 2}
    ends = [point for point in left if is_an_end(point) and point[0] not in closing]
    while len(ends) >= 2:
        one, other = ends[:2]
        if across_cut(owner, one, other):
            ends.remove(other)
            continue
        fused = curve_of[one[0]], curve_of[other[0]]
        curve_of = {k: fused[0] if at == fused[1] else at for k, at in curve_of.items()}
        left.remove(other)
        # Fused, inside the curve: an end no more.
        ends = ends[2:]
    if len(left) < 2:
        return False
    held = []
    for point in left:
        mine = [curve_of[k] for k in [point[0]] + others(point)]
        held += mine if len(set(mine)) == len(mine) else mine[:1]
    return len(set(held)) < len(held)


def drop_doubled(owner):
    """The pins that hold two points of one curve, left by a fusion, taken
    away (docs/MESH_OVERLAY.md PIN-12): the words of it, or None."""
    found = pin_cycles.by_id(loops.layer(owner.data))
    gone = [group for group in pin_cycles.groups(found) if len({found[one][0] for one in group}) < len(group)]
    for group in gone:
        for one in group:
            pin_cycles.unpin(found[one][2])
    if not gone:
        return None
    return f"{len(gone)} pin{'s' if len(gone) != 1 else ''} removed: a pin never holds two points of one curve"


def resolve(context, owner, ids):
    """Points of the ids `ids`, at one place, connected in the one order of
    docs/MESH_OVERLAY.md CON-08, whatever their order: the two ends of one loop close it;
    the ends left, of different loops, fuse two by two; what is left (the
    points fused, inner points, an end alone) is pinned as one pin. Returns
    the words of each step."""
    project = loops.layer(owner.data)

    def place_of(one):
        k, n, _ = pin_cycles.by_id(project)[one]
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
    """The connection rule (docs/MESH_OVERLAY.md CON-01 to CON-05): what the control points `a` and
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
    cross the cut (docs/MESH_OVERLAY.md MIR-25), so they are pinned there instead."""
    items = loops.layer(owner.data).items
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
    project = loops.layer(owner.data)
    found = pin_cycles.by_id(project)
    (k, n, first), (j, m, second) = found[a], found[b]
    together = same_place(first.co, second.co)
    kind = connection(owner, (k, n), (j, m))
    if kind == "refuse":
        raise Refused(TWO_OF_ONE)
    if kind in ("close", "fuse"):
        said = merge_ends(context, owner, (k, n), (j, m), segment=not together)
        dropped = drop_doubled(owner)
        if dropped:
            said += "; " + dropped
        kept = pin_cycles.by_id(project)
        return (a if a in kept else b), said
    if not together:
        if not is_end(owner, k, n) and is_end(owner, j, m):
            a, b, (k, n), (j, m), second = b, a, (j, m), (k, n), first
        if is_end(owner, k, n) and k in {found[one][0] for one in pin_cycles.group_of(found, b)}:
            # The curve of A would go on to a pin that holds it already.
            raise Refused(TWO_OF_ONE)
        loop, index = extrude(context, owner, k, n, tuple(second.co))
        a = project.items[loop].controls[index].id
    found = pin_cycles.by_id(project)
    pin_cycles.tie(found, a, b)
    edit_session.remember(owner)
    edit_session.impose(context, owner, {found[a][0], found[b][0]})
    return a, "Pinned the points together"


def extended(curve, end, place):
    """The curve with a control point at `place` after its end `end` (0 or
    the last), the handles of both ends made smooth again."""
    point = (tuple(place), tuple(place), tuple(place), False)
    curve = [point] + list(curve) if end == 0 else list(curve) + [point]
    new = 0 if end == 0 else len(curve) - 1
    return aimed(curve, new), new


def aimed(curve, end):
    """The open curve with the handles of its end `end` and of the point next
    to it made smooth again, along the way between them."""
    for index in (1, 0) if end == 0 else (end - 1, end):
        curve = bezier.typed(curve, False, index, "AUTOMATIC")
    return curve


def led(curve, end, place, surface):
    """The open curve with its end `end`, just extruded (E), taken to
    `place`, the handles aimed there as if it had been extruded to it
    (Ctrl+click): kept as they were, the one of the point it was extruded
    from would go on pointing where the new point first was, on a hard edge
    on the face across it, and the line would come back round the mesh."""
    return aimed(bezier.moved(curve, False, end, place, surface), end)


def session_of(context, owner, k, sessions=None):
    session = (sessions or edit_session.Loops(context, owner))[k]
    if session is None:
        raise Refused("A curve without control points cannot be edited so: edit it once")
    return session


def put_on(context, owner, k, place, sessions=None):
    """A control point put on loop `k` where its line passes nearest
    `place` (one already that near is taken): its index. Alt+click, and each
    loop a pin takes."""
    session = session_of(context, owner, k, sessions)
    on = on_loop(context, owner, k, place)
    with edit_session.quiet():
        if not session.take(point_at(session, on, 0.5 * mesh_surface.step_of(owner))):
            raise Refused("The curve cannot be laid with a point there")
    return bezier.nearest_control(session.curve, on)


@rollback.whole
def extrude(context, owner, k, n, place=None):
    """The one extrusion (docs/MESH_OVERLAY.md EXT-01 to EXT-07): a new point joined to
    control point `n` of loop `k`, at `place` or a little out: from an end
    the loop goes on; from inside a loop, a new loop from the point, pinned
    to it. Ctrl+click, E and F. Returns (loop, index) of the new point."""
    if place is not None and mirror.on_image(owner, tuple(place)):
        # On the side of the mirror's images: nothing is drawn there (MIR-04).
        raise Refused(mirror.refusal(owner))
    refuse_hidden(owner)
    k, n = settled_points(context, owner, [(k, n)])[0]
    session = session_of(context, owner, k)
    loop = loops.layer(owner.data).items[k]
    if (place is not None and is_end(owner, k, n) and mirror.on_cut(owner, tuple(loop.controls[n].co))
            and mirror.across_from(owner, [tuple(control.co) for control in loop.controls], place)):
        # From an end on the cut of the mirror to its other side: a new loop
        # from the point, which may go either side (docs/MESH_OVERLAY.md MIR-23),
        # rather than the loop going on and stopping on the cut.
        return branch(context, owner, k, n, session, place), 1
    if is_end(owner, k, n):
        if place is None:
            point, left, right, _ = session.curve[n]
            away = bezier.sub(left, point) if n == 0 else bezier.sub(right, point)
            out = bezier.scale(away, 0.5) if bezier.norm(away) > 1e-12 else (session.step, 0.0, 0.0)
            place = session.surface(bezier.add(point, out))[0]
        curve, new = extended(session.curve, n, place)
        with edit_session.quiet():
            if not session.take(curve):
                raise Refused("The curve cannot be laid there: it stays where it was")
        return k, new
    return branch(context, owner, k, n, session, place), 1


def branch(context, owner, k, n, session, to=None):
    """A new open loop from control point `n` of loop `k` to `to`, or a
    little out across it, its first point pinned to that one: the index of
    the new loop."""
    project = loops.layer(owner.data)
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
    curve = aimed([(tuple(point),) * 3 + (False,), (tuple(place),) * 3 + (False,)], 1)
    with edit_session.quiet():
        fresh = edit_session.Loops(context, owner)[new]
        if fresh is None or not fresh.take(curve):
            project.items.remove(new)
            raise Refused("A curve cannot be laid from there")
    connect(context, owner, project.items[k].controls[n].id, project.items[new].controls[0].id)
    return new


def drawn_pins(owner, points, closed, reach, skip=None):
    """Where a stroke under way, `points` (n by 3, in the space of the
    object), would connect once let go (`pin_drawn`): its crossings with
    the other visible loops, and each end within `reach` of one, each with
    the word of the connection rule ("Pin", or "Fuse" for an end on an end).
    [(place, word)], for the Draw mode to light before the release
    (docs/MESH_OVERLAY.md AFF-08)."""
    points = numpy.asarray(points, numpy.float64).reshape(-1, 3)
    if len(points) < 2:
        return []
    near = 0.5 * mesh_surface.step_of(owner)
    found = []
    ends = [] if closed else [points[0], points[-1]]
    for j, loop in enumerate(loops.layer(owner.data).items):
        if j == skip or not loops.visible(loop) or len(loop.points) < 2:
            continue
        line = loops.points_of(loop).astype(numpy.float64)
        found += [(place, "Pin") for place in line_crossings.crossings(points, closed, line, loop.closed and len(line) > 2, near)]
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


@dataclass
class Snap:
    """Where an end of a loop just drawn lands: `target`, ("POINT", loop,
    index) for a control point or ("LINE", loop) for a line, `gap` away."""

    gap: float
    target: tuple


def nearest_snap(context, owner, k, end, reach):
    """The control point or line of a visible loop other than `k` nearest
    `end`, within `reach`: a `Snap`, or None. A line wins over a point only
    if it is nearer."""
    best = None
    for j, loop in enumerate(loops.layer(owner.data).items):
        if j == k or not loops.visible(loop) or len(loop.controls) < 2:
            continue
        controls = [tuple(control.co) for control in loop.controls]
        m = min(range(len(controls)), key=lambda m: math.dist(controls[m], end))
        if math.dist(controls[m], end) <= reach and (best is None or math.dist(controls[m], end) < best.gap):
            best = Snap(math.dist(controls[m], end), ("POINT", j, m))
        try:
            on = on_loop(context, owner, j, end)
        except Refused:
            continue
        if math.dist(on, end) <= reach and (best is None or math.dist(on, end) < best.gap - 1e-9):
            best = Snap(math.dist(on, end), ("LINE", j))
    return best


def located(project, ids):
    """(loop, index) of the first of the control points `ids` still there,
    or None."""
    found = pin_cycles.by_id(project)
    return next((found[one][:2] for one in ids if one in found), None)


def pin_ends(context, owner, ends, reach):
    """The ends `ends` (ids) of a loop just drawn snapped onto the loop each
    stops within `reach` of and pinned there (`pin_dropped`). Returns the
    places pinned."""
    project = loops.layer(owner.data)
    items = project.items
    places = []
    for end_id in ends:
        where = located(project, [end_id])
        if where is None:
            continue
        k, n = where
        end = tuple(items[k].controls[n].co)
        snap = nearest_snap(context, owner, k, end, reach)
        if snap is None:
            continue
        try:
            target = snap.target
            place = (tuple(items[target[1]].controls[target[2]].co) if target[0] == "POINT"
                     else on_loop(context, owner, target[1], end))
            pin_dropped(context, owner, (k, n), target, place)
            places.append(place)
        except Refused:
            continue
    return places


def pin_crossings(context, owner, k, ends, reach):
    """A pin at each crossing of loop `k` with another visible loop, but
    within `reach` of the places `ends` already pinned. Returns how many."""
    items = loops.layer(owner.data).items
    near = 0.5 * mesh_surface.step_of(owner)
    places = list(ends)
    crossed = 0
    for j in range(len(items)):
        if j == k or not loops.visible(items[j]) or len(items[j].controls) < 2:
            continue
        lines = [(loops.points_of(items[i]), items[i].closed and len(items[i].points) > 2) for i in (k, j)]
        for place in line_crossings.crossings(lines[0][0], lines[0][1], lines[1][0], lines[1][1], near):
            if any(math.dist(place, other) <= reach for other in places):
                continue  # an end pinned there already
            try:
                pin_together(context, owner, [], [k, j], place)
                places.append(place)
                crossed += 1
            except Refused:
                continue
    return crossed


def pin_drawn(context, owner, k, reach):
    """Loop `k`, just drawn, pinned to the others: each end that stops
    within `reach` of another loop snapped onto it and pinned there (to its
    control point if one is that near), and a pin at each crossing with
    another loop. Returns what was done, in words, or None."""
    project = loops.layer(owner.data)
    items = project.items
    if not 0 <= k < len(items) or len(items[k].controls) < 2:
        return None
    # The stroke's points by their ids: a fuse moves its loop in the list.
    mine = [control.id for control in items[k].controls]
    ends = pin_ends(context, owner, [] if items[k].closed else [mine[0], mine[-1]], reach)
    where = located(project, mine)
    if where is None:
        return None
    pinned, crossed = len(ends), pin_crossings(context, owner, where[0], ends, reach)
    if not pinned and not crossed:
        return None
    return f"Pinned the curve drawn: {pinned} end{'s' if pinned != 1 else ''}, {crossed} crossing{'s' if crossed != 1 else ''}"


@rollback.whole
def alt_click(context, owner, k, place):
    """Alt+click on the line of loop `k` at `place` (docs/MESH_OVERLAY.md EDI-10): a
    point put there, whatever is chosen. Returns (the point put, the words)."""
    return (k, put_on(context, owner, k, place)), "Put a point on the curve"


@rollback.whole
def land(context, owner, point, reach, met=None):
    """A point just extruded (Ctrl+click, E) that lands within `reach` of a
    control point of another loop, or of the other end of its own: the two
    brought together and connected by the rule; else within `reach` of the
    line of another loop: pinned to a point put on it there (docs/MESH_OVERLAY.md PIN-03).
    Returns the words, or None if it landed on nothing; `met` as in
    `pin_together`."""
    project = loops.layer(owner.data)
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
        return pin_together(context, owner, [point, (j, m)], [], tuple(project.items[j].controls[m].co), met)
    line = line_near(context, owner, k, here, reach)
    if line is not None:
        return pin_together(context, owner, [point], [line[0]], line[1], met)
    # Near the cut of the mirror: put on it, held there (MIR-16).
    return land_on_mirror(context, owner, point, reach)


def line_near(context, owner, k, here, reach):
    """The loop other than `k` whose line passes nearest `here`, within
    `reach`, and the place on it: (loop, place), or None."""
    best = None
    for j, loop in enumerate(loops.layer(owner.data).items):
        if j == k or not loops.visible(loop) or len(loop.points) < 2:
            continue
        # The sampled line first, a step apart, to look closer only near it.
        if min(math.dist(here, tuple(at)) for at in loops.points_of(loop)) > reach + mesh_surface.step_of(owner):
            continue
        try:
            on = on_loop(context, owner, j, here)
        except Refused:
            continue
        gap = math.dist(here, tuple(on))
        if gap <= reach and (best is None or gap < best[0]):
            best = (gap, j, tuple(on))
    return None if best is None else best[1:]


@rollback.whole
def join(context, owner, a, b):
    """F on two points ((loop, index)): the connection rule, the points
    where they are. Returns what was done, in words; raises Refused."""
    a, b = settled_points(context, owner, [a, b])
    project = loops.layer(owner.data)
    ids = [project.items[k].controls[n].id for k, n in (a, b)]
    return connect(context, owner, *ids)[1]


def merge_ends(context, owner, a, b, segment=False):
    """Two ends of open loops made one point, at their middle, without a pin:
    the two loops joined into one, or one loop closed. `segment` (F, as in
    Blender): the ends kept, a segment made between them."""
    project = loops.layer(owner.data)
    (k, n), (j, m) = a, b
    surface = mesh_surface.surface_of(mesh_surface.surface_tree(context, owner))
    first, second = project.items[k].controls[n], project.items[j].controls[m]
    place = surface(bezier.scale(bezier.add(tuple(first.co), tuple(second.co)), 0.5))[0]
    # Held on the cut of the mirror if either was: the point merged stays there.
    held = max(first.mirror_axis, second.mirror_axis)
    sessions = edit_session.Loops(context, owner)
    if k == j and segment:
        return close_with_segment(project, k, sessions)
    if k == j:
        return close_merging(project, k, sessions, place, held)
    return join_loops(project, (k, n), (j, m), sessions, place, held, segment)


def close_with_segment(project, k, sessions):
    """Both ends of loop `k`: a segment from the last to the first."""
    loop, session = project.items[k], sessions[k]
    if session is None or len(session.curve) < 3:
        raise Refused("A curve of three points or more can be closed")
    curve = list(session.curve)
    for index in (0, len(curve) - 1):
        curve = bezier.typed(curve, True, index, "AUTOMATIC")
    line, torn = session.lay(curve, True)
    if torn or len(line) < 2:
        raise Refused("The curve cannot be closed there")
    loops.set_curve(loop, curve, line, True, list(range(len(curve))))
    return "Closed the curve"


def close_merging(project, k, sessions, place, held):
    """Both ends of loop `k`: it closes, its last point going into its
    first, moved to `place` and held on the cut of the mirror by `held`."""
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
        raise Refused("A curve of three points or more can be closed")
    line, torn = session.lay(curve, True)
    if torn or len(line) < 2:
        loops.put(loop, "closed", False)
        raise Refused("The curve cannot be closed there")
    # Each point left keeps its id and pin, the first too though it moved.
    loops.set_curve(loop, curve, line, True, list(range(len(curve))))
    loop.controls[0].mirror_axis = held
    pin_cycles.mend(project, list(gone), gone)
    return "Closed the curve: its two ends merged"


def join_loops(project, a, b, sessions, place, held, segment):
    """The end `a` of one loop and the end `b` of another made one loop:
    the first's end last, the second's end first, merged at `place` (held on
    the cut of the mirror by `held`) or, with `segment`, joined by a
    segment. The second loop goes; its points, ids and pins are the
    first's."""
    (k, n), (j, m) = a, b
    one, other = sessions[k], sessions[j]
    if one is None or other is None:
        raise Refused("A curve without control points cannot be merged: edit it once")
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
        raise Refused("The curves cannot be laid joined there")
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
        pin_cycles.unpin(control)
    project.items.remove(j)
    if project.active >= len(project.items):
        loops.put(project, "active", len(project.items) - 1)
    if gone:
        pin_cycles.mend(project, list(gone), gone)
    return "Joined the two ends: the curves are one" if segment else "Merged the two ends: the curves are one"


def reversed_curve(curve):
    """The curve run the other way: its points backwards, each one's handles
    swapped."""
    return [(point, right, left, corner) for point, left, right, corner in reversed(curve)]


def move_points(context, owner, places):
    """Control points moved, {(loop, index): place}, each loop laid again
    once; whether all could be."""
    sessions = edit_session.Loops(context, owner)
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
    project = loops.layer(owner.data)
    found = pin_cycles.by_id(project)
    count = 0
    for k, points in chosen.items():
        for n in points:
            control = project.items[k].controls[n]
            was = control.pin_kind == pin_cycles.X or control.mirror_axis
            if control.pin_kind == pin_cycles.X:
                pin_cycles.untie(found, control.id)
            control.mirror_axis = 0
            count += bool(was)
    return count


def snap_ends(context, owner, k, reach):
    """Each end of loop `k` within `reach` of the cut (or on it) put on the
    cut and held there (MIR-16): how many."""
    axis = mirror.axis_of(owner)
    loop = loops.layer(owner.data).items[k]
    if axis is None or loop.closed or not len(loop.controls):
        return 0
    ends = sorted({0, len(loop.controls) - 1})
    near = [n for n in ends if not mirror.is_held(loop.controls[n], axis)
            and math.dist(tuple(loop.controls[n].co), mirror.onto_cut(context, owner, axis, tuple(loop.controls[n].co))) <= reach]
    return hold_points(context, owner, {k: set(near)}) if near else 0


@rollback.whole
def hold_points(context, owner, points):
    """The control points `points` ({loop: indices}) put on the cut, each at
    its nearest place, and held there: how many."""
    axis = mirror.axis_of(owner)
    if axis is None:
        raise Refused("Turn a mirror on first: X, Y or Z in the header")
    count = 0
    for k, indices in points.items():
        loop = loops.layer(owner.data).items[k]
        mirror.hold(loop, indices, axis)
        session = edit_session.Session(context, owner, k)
        if session.curve and session.take(session.curve):
            count += len(indices)
        elif len(loop.controls) == 1:
            # A point alone: put there as it is.
            place = mirror.onto_cut(context, owner, axis, tuple(loop.controls[0].co))
            control = loop.controls[0]
            control.co = control.left = control.right = place
            if len(loop.points):
                loop.points[0].co = place
            count += 1
        else:
            for n in indices:
                loop.controls[n].mirror_axis = 0
            raise Refused("The curve cannot be laid with that point on the mirror")
    return count


@rollback.whole
def land_on_mirror(context, owner, point, reach):
    """A point just made (Ctrl+click, E) within `reach` of the cut put on
    it and held there (MIR-16): the words, or None."""
    axis = mirror.axis_of(owner)
    if axis is None:
        return None
    k, n = point
    loop = loops.layer(owner.data).items[k]
    control = loop.controls[n]
    if mirror.is_held(control, axis):
        return "On the mirror"
    co = tuple(control.co)
    if math.dist(co, mirror.onto_cut(context, owner, axis, co)) > reach:
        return None
    hold_points(context, owner, {k: {n}})
    return "Pinned on the mirror"


@rollback.whole
def mirror_lasso(context, owner, points, lines, keep, seen, met=None):
    """A lasso of the Pin mode that takes a stretch of the cut (MIR-17): the
    points inside (or a point put on each loop running through it, where it
    comes nearest the cut) put on the cut and held there; then, with two
    points or more, pinned together there. Returns the words, or None when
    the lasso holds no stretch of the cut."""
    axis = mirror.axis_of(owner)
    if axis is None or not any(keep(tuple(map(float, point))) and seen(tuple(map(float, point)))
                               for points_of_cut, _ in mirror.cut_lines(context, owner, axis) for point in points_of_cut):
        return None
    taken = {k: set(found) for k, found in points.items()}
    for k in lines:
        line = [tuple(map(float, point)) for point in loops.points_of(loops.layer(owner.data).items[k])]
        inside = [point for point in line if keep(point)] or line
        nearest = min(inside, key=lambda point: abs(point[axis]))
        taken.setdefault(k, set()).add(put_on(context, owner, k, nearest))
    if not taken:
        raise Refused("Lasso a point and the mirror's cut")
    count = hold_points(context, owner, taken)
    ends = sorted((k, n) for k, found in taken.items() for n in found)
    if met is not None:
        met.update(loops.layer(owner.data).items[k].controls[n].id for k, n in ends)
    if len(ends) >= 2:
        return pin_inside(context, owner, {k: set(found) for k, found in taken.items()}, [], None, met)
    return f"Pinned {count} point{'s' if count != 1 else ''} on the mirror"
