"""The mirror (docs/MESH_OVERLAY.md, DOM-24, rules M1 to M4) through every gesture: each
gesture crossed with the cut of the mirror, the curves drawn on -X, a fresh
scene for each, the result checked against the rules and printed as a table.

Gestures, by the functions their operators call: Draw (`draw.stroke_made`),
Ring (`draw.ring_made`), a point dragged in Edit or by G, R, S (`edit_session.Session.
take` of `bezier.moved`), Slide (`bezier.slid`), Ctrl+click and E
(`pins.extrude` then `pins.land`), a point alone (`point_edits.lone_point` then
`pins.land_on_mirror`), drag and drop in Pin (`pins.pin_dropped` on the cut), the
lasso of Pin (`pins.mirror_lasso`), F (`pins.join`), Unpin (`pins.unpin_chosen`),
the curves following the mesh (`edit_session.impose` with `settle`), and the mirror
turned off.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_mirror_matrix.py
(no window: the rules need none)."""

import importlib
import math
import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
openclare = importlib.import_module("openclare")
openclare.register()
from openclare import bridge  # noqa: E402
from openclare.base import bezier, mesh_surface  # noqa: E402
from openclare.mesh_overlay import draw, edit_session, loops, mirror, pin_cycles, pins, point_edits  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

context = bpy.context
MARKS = (False, False)
# The mirror is across X: x = 0.
X = 0


def unit(x, y, z):
    return bezier.unit((x, y, z))


def scene():
    """A sphere, its mirror across X on, drawn on -X, nothing drawn yet."""
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
    ball = context.active_object
    layer_to_write(ball.data).mirror = "X"
    layer_to_write(ball.data).mirror_side = "NEGATIVE"
    return ball


def stroke(start, end, count=41):
    """Points on the sphere from `start` to `end` (directions)."""
    return [unit(*(start[i] + (end[i] - start[i]) * k / (count - 1) for i in range(3))) for k in range(count)]


def drawn(ball, points, closed=False, reach=0.03):
    said = draw.stroke_made(context, ball, points, closed, MARKS, None, 0.01, reach)
    return said


def items(ball):
    return layer_to_write(ball.data).items


def control(ball, k, n):
    return items(ball)[k].controls[n]


def on_surface(ball, point):
    tree = mesh_surface.surface_tree(context, ball)
    return tree.find_nearest(point)[3] < 1e-3


def on_cut(ball, point):
    return abs(point[X]) < 1e-5 and on_surface(ball, point)


def side_kept(ball, k, side):
    """Whether loop `k` lies on `side` of the plane, its line too, within a
    hair."""
    hair = 2e-3
    return all(point[X] * side >= -hair for point in loops.points_of(items(ball)[k]))


def held(ball, k, n):
    return mirror.is_held(control(ball, k, n), X)


def check(condition, words):
    if not condition:
        raise AssertionError(words)


def half_arc(ball, z=0.3):
    """An open arc on the side x < 0 that ends on the cut: drawn across it."""
    drawn(ball, stroke((-0.6, -0.8, z), (0.5, -0.8, z)))
    check(len(items(ball)) == 1, f"{len(items(ball))} loops")
    return 0


# Each gesture: what it does with the cut, checked; returns the words of the result.


def gesture_draw_across(ball):
    said = drawn(ball, stroke((-0.6, -0.8, 0.3), (0.5, -0.8, 0.3)))
    check(len(items(ball)) == 1, f"{len(items(ball))} loops, want one")
    check(side_kept(ball, 0, -1), "a part beyond the cut was kept")
    last = len(items(ball)[0].controls) - 1
    end = tuple(control(ball, 0, last).co)
    check(held(ball, 0, last) and on_cut(ball, end), f"the end {end} is not held on the cut")
    check(not held(ball, 0, 0), "the start is held")
    check(loops.mirrors(items(ball)[0], X) == [(X,)], "no image across the mirror")
    return "clipped, its end pinned on the cut; " + said


def gesture_draw_image(ball):
    said = drawn(ball, stroke((0.6, -0.8, 0.3), (0.2, -0.8, 0.3)))
    check(said is None and not items(ball), "a stroke on the side of the images made a curve")
    said = drawn(ball, stroke((0.5, -0.8, 0.3), (-0.6, -0.8, 0.3)))
    check(len(items(ball)) == 1 and side_kept(ball, 0, -1), "a stroke from the images across is not kept on -X")
    return "nothing there; from there across, the part on -X"


def gesture_draw_near(ball):
    drawn(ball, stroke((-0.6, -0.8, 0.3), (-0.015, -0.8, 0.3)))
    last = len(items(ball)[0].controls) - 1
    end = tuple(control(ball, 0, last).co)
    check(held(ball, 0, last) and on_cut(ball, end), f"the end {end}, let go near the cut, is not on it")
    return "snapped on the cut, pinned"


def gesture_draw_closed(ball):
    ring = [unit(math.cos(t) * 0.9, math.sin(t) * 0.9, 0.3)
            for t in (2.0 * math.pi * k / 80 + 0.3 for k in range(80))]
    check(ring[0][X] > 0, "the stroke does not start on the side of the images")
    drawn(ball, ring, closed=True)
    check(len(items(ball)) == 1 and not items(ball)[0].closed, "a closed stroke across the cut is not one open loop")
    check(side_kept(ball, 0, -1), "the side drawn on is not the one kept")
    last = len(items(ball)[0].controls) - 1
    check(held(ball, 0, 0) and held(ball, 0, last), "both ends are not held on the cut")
    return "one open loop on the side drawn on, both ends pinned"


def gesture_ring(ball):
    ring = [unit(math.cos(t) * 0.9, math.sin(t) * 0.9, -0.3)
            for t in (2.0 * math.pi * k / 80 + 0.5 for k in range(80))]
    k = draw.ring_made(context, ball, ring, MARKS, 0.03, 0.01)
    loop = items(ball)[k]
    check(not loop.closed, "the ring cut by the mirror is still closed")
    check(side_kept(ball, k, -1), "not the side drawn on")
    last = len(loop.controls) - 1
    check(held(ball, k, 0) and held(ball, k, last), "its ends are not pinned on the cut")
    return "half ring, both ends pinned"


def gesture_move_beyond(ball):
    k = half_arc(ball)
    session = edit_session.Session(context, ball, k)
    n = 0
    target = unit(0.4, -0.8, 0.3)
    check(session.take(bezier.moved(session.curve, session.closed, n, target, session.surface)), "not laid")
    point = tuple(control(ball, k, n).co)
    check(held(ball, k, n) and on_cut(ball, point), f"the point dragged beyond is at {point}")
    check(side_kept(ball, k, -1), "the loop crosses the cut")
    return "stopped on the cut, pinned"


def gesture_move_held(ball):
    k = half_arc(ball)
    last = len(items(ball)[k].controls) - 1
    session = edit_session.Session(context, ball, k)
    target = unit(-0.2, -0.75, 0.45)
    check(session.take(bezier.moved(session.curve, session.closed, last, target, session.surface)), "not laid")
    point = tuple(control(ball, k, last).co)
    check(held(ball, k, last) and on_cut(ball, point), f"the held point left the cut: {point}")
    check(point[2] > 0.35, f"it did not slide along the cut: {point}")
    return "slid along the cut"


def gesture_slide(ball):
    k = half_arc(ball)
    session = edit_session.Session(context, ball, k)
    after = bezier.slid(session.curve, session.closed, (0.3, 0.0, 0.0), session.surface, 100.0 * session.step)
    session.take(after)
    check(side_kept(ball, k, -1), "the slid loop crosses the cut")
    return "kept on its side"


def gesture_extrude_beyond(ball):
    k = half_arc(ball)
    pins.unpin_chosen(ball, {k: {len(items(ball)[k].controls) - 1}})
    # From the start, out past the cut on the other side of the sphere: a
    # loop going round; the new point stops on the cut.
    first = len(items(ball)[k].controls)
    session = edit_session.Session(context, ball, k)
    moved = bezier.moved(session.curve, session.closed, first - 1, unit(-0.3, -0.8, 0.3), session.surface)
    session.take(moved)
    try:
        pins.extrude(context, ball, k, first - 1, unit(0.3, -0.8, 0.35))
    except pins.Refused as why:
        check(len(items(ball)[k].controls) == first, "a point was added")
        return f"refused: {why}"
    raise AssertionError("extruded onto the side of the images")


def gesture_extrude_near(ball):
    k = half_arc(ball)
    pins.unpin_chosen(ball, {k: {len(items(ball)[k].controls) - 1}})
    session = edit_session.Session(context, ball, k)
    last = len(session.curve) - 1
    session.take(bezier.moved(session.curve, session.closed, last, unit(-0.25, -0.8, 0.3), session.surface))
    new = pins.extrude(context, ball, k, last, unit(-0.012, -0.8, 0.35))
    words = pins.land(context, ball, new, 0.03)
    point = tuple(control(ball, *new).co)
    check(held(ball, *new) and on_cut(ball, point), f"the point extruded near the cut is at {point}: {words}")
    return words


def gesture_branch(ball):
    # A point alone on the cut, then Ctrl+click on either side: towards the
    # side of the images refused, towards the side drawn on a curve.
    k = point_edits.lone_point(ball, unit(-0.005, -0.9, 0.0))
    pins.land_on_mirror(context, ball, (k, 0), 0.03)
    start = tuple(control(ball, k, 0).co)
    try:
        pins.extrude(context, ball, k, 0, unit(0.3, -0.85, 0.2))
        raise AssertionError("a curve from the cut onto the side of the images")
    except pins.Refused:
        pass
    new = pins.extrude(context, ball, k, 0, unit(-0.3, -0.85, 0.2))
    far = tuple(control(ball, *new).co)
    check(far[X] < -0.1, f"the curve from the cut was clipped: {far}")
    check(held(ball, k, 0 if new[1] != 0 else 1), "its start left the cut")
    check(on_cut(ball, start), "the start is not on the cut")
    return "a new curve from the cut on -X; onto +X refused"


def gesture_lone(ball):
    k = point_edits.lone_point(ball, unit(-0.01, -0.9, 0.0))
    words = pins.land_on_mirror(context, ball, (k, 0), 0.03)
    point = tuple(control(ball, k, 0).co)
    check(held(ball, k, 0) and on_cut(ball, point), f"the point alone near the cut is at {point}")
    return words


def gesture_drop(ball):
    drawn(ball, stroke((-0.6, -0.8, -0.2), (-0.2, -0.8, -0.2)))
    last = len(items(ball)[0].controls) - 1
    check(not held(ball, 0, last), "held before the drop")
    words = pins.pin_dropped(context, ball, (0, last), ("MIRROR",), None)
    point = tuple(control(ball, 0, last).co)
    check(held(ball, 0, last) and on_cut(ball, point), f"the point dropped on the cut is at {point}")
    return words


def gesture_lasso(ball):
    drawn(ball, stroke((-0.6, -0.8, -0.2), (-0.1, -0.8, -0.2)))
    last = len(items(ball)[0].controls) - 1
    here = tuple(control(ball, 0, last).co)
    words = pins.mirror_lasso(context, ball, {0: {last}}, [], lambda place: math.dist(place, here) < 0.2, lambda place: True)
    point = tuple(control(ball, 0, last).co)
    check(held(ball, 0, last) and on_cut(ball, point), f"the point lassoed with the cut is at {point}: {words}")
    return words


def gesture_join(ball):
    k = half_arc(ball, 0.3)
    drawn(ball, stroke((-0.6, -0.8, 0.0), (-0.3, -0.8, 0.0)))
    other = 1
    inner = pins.put_on(context, ball, other, unit(-0.45, -0.8, 0.0))
    check(0 < inner < len(items(ball)[other].controls) - 1, "no inner point")
    last = len(items(ball)[k].controls) - 1
    end_id = control(ball, k, last).id
    # The end on the cut dropped on the inner point: the pin is held on the cut.
    words = pins.pin_dropped(context, ball, (k, last), ("POINT", other, inner), None)
    found = pin_cycles.by_id(layer_to_write(ball.data))
    group = pin_cycles.group_of(found, end_id)
    check(len(group) == 2, f"not pinned: {words}")
    for one in group:
        check(on_cut(ball, tuple(found[one][2].co)), "a point of the pin left the cut")
    return words


def gesture_fuse(ball):
    drawn(ball, stroke((-0.6, -0.8, 0.3), (0.3, -0.8, 0.3)))
    drawn(ball, stroke((-0.6, -0.8, 0.15), (0.3, -0.8, 0.15)))
    a = (0, len(items(ball)[0].controls) - 1)
    b = (1, len(items(ball)[1].controls) - 1)
    words = pins.join(context, ball, a, b)
    check(len(items(ball)) == 1, f"not fused: {words}")
    check(any(held(ball, 0, n) for n in range(len(items(ball)[0].controls))), "the fused ends are not held")
    return words


def gesture_unpin(ball):
    k = half_arc(ball)
    last = len(items(ball)[k].controls) - 1
    before = tuple(control(ball, k, last).co)
    count = pins.unpin_chosen(ball, {k: {last}})
    check(count == 1 and not held(ball, k, last), "still held")
    check(math.dist(before, tuple(control(ball, k, last).co)) < 1e-6, "the point moved")
    return "unpinned, the point where it was"


def gesture_follow(ball):
    k = half_arc(ball)
    last = len(items(ball)[k].controls) - 1
    # The mesh moved under it: the point left the cut.
    control(ball, k, last).co = unit(-0.08, -0.8, 0.3)
    edit_session.impose(context, ball, set(), settle=True)
    point = tuple(control(ball, k, last).co)
    check(on_cut(ball, point), f"not put back on the cut: {point}")
    return "put back on the cut"


def gesture_off(ball):
    k = half_arc(ball)
    last = len(items(ball)[k].controls) - 1
    layer_to_write(ball.data).mirror = "NONE"
    session = edit_session.Session(context, ball, k)
    session.take(bezier.moved(session.curve, session.closed, 0, unit(0.4, -0.8, 0.3), session.surface))
    check(tuple(control(ball, k, 0).co)[X] > 0.2, "clipped with the mirror off")
    check(control(ball, k, last).mirror_axis == X + 1, "the mirror pin was lost")
    check(loops.mirrors(items(ball)[k], mirror.axis_of(ball)) == [], "an image with the mirror off")
    return "not clipped, the pin kept"


def gesture_remesh_lines(ball):
    # A loop with an end on the cut: one line with its image, joined there.
    k = half_arc(ball)
    curves, _ = bridge.loops_of(ball.data, mirror.axis_of(ball))
    check(len(curves) == 1, f"{len(curves)} lines sent to the remesh, want the loop joined to its image")
    points, closed = curves[0][0], curves[0][1]
    check(not closed and points[:, X].min() < -0.3 and points[:, X].max() > 0.3, "the line is not the loop and its image")
    names = bridge.names_of(ball.data, mirror.axis_of(ball))
    check(names[0].endswith("(with its mirror X)"), names)
    # A loop off the cut: the loop, and its image apart.
    drawn(ball, stroke((-0.6, -0.8, -0.3), (-0.3, -0.8, -0.3)))
    curves, _ = bridge.loops_of(ball.data, mirror.axis_of(ball))
    check(len(curves) == 3, f"{len(curves)} lines, want 3")
    # Both ends on the cut: one closed line.
    ball = scene()
    ring = [unit(math.cos(t) * 0.9, math.sin(t) * 0.9, -0.3) for t in (2.0 * math.pi * j / 80 + 0.5 for j in range(80))]
    draw.ring_made(context, ball, ring, MARKS, 0.03, 0.01)
    curves, _ = bridge.loops_of(ball.data, mirror.axis_of(ball))
    check(len(curves) == 1 and curves[0][1], "a half ring is not one closed line with its image")
    return "joined to its image at the cut; apart off it"


GESTURES = [
    ("Draw across the cut", gesture_draw_across),
    ("Draw on the side of the images", gesture_draw_image),
    ("Draw, let go near the cut", gesture_draw_near),
    ("Draw a closed stroke across", gesture_draw_closed),
    ("Ring across the cut", gesture_ring),
    ("Drag, G, R, S beyond the cut", gesture_move_beyond),
    ("Drag a point held on the cut", gesture_move_held),
    ("Slide towards the cut", gesture_slide),
    ("Ctrl+click / E beyond the cut", gesture_extrude_beyond),
    ("Ctrl+click / E near the cut", gesture_extrude_near),
    ("New curve from the cut", gesture_branch),
    ("Ctrl+click alone near the cut", gesture_lone),
    ("Drop on the cut (Pin)", gesture_drop),
    ("Lasso a point and the cut (P)", gesture_lasso),
    ("Pin with a point on the cut", gesture_join),
    ("F: two ends on the cut", gesture_fuse),
    ("Unpin (Alt P)", gesture_unpin),
    ("The mesh changes", gesture_follow),
    ("Mirror off", gesture_off),
    ("Lines sent to the remesh", gesture_remesh_lines),
]

rows, failures = [], []
for name, gesture in GESTURES:
    ball = scene()
    try:
        words = gesture(ball)
        rows.append((name, "ok", words or ""))
    except (AssertionError, pins.Refused) as why:
        rows.append((name, "FAILED", str(why)))
        failures.append((name, str(why)))

print("| Gesture | At the cut | Said |")
print("|---|---|---|")
for name, state, words in rows:
    print(f"| {name} | {state} | {words} |")
openclare.unregister()
assert not failures, failures
print("mirror matrix: all good")
