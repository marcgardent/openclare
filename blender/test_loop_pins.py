"""Pins between loops (GP3.1, docs/GP3_1.md; blender/openclare/pins.py): the
action Pin makes an X of two points, a T of a point and a loop, an X at each
crossing of two loops; the points pinned follow what they are pinned to when
it is dragged, a T end slides along its loop; ids and pins outlive the
points put in or taken out, and the file.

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
    importlib.import_module("openclare." + module)
from openclare import bezier, draw, edit, loops, pins  # noqa: E402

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
project = ball.data.openclare_loops
items = project.items
marks = (False, 0.0, False)
for points, closed in ((equator, True), (meridian, True), (arc, False), (other, False)):
    draw.kept(context, ball, points, closed, marks, None, 0.02)
assert len(items) == 4 and all(len(loop.controls) >= 2 for loop in items), [len(loop.controls) for loop in items]


def found():
    return pins.by_id(project)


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

# Two whole loops: an X at each of their two crossings.
said = pins.pin_chosen(context, ball, {0: set(range(len(items[0].controls))), 1: set(range(len(items[1].controls)))})
groups = pins.groups(found())
assert len(groups) == 2 and all(len(group) == 2 for group in groups), (said, groups)
for group in groups:
    (k, _, a), (j, _, b) = (found()[one] for one in group)
    assert {k, j} == {0, 1} and math.dist(a.co, b.co) < 1e-5, (a.co, b.co)
    assert abs(a.co[0]) < 0.02 and abs(abs(a.co[1]) - 1.0) < 0.02 and abs(a.co[2]) < 0.02, tuple(a.co)
print("crossings pinned:", said)

# The point of the equator at a crossing dragged up: the meridian's follows.
group = groups[0]
(k, n, _), (j, m, _) = sorted(found()[one][:2] + (None,) for one in group)
start = tuple(items[k].controls[n].co)
session = edit.Session(context, ball, k)
drag = edit.Drag(session, "POINT", n, start, "EDIT")
for step in range(1, 5):
    assert drag.to(bezier.unit(bezier.add(start, (0.0, 0.0, 0.04 * step))))
a, b = items[k].controls[n], items[j].controls[m]
assert a.co[2] > 0.1 and math.dist(a.co, b.co) < 1e-4, (tuple(a.co), tuple(b.co))
assert off(tuple(b.co), j) < 1e-3
# The meridian's dragged back: the equator's follows.
session = edit.Session(context, ball, j)
place = tuple(b.co)
drag = edit.Drag(session, "POINT", m, place, "EDIT")
for step in range(1, 5):
    assert drag.to(bezier.unit(bezier.add(place, (0.0, 0.0, -0.04 * step))))
a, b = items[k].controls[n], items[j].controls[m]
assert abs(a.co[2]) < 0.02 and math.dist(a.co, b.co) < 1e-4, (tuple(a.co), tuple(b.co))

# A point and a whole loop: the arc's end rests on the equator (T).
end = len(items[2].controls) - 1
said = pins.pin_chosen(context, ball, {2: {end}, 0: set(range(len(items[0].controls)))})
tip = items[2].controls[end]
assert tip.pin_kind == pins.T and abs(tip.co[2]) < 0.02 and off(tuple(tip.co), 0) < 1e-3, (said, tuple(tip.co))
assert off(line(2)[-1], 0) < 1e-3
along = tip.pin_along
print("T pin:", said, "along", round(along, 3))

# The equator bent down near the end: the end follows it.
near = min(range(len(items[0].controls)), key=lambda n: math.dist(items[0].controls[n].co, tip.co))
session = edit.Session(context, ball, 0)
place = tuple(items[0].controls[near].co)
drag = edit.Drag(session, "POINT", near, place, "EDIT")
for step in range(1, 4):
    assert drag.to(bezier.unit(bezier.add(place, (0.0, 0.0, -0.05 * step))))
tip = items[2].controls[end]
assert off(tuple(tip.co), 0) < 2e-3 and tip.co[2] < -0.01, tuple(tip.co)

# The end dragged: it slides along the equator, and stays on it.
session = edit.Session(context, ball, 2)
place = tuple(tip.co)
drag = edit.Drag(session, "POINT", end, place, "EDIT")
for step in range(1, 4):
    assert drag.to(bezier.unit(bezier.add(place, (0.0, 0.08 * step, 0.05))))
tip = items[2].controls[end]
assert off(tuple(tip.co), 0) < 2e-3 and tip.co[1] > 0.15, tuple(tip.co)
assert tip.pin_kind == pins.T

# A point put in the meridian keeps the ids and pins of the others.
before = {control.id: control.pin_kind for control in items[1].controls}
session = edit.Session(context, ball, 1)
index, t, _ = bezier.nearest_on(session.curve, session.closed, (0.0, 0.7, 0.7), session.surface)
assert session.take(bezier.added(session.curve, session.closed, index, t, session.surface))
after = {control.id: control.pin_kind for control in items[1].controls}
assert len(after) == len(before) + 1 and all(after[one] == kind for one, kind in before.items()), (before, after)

# Two points: the far arc's last point and the first arc's first are made
# one place (X), and a third, the meridian's top, joins them: one cycle.
last = len(items[3].controls) - 1
said = pins.pin_chosen(context, ball, {3: {last}, 2: {0}})
a, b = items[3].controls[last], items[2].controls[0]
assert a.pin_kind == b.pin_kind == pins.X and math.dist(a.co, b.co) < 1e-5, (said, tuple(a.co), tuple(b.co))
top = next(n for n, control in enumerate(items[1].controls) if control.id not in before)
pins.pin_points(context, ball, (1, top), (2, 0))
group = pins.group_of(found(), items[2].controls[0].id)
assert len(group) == 3 and max(math.dist(found()[one][2].co, items[2].controls[0].co) for one in group) < 1e-5

# The equator's point of a crossing deleted: its X goes with it, the
# meridian's point is no longer pinned.
group = next(group for group in pins.groups(found()) if 0 in {found()[one][0] for one in group})
(k, n, _), (j, m, _) = sorted(found()[one][:2] + (None,) for one in group)
partner = items[j].controls[m].id
session = edit.Session(context, ball, k)
assert session.take(bezier.removed(session.curve, session.closed, n))
assert found()[partner][2].pin_kind == pins.NONE

# A lasso's pins: a point and a line through it make a T; two lines crossing
# in it an X at that crossing only.
free = len(items[2].controls) // 2
said = pins.pin_inside(context, ball, {2: {free}}, [0], lambda place: True)
assert items[2].controls[free].pin_kind == pins.T and off(tuple(items[2].controls[free].co), 0) < 2e-3, said
pins.unpin_chosen(ball, {2: {free}})
before = len(pins.groups(found()))
said = pins.pin_inside(context, ball, {}, [0, 1], lambda place: place[1] > 0.0)
assert len(pins.groups(found())) <= before + 1, said
try:
    pins.pin_inside(context, ball, {}, [], lambda place: True)
    raise AssertionError("an empty lasso pinned something")
except pins.Refused:
    pass

# Unpinned: the T end no longer follows.
pins.unpin_chosen(ball, {2: {end}})
assert items[2].controls[end].pin_kind == pins.NONE

# The pins go in the file, and come back.
kept = [(c.id, c.pin_kind, c.pin_target, round(c.pin_along, 6)) for loop in items for c in loop.controls]
path = str(pathlib.Path(tempfile.mkdtemp()) / "pins.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
items = bpy.data.objects["Icosphere"].data.openclare_loops.items
assert [(c.id, c.pin_kind, c.pin_target, round(c.pin_along, 6)) for loop in items for c in loop.controls] == kept

# The meridian taken away: the pins on it go; the cycle of three it was in
# keeps the two arcs together.
project = bpy.data.objects["Icosphere"].data.openclare_loops
pins.forget_loop(project, 1)
project.items.remove(1)
left = pins.groups(pins.by_id(project))
assert len(left) == 1 and sorted(pins.by_id(project)[one][0] for one in left[0]) == [1, 2], left
assert all(control.pin_kind == pins.NONE for control in project.items[0].controls)

print("pins: all good")
