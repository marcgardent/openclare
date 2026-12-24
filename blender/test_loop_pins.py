"""Pins between loops (GP3.1, docs/MESH_OVERLAY.md; blender/openclare/mesh_overlay/pins.py): only
points are pinned, made one place: two points; a point and a loop, a point
being put on the loop there; two loops at each crossing, a point put in each.
Points pinned together follow each other when one is dragged; ids and pins
outlive the points put in or taken out, and the file.

On a unit sphere: the equator and a great circle through the poles cross at
(0, ±1, 0); an arc of a meridian ends just above the equator.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_pins.py"""

import importlib
import math
import pathlib
import sys
import tempfile

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
openclare = importlib.import_module("openclare")
for module in ("loops", "draw"):
    importlib.import_module("openclare.mesh_overlay." + module)
from openclare.base import bezier  # noqa: E402
from openclare.mesh_overlay import draw, edit, edit_session, loops, pin_cycles, pins, point_edits  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

loops.register()
context = bpy.context


def ring(point, count=360):
    return [point(2 * math.pi * k / count) for k in range(count)]


equator = ring(lambda a: (math.cos(a), math.sin(a), 0.0))
meridian = ring(lambda a: (0.0, math.cos(a), math.sin(a)))
# Down the meridian of x = 1, from z = 0.7 to z = 0.15.
arc = [(math.sqrt(1.0 - z * z), 0.0, z) for z in (0.7 - 0.55 * k / 60 for k in range(61))]
# Another, on the far side, from z = -0.6 to z = -0.2.
other = [(-math.sqrt(1.0 - z * z), 0.0, z) for z in (-0.6 + 0.4 * k / 40 for k in range(41))]

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
ball = context.active_object
project = layer_to_write(ball.data)
items = project.items
marks = (False, False)
# Two short arcs on the front, below the equator, ends facing.
left = [bezier.unit((-0.6 + 0.01 * k, -0.8, -0.4)) for k in range(41)]
right = [bezier.unit((0.25 + 0.01 * k, -0.8, -0.4)) for k in range(41)]
for points, closed in ((equator, True), (meridian, True), (arc, False), (other, False), (left, False),
                       (right, False)):
    draw.kept(context, ball, points, closed, marks, None, 0.02)
assert len(items) == 6 and all(len(loop.controls) >= 2 for loop in items), [len(loop.controls) for loop in items]


def found():
    return pin_cycles.by_id(project)


def line(k):
    return [tuple(map(float, point)) for point in loops.points_of(items[k])]


def off(point, k):
    """How far `point` is from the line of loop `k`."""
    points = line(k)
    closed = items[k].closed
    pairs = zip(points, points[1:] + (points[:1] if closed else []))
    return min(segment_gap(point, a, b) for a, b in pairs)


def segment_gap(p, a, b):
    ab, ap = bezier.sub(b, a), bezier.sub(p, a)
    length = bezier.dot(ab, ab)
    t = max(0.0, min(1.0, bezier.dot(ap, ab) / length)) if length > 0.0 else 0.0
    return bezier.norm(bezier.sub(p, bezier.add(a, bezier.scale(ab, t))))


# Every control point has an id of its own.
ids = [control.id for loop in items for control in loop.controls]
assert all(one > 0 for one in ids) and len(set(ids)) == len(ids), ids


def front(place):
    return place[1] < 0.0


# Two loops crossing in the lasso, no point: a point put on each where they
# cross, the two pinned.
said = pins.pin_inside(context, ball, {}, [0, 1], front)
groups = pin_cycles.groups(found())
assert len(groups) == 1 and len(groups[0]) == 2, (said, groups)
(k, n, a), (j, m, b) = sorted(found()[one] for one in groups[0])
assert (k, j) == (0, 1) and math.dist(a.co, b.co) < 1e-5, (tuple(a.co), tuple(b.co))
assert abs(a.co[0]) < 0.02 and abs(a.co[1] + 1.0) < 0.02 and abs(a.co[2]) < 0.02, tuple(a.co)
print("crossing:", said)

# The equator's point dragged up: the meridian's follows; and back.
start = tuple(items[k].controls[n].co)
session = edit_session.Session(context, ball, k)
drag = edit.Drag(session, "POINT", n, start, "EDIT")
for step in range(1, 5):
    assert drag.to(bezier.unit(bezier.add(start, (0.0, 0.0, 0.04 * step))))
a, b = items[k].controls[n], items[j].controls[m]
assert a.co[2] > 0.1 and math.dist(a.co, b.co) < 1e-4, (tuple(a.co), tuple(b.co))
assert off(tuple(b.co), j) < 1e-3
session = edit_session.Session(context, ball, j)
place = tuple(b.co)
drag = edit.Drag(session, "POINT", m, place, "EDIT")
for step in range(1, 5):
    assert drag.to(bezier.unit(bezier.add(place, (0.0, 0.0, -0.04 * step))))
a, b = items[k].controls[n], items[j].controls[m]
assert abs(a.co[2]) < 0.02 and math.dist(a.co, b.co) < 1e-4, (tuple(a.co), tuple(b.co))

# A point and a loop through the lasso: a point put on the loop, brought to
# the middle of the points taken, here the one alone (CON-10), the two pinned.
end = len(items[2].controls) - 1
place = tuple(items[2].controls[end].co)
count = len(items[0].controls)
said = pins.pin_inside(context, ball, {2: {end}}, [0], lambda place: True)
tip = items[2].controls[end]
assert len(items[0].controls) in (count, count + 1), said  # a point already there is taken
assert tip.pin_kind == pin_cycles.X and math.dist(tip.co, place) < 1e-4 and off(tuple(tip.co), 0) < 1e-3, (said, tuple(tip.co))
group = pin_cycles.group_of(found(), tip.id)
assert len(group) == 2 and {found()[one][0] for one in group} == {0, 2}
print("point and loop:", said)

# Two points of one loop are never pinned together.
try:
    pins.pin_inside(context, ball, {1: {0, 1}}, [], lambda place: True)
    raise AssertionError("two points of one loop pinned")
except pins.Refused:
    pass

# Three points of three loops, one end at most: one pin of three (two
# ends would fuse first, CON-12).
middle = tuple(map(float, loops.points_of(items[3])[len(items[3].points) // 2]))
pins.put_on(context, ball, 3, middle)
free = [next(n for n, control in enumerate(items[k].controls)
             if not control.pin_kind and (k == 4 or not pins.is_end(ball, k, n))) for k in (1, 3, 4)]
said = pins.pin_inside(context, ball, {1: {free[0]}, 3: {free[1]}, 4: {free[2]}}, [], lambda place: True)
group = pin_cycles.group_of(found(), items[1].controls[free[0]].id)
assert len(group) == 3, (said, group)
assert max(math.dist(found()[one][2].co, items[1].controls[free[0]].co) for one in group) < 1e-5
print("three points:", said)

# A point put in the meridian keeps the ids and pins of the others.
before = {control.id: control.pin_kind for control in items[1].controls}
session = edit_session.Session(context, ball, 1)
index, t, _ = bezier.nearest_on(session.curve, session.closed, (0.0, 0.7, 0.7), session.surface)
assert session.take(bezier.added(session.curve, session.closed, index, t, session.surface))
after = {control.id: control.pin_kind for control in items[1].controls}
assert len(after) == len(before) + 1 and all(after[one] == kind for one, kind in before.items()), (before, after)

# The equator's point of a crossing deleted: its X goes with it, the
# meridian's point is no longer pinned.
group = next(group for group in pin_cycles.groups(found()) if 0 in {found()[one][0] for one in group})
(k, n, _), (j, m, _) = sorted(found()[one][:2] + (None,) for one in group)
partner = items[j].controls[m].id
session = edit_session.Session(context, ball, k)
assert session.take(bezier.dissolved(session.curve, session.closed, {n}))
assert found()[partner][2].pin_kind == pin_cycles.NONE

# E on a point inside a loop: a new loop from it, pinned to it.
inside = 1 if len(items[0].controls) > 2 else 0
count = len(items)
new, _ = pins.extrude(context, ball, 0, inside)
assert len(items) == count + 1 and new == count and len(items[new].controls) == 2
first = items[new].controls[0]
assert first.pin_kind == pin_cycles.X and math.dist(first.co, items[0].controls[inside].co) < 1e-5
assert items[0].controls[inside].id in pin_cycles.group_of(found(), first.id)
print("branch: a new loop pinned to a point inside the equator")
pin_cycles.forget_loop(project, new)
items.remove(new)

# Two ends of lines, alone: merged, not pinned; one loop's two ends: closed.
before_count = len(items)
last4 = len(items[4].controls) - 1
both = len(items[4].controls) + len(items[5].controls) - 1
said = pins.pin_inside(context, ball, {4: {last4}, 5: {0}}, [], lambda place: True)
assert len(items) == before_count - 1 and len(items[4].controls) == both, (said, len(items[4].controls), both)
assert not items[4].closed and all(c.pin_kind == pin_cycles.NONE or c.id in {i for i in found()} for c in items[4].controls)
print("ends merged:", said)
session = edit_session.Session(context, ball, 4)
for _ in range(2):
    assert session.take(bezier.added(session.curve, False, 0, 0.5, session.surface))
said = pins.pin_inside(context, ball, {4: {0, len(items[4].controls) - 1}}, [], lambda place: True)
assert items[4].closed and math.dist(items[4].controls[0].co, items[4].controls[-1].co) > 0.05, said
print("loop closed:", said)

# Unpinned: the arc's end is free again, the equator's point too.
pins.unpin_chosen(ball, {2: {end}})
assert items[2].controls[end].pin_kind == pin_cycles.NONE

# The pins go in the file, and come back.
kept = [(c.id, c.pin_kind, c.pin_target, 0) for loop in items for c in loop.controls]
path = str(pathlib.Path(tempfile.mkdtemp()) / "pins.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
items = layer_to_write(bpy.data.objects["Icosphere"].data).items
assert [(c.id, c.pin_kind, c.pin_target, 0) for loop in items for c in loop.controls] == kept

# The meridian taken away: the pins on it go; the pin of three it was in
# keeps the other two together.
project = layer_to_write(bpy.data.objects["Icosphere"].data)
pin_cycles.forget_loop(project, 1)
project.items.remove(1)
left = pin_cycles.groups(pin_cycles.by_id(project))
assert any(sorted(pin_cycles.by_id(project)[one][0] for one in group) == [2, 3] for group in left), left

# Draw Loop: a stroke that starts on a ring and crosses the equator is
# pinned at both: its start snapped on the ring, a pin at the crossing.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
globe = context.active_object
draw.kept(context, globe, equator, True, marks, None, 0.02)
high = ring(lambda a: (0.8 * math.cos(a), 0.8 * math.sin(a), 0.6))
draw.kept(context, globe, high, True, marks, None, 0.02)
# On the plane x = 0.4, from just above the ring (z = 0.62) down to z = -0.5.
stroke = [(0.4, -math.sqrt(1.0 - 0.16 - z * z), z) for z in (0.62 - 1.12 * k / 50 for k in range(51))]
index = draw.kept(context, globe, stroke, False, marks, None, 0.02)
said = pins.pin_drawn(context, globe, index, 0.05)
gl = layer_to_write(globe.data)
found_here = pin_cycles.by_id(gl)
groups = pin_cycles.groups(found_here)
assert len(groups) == 2 and all(len(group) == 2 for group in groups), (said, groups)
start = gl.items[index].controls[0]
assert start.pin_kind == pin_cycles.X and abs(start.co[2] - 0.6) < 0.02, tuple(start.co)
crossing = [found_here[one][2].co for group in groups for one in group if found_here[one][0] == 0]
assert len(crossing) == 1 and abs(crossing[0][2]) < 0.02, [tuple(co) for co in crossing]
print("drawn:", said)

# Soft pins: where loops cross with no hard pin. The stroke's crossing is
# hard; a second stroke across the equator crosses it softly, until a lasso
# round the crossing makes it hard.
assert not pins.soft_pins(globe), pins.soft_pins(globe)
other_stroke = [(-0.4, -math.sqrt(1.0 - 0.16 - z * z), z) for z in (0.3 - 0.6 * k / 30 for k in range(31))]
index = draw.kept(context, globe, other_stroke, False, marks, None, 0.02)
soft = pins.soft_pins(globe)
assert len(soft) == 1 and abs(soft[0][2]) < 0.02, soft
pins.pin_inside(context, globe, {}, [0, index], lambda place: True)
assert not pins.soft_pins(globe), pins.soft_pins(globe)
print("soft pins: one where two loops cross, hard once a lasso takes it")

# F (docs/MESH_OVERLAY.md CON-15). An end and an inner point of another loop: the
# loop of the end completed by a new point at the inner point's place,
# pinned with it, nothing moved. Two inner points: a new loop. Two ends of
# two loops: fused into one. The two ends of one loop: closed.
for x in (-0.6, 0.1):
    draw.kept(context, globe, [bezier.unit((x + 0.01 * k, -0.8, -0.5)) for k in range(41)], False, marks, None, 0.02)
a, b = len(gl.items) - 2, len(gl.items) - 1
count_a, count_b, loops_count = len(gl.items[a].controls), len(gl.items[b].controls), len(gl.items)
inner = 1  # of the equator, closed: no end
other = tuple(gl.items[0].controls[inner].co)
said = pins.join(context, globe, (a, count_a - 1), (0, inner))
assert len(gl.items) == loops_count and len(gl.items[a].controls) == count_a + 1, said
assert tuple(gl.items[0].controls[inner].co) == other, "nothing moved"
new = gl.items[a].controls[count_a]
assert new.pin_kind == pin_cycles.X and math.dist(new.co, other) < 1e-5
assert gl.items[0].controls[inner].id in pin_cycles.group_of(pin_cycles.by_id(gl), new.id)
print("F, end and inner point:", said)
said = pins.join(context, globe, (0, 1), (1, 0))  # two closed rings: no end
assert len(gl.items) == loops_count + 1 and gl.items[-1].controls[0].pin_kind == pin_cycles.X, said
assert gl.items[-1].controls[-1].pin_kind == pin_cycles.X, "the new loop's end pinned with the other point"
print("F, two inner points:", said)
count_a = len(gl.items[a].controls)
said = pins.join(context, globe, (a, 0), (b, count_b - 1))
assert len(gl.items) == loops_count and len(gl.items[min(a, b)].controls) == count_a + count_b, said
print("F, two ends:", said)
# The two ends of one loop: it closes.
fused = gl.items[min(a, b)]
said = pins.join(context, globe, (min(a, b), 0), (min(a, b), len(fused.controls) - 1))
assert fused.closed, said

# Delete cuts a loop at a point (docs/MESH_OVERLAY.md SUP-01): a wavy upright arc across
# the equator, pinned there, cut above the pin; its lower piece is a new
# loop, and its point keeps the pin.

draw.kept(context, globe, [bezier.unit((0.3 + 0.12 * math.sin(0.3 * k), -0.9, 0.5 - 0.0125 * k)) for k in range(81)], False,
          marks, None, 0.005)
upright = len(gl.items) - 1
said = pins.pin_inside(context, globe, {}, [0, upright], lambda place: True)
pinned = next(n for n, c in enumerate(gl.items[upright].controls) if c.pin_kind)
assert pinned >= 2, (pinned, said)
partner = next(one for one in pin_cycles.group_of(pin_cycles.by_id(gl), gl.items[upright].controls[pinned].id)
               if pin_cycles.by_id(gl)[one][0] == 0)
loops_count, count = len(gl.items), len(gl.items[upright].controls)
session = edit_session.Session(context, globe, upright)
assert point_edits.delete_points(context, globe, upright, {pinned - 1}, session)
assert len(gl.items) == loops_count + 1 and len(gl.items[upright].controls) == pinned - 1
piece = gl.items[-1]
assert len(piece.controls) == count - pinned and piece.controls[0].pin_kind == pin_cycles.X
assert partner in pin_cycles.group_of(pin_cycles.by_id(gl), piece.controls[0].id), "the pin went with its point"
ids = [control.id for loop in gl.items for control in loop.controls]
assert len(set(ids)) == len(ids), "no id twice"
print("Delete: the loop cut, the pin kept on the piece")

# Y (docs/MESH_OVERLAY.md SUP-08): on the pinned point, unpins it, where it is; on an
# inner point not pinned, splits the loop there, the point in both pieces,
# nothing moved; an end not pinned, nothing.
piece_index = len(gl.items) - 1
at = tuple(gl.items[piece_index].controls[0].co)
session = edit_session.Session(context, globe, piece_index)
assert point_edits.split_points(context, globe, piece_index, {0}, session) == (1, 0)
assert not gl.items[piece_index].controls[0].pin_kind and tuple(gl.items[piece_index].controls[0].co) == at
assert gl.items[piece_index].controls[0].id not in pin_cycles.group_of(pin_cycles.by_id(gl), partner)
count = len(gl.items[piece_index].controls)
assert count >= 3, count
line_before = [tuple(p.co) for p in gl.items[piece_index].points]
loops_count = len(gl.items)
session = edit_session.Session(context, globe, piece_index)
assert point_edits.split_points(context, globe, piece_index, {1}, session) == (0, 1)
assert len(gl.items) == loops_count + 1
first, second = gl.items[piece_index], gl.items[-1]
assert len(first.controls) == 2 and len(second.controls) == count - 1
assert math.dist(first.controls[-1].co, second.controls[0].co) < 1e-6 and first.controls[-1].id != second.controls[0].id
after = [tuple(p.co) for p in first.points] + [tuple(p.co) for p in second.points]
assert max(min(math.dist(a, b) for b in line_before) for a in after) < 0.01, "the line stays"
session = edit_session.Session(context, globe, piece_index)
assert point_edits.split_points(context, globe, piece_index, {0}, session) == (0, 0), "an end does not split"
print("Y: unpinned a point, then split a loop at another")

# A closed loop with pins, cut by Delete or split by Y: the pins of the
# points left stay, even those before the cut in the loop's order.
ring_k = 0
pinned_ids = {c.id for c in gl.items[ring_k].controls if c.pin_kind}
assert pinned_ids, "the equator holds pins"
groups_before = {one: set(pin_cycles.group_of(pin_cycles.by_id(gl), one)) for one in pinned_ids}
free = next(n for n, c in enumerate(gl.items[ring_k].controls) if not c.pin_kind and n > 0)
assert gl.items[ring_k].closed
session = edit_session.Session(context, globe, ring_k)
assert point_edits.split_points(context, globe, ring_k, {free}, session) == (0, 1)
assert not gl.items[ring_k].closed
for one, group in groups_before.items():
    assert set(pin_cycles.group_of(pin_cycles.by_id(gl), one)) == group, (one, group)
print("Y: a closed loop opened, its pins kept")

print("pins: all good")

# The connection rule whatever the gesture (docs/MESH_OVERLAY.md PIN-03, EXT-07, CON-18,
# EDI-10): an extrusion let go on the line of another loop is pinned to a
# point put on it there; a lasso round two points of one loop and one of
# another pins one of the first with the other, the pair left out; Alt+click
# puts a point on a loop whatever is chosen.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
plain = context.active_object
draw.kept(context, plain, equator, True, marks, None, 0.02)
draw.kept(context, plain, [bezier.unit((-0.3 + 0.01 * k, -0.9, 0.35)) for k in range(41)], False, marks, None, 0.02)
pl = layer_to_write(plain.data)
count = len(pl.items[0].controls)
on_equator = (math.cos(-1.25), math.sin(-1.25), 0.0)
new = pins.extrude(context, plain, 1, len(pl.items[1].controls) - 1, on_equator)
said = pins.land(context, plain, new, 0.02)
tip = pl.items[1].controls[new[1]]
assert tip.pin_kind == pin_cycles.X and len(pl.items[0].controls) == count + 1, (said, len(pl.items[0].controls), count)
assert {pin_cycles.by_id(pl)[one][0] for one in pin_cycles.group_of(pin_cycles.by_id(pl), tip.id)} == {0, 1}, said
print("extrusion on a line:", said)
free = [n for n, c in enumerate(pl.items[0].controls) if not c.pin_kind][:2]
inner = 1
assert not pl.items[1].controls[inner].pin_kind
said = pins.pin_inside(context, plain, {0: set(free), 1: {inner}}, [], lambda place: True)
group = pin_cycles.group_of(pin_cycles.by_id(pl), pl.items[1].controls[inner].id)
assert len(group) == 2 and {pin_cycles.by_id(pl)[one][0] for one in group} == {0, 1}, (said, group)
print("lasso, two points of one loop and one of another:", said)

count = len(pl.items[0].controls)
pinned_before = sum(1 for loop in pl.items for c in loop.controls if c.pin_kind)
point, said = pins.alt_click(context, plain, 0, (math.cos(-2.2), math.sin(-2.2), 0.0))
assert len(pl.items[0].controls) == count + 1 and not pl.items[0].controls[point[1]].pin_kind, said
assert sum(1 for loop in pl.items for c in loop.controls if c.pin_kind) == pinned_before
print("Alt+click:", said)

# A collection pinned at once (docs/MESH_OVERLAY.md CON-08): two ends and a loop, the ends
# fuse first, then the point fused is pinned on the loop; the same with a
# point of the loop taken, whatever the order of the loops.
for with_point in (False, True):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    three = context.active_object
    draw.kept(context, three, equator, True, marks, None, 0.02)
    draw.kept(context, three, [bezier.unit((-0.5 + 0.01 * k, -0.9, 0.3)) for k in range(41)], False, marks, None, 0.02)
    draw.kept(context, three, [bezier.unit((0.1 + 0.01 * k, -0.9, 0.3)) for k in range(41)], False, marks, None, 0.02)
    tp = layer_to_write(three.data)
    a_end, b_start = len(tp.items[1].controls) - 1, 0
    if with_point:
        front_point = min(range(len(tp.items[0].controls)), key=lambda n: tp.items[0].controls[n].co[1])
        said = pins.pin_inside(context, three, {0: {front_point}, 1: {a_end}, 2: {b_start}}, [], lambda place: True)
    else:
        said = pins.pin_inside(context, three, {1: {a_end}, 2: {b_start}}, [0], lambda place: True)
    assert len(tp.items) == 2, (said, len(tp.items))
    groups = pin_cycles.groups(pin_cycles.by_id(tp))
    assert len(groups) == 1 and len(groups[0]) == 2, (said, groups)
    assert {pin_cycles.by_id(tp)[one][0] for one in groups[0]} == {0, 1}, said
    fused = next(pin_cycles.by_id(tp)[one] for one in groups[0] if pin_cycles.by_id(tp)[one][0] == 1)
    assert not pins.is_end(three, fused[0], fused[1]), "the point fused is inside the loop made one"
    print("two ends and a loop%s:" % (" (a point of it taken)" if with_point else ""), said)
