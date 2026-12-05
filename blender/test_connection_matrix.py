"""The connection rule (docs/PINS.md) through every gesture that brings two
points together: each gesture crossed with each case, a fresh scene for each
cell, the result checked against the rule and printed as a table.

Gestures, by the functions their operators call: F (`pins.join`), drag and
drop (`pins.pin_dropped`), lasso (`pins.pin_inside`), Alt+click with a point
chosen (`pins.alt_click`), Ctrl+click and E landing on a point (`pins.extrude`
then `pins.land`, the same for both), the end of a Draw stroke
(`pins.pin_drawn`). Cases: two ends of two curves (fuse), the two ends of one
curve (close), an end and an inner point (pin), two inner points (pin), two
inner points of one curve (refused).

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_connection_matrix.py
(no window: the rule needs none)."""

import importlib
import math
import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
importlib.import_module("openclare")
for module in ("loops", "draw"):
    importlib.import_module("openclare." + module)
from openclare import bezier, draw, loops, pins  # noqa: E402

loops.register()
context = bpy.context
MARKS = (False, 0.0, False)


def unit(x, y, z):
    return bezier.unit((x, y, z))


def scene():
    """A sphere with two open arcs on its front, each of five points or so:
    curve 0 above, curve 1 below."""
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    ball = context.active_object
    for z in (0.3, -0.3):
        stroke = [unit(-0.6 + 0.03 * k, -0.8, z + 0.1 * math.sin(k / 4.0)) for k in range(41)]
        draw.kept(context, ball, stroke, False, MARKS, None, 0.01)
    items = ball.data.openclare_loops.items
    assert len(items) == 2 and all(len(loop.controls) >= 3 for loop in items), [len(l.controls) for l in items]
    return ball


def point(ball, which):
    """(loop, index) of a named point: "end0" the last of curve 0, "start0"
    its first, "inner0" and "inner0b" two of its inner points, "end1" the
    first of curve 1 and "inner1" one of its inner."""
    items = ball.data.openclare_loops.items
    last0 = len(items[0].controls) - 1
    return {"end0": (0, last0), "start0": (0, 0), "inner0": (0, 1), "inner0b": (0, last0 - 1),
            "end1": (1, 0), "inner1": (1, 1)}[which]


CASES = [
    ("two ends of two curves", "end0", "end1", "fuse"),
    ("the two ends of one curve", "end0", "start0", "close"),
    ("an end and an inner point", "end0", "inner1", "pin"),
    ("two inner points", "inner0", "inner1", "pin"),
    ("two inner points of one curve", "inner0", "inner0b", "refused"),
]


def co(ball, p):
    return tuple(ball.data.openclare_loops.items[p[0]].controls[p[1]].co)


def gesture_f(ball, a, b):
    return pins.join(context, ball, a, b)


def gesture_drop(ball, a, b):
    return pins.pin_dropped(context, ball, a, ("POINT",) + b, co(ball, b))


def gesture_lasso(ball, a, b):
    chosen = {}
    for k, n in (a, b):
        chosen.setdefault(k, set()).add(n)
    return pins.pin_inside(context, ball, chosen, [], lambda place: True)


def gesture_alt_click(ball, a, b):
    # Alt+click on B's curve at B, with A chosen.
    return pins.alt_click(context, ball, a, b[0], co(ball, b))[1]


def gesture_extrude(ball, a, b):
    # Ctrl+click at B (E then a click there is the same): the new point lands on B.
    reach = 0.02
    new = pins.extrude(context, ball, *a, co(ball, b))
    return pins.land(context, ball, new, reach) or "landed on nothing"


def gesture_draw(ball, a, b):
    # A stroke from away to B: its end is A, a stroke's end (an end); cases
    # with A inner do not apply.
    if a[1] not in (0, len(ball.data.openclare_loops.items[a[0]].controls) - 1):
        return None
    target = co(ball, b)
    start = unit(target[0] + 0.15, target[1], target[2] + 0.25)
    stroke = [tuple(start[i] + (target[i] - start[i]) * k / 30 for i in range(3)) for k in range(31)]
    stroke = [bezier.unit(p) for p in stroke]
    index = draw.kept(context, ball, stroke, False, MARKS, None, 0.01)
    STATE["drawn"] = index
    return pins.pin_drawn(context, ball, index, 0.03) or "nothing"


STATE = {}
GESTURES = [("F", gesture_f), ("Drag and drop", gesture_drop), ("Lasso", gesture_lasso),
            ("Alt+click", gesture_alt_click), ("Ctrl+click / E", gesture_extrude), ("Draw", gesture_draw)]


def outcome(ball, before, a_id, b_id, raised):
    """What happened, in the words of the rule."""
    if raised:
        return "refused"
    items = ball.data.openclare_loops.items
    found = pins.by_id(ball.data.openclare_loops)
    if len(items) < before:
        return "fuse"
    if any(loop.closed for loop in items):
        return "close"
    if b_id in found:
        group = pins.group_of(found, b_id)
        if len(group) > 1:
            return "pin"
    return "nothing"


def run_cell(gesture, case):
    name, a_name, b_name, expected = case
    ball = scene()
    a, b = point(ball, a_name), point(ball, b_name)
    if gesture[0] == "Draw":
        # The stroke's end plays A: the cases name what it lands on.
        if a_name.startswith("inner") or expected == "close":
            return "n/a", "n/a"
    items = ball.data.openclare_loops.items
    before = len(items)
    b_id = items[b[0]].controls[b[1]].id
    a_id = items[a[0]].controls[a[1]].id
    raised = False
    try:
        result = gesture[1](ball, a, b)
        if result is None:
            return "n/a", "n/a"
    except pins.Refused:
        raised = True
    if gesture[0] == "Draw":
        # One more loop drawn: a fuse leaves the count as it was.
        before += 1
    got = outcome(ball, before, a_id, b_id, raised)
    # Ctrl+click / E from an inner point makes a new curve: two inner
    # points of one curve then meet as an end and an inner point.
    if gesture[0] == "Ctrl+click / E" and name == "two inner points of one curve":
        expected = "pin"
    return expected, got


rows, failures = [], []
for gesture in GESTURES:
    row = []
    for case in CASES:
        expected, got = run_cell(gesture, case)
        row.append(got if got == expected else f"{got} (want {expected})")
        if got != expected:
            failures.append((gesture[0], case[0], expected, got))
    rows.append((gesture[0], row))

print("| Gesture | " + " | ".join(case[0] for case in CASES) + " |")
print("|---|" + "---|" * len(CASES))
for name, row in rows:
    print(f"| {name} | " + " | ".join(row) + " |")
assert not failures, failures
print("connection matrix: all good")
