"""Rules of docs/MESH_OVERLAY.md on the pins, the points and the mirror that
no single gesture test holds, each tried through the functions the gestures
call: a pin never holds two points of one curve, whatever made it (PIN-01,
PIN-10, PIN-12); Simplify keeps the pinned points (PIN-05, EDI-13); a curve
taken by its line comes to the middle of the points, as they do (CON-10);
a curve that crosses the cut of the mirror keeps the side where it lies most
(MIR-24), put back whole by Esc; Join is in the menu Curve (RAC-24); nothing
is drawn in a hidden overlay (CAL-11).

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_loop_rules.py"""

import math
import pathlib
import sys
import traceback

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import bezier, mesh_surface  # noqa: E402
from openclare.mesh_overlay import draw, edit, edit_session, loops, pin_cycles, pins, point_edits, selection  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
context = bpy.context
MARKS = (False, False)


def unit(x, y, z):
    return bezier.unit((x, y, z))


def ball():
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    return context.active_object


def arc(owner, start, end, count=41, tolerance=0.01):
    """An open curve of `owner` from `start` to `end`, a little wavy so that
    it has inner points: its index."""
    points = [unit(*(start[i] + (end[i] - start[i]) * k / (count - 1) + (0.05 * math.sin(k / 4.0) if i == 2 else 0.0)
                     for i in range(3))) for k in range(count)]
    draw.kept(context, owner, points, False, MARKS, None, tolerance)
    return len(layer_to_write(owner.data).items) - 1


def items(owner):
    return layer_to_write(owner.data).items


def groups(owner):
    """The pins of `owner`, each the curves its points are of, sorted."""
    found = pin_cycles.by_id(layer_to_write(owner.data))
    return [sorted(found[one][0] for one in group) for group in pin_cycles.groups(found)]


def together(owner):
    """The largest distance between two points of one pin."""
    found = pin_cycles.by_id(layer_to_write(owner.data))
    return max([math.dist(found[a][2].co, found[b][2].co) for group in pin_cycles.groups(found) for a in group for b in group],
               default=0.0)


def pin(owner, a, b):
    """The points `a` and `b` brought together at the place of `b`."""
    return pins.pin_dropped(context, owner, a, ("POINT",) + b, tuple(items(owner)[b[0]].controls[b[1]].co))


def three_arcs(owner):
    for z in (0.45, 0.0, -0.45):
        arc(owner, (-0.6, -0.8, z), (0.6, -0.8, z))
    assert all(len(loop.controls) >= 4 for loop in items(owner)), [len(loop.controls) for loop in items(owner)]


def merged_pins():
    """Two pins that each hold a point of one same curve cannot be made one
    (PIN-10, CON-05): refused, nothing moved."""
    owner = ball()
    three_arcs(owner)
    # A first pin of curves 0 and 1, a second of curves 1 and 2.
    pin(owner, (0, 1), (1, 1))
    pin(owner, (2, 2), (1, 2))
    assert sorted(groups(owner)) == [[0, 1], [1, 2]], groups(owner)
    before = [tuple(c.co) for loop in items(owner) for c in loop.controls]
    said = None
    try:
        said = pin(owner, (0, 1), (2, 2))
    except pins.Refused as why:
        print("  refused:", why)
    after = [tuple(c.co) for loop in items(owner) for c in loop.controls]
    assert said is None, f"two points of one curve in a pin: {groups(owner)}"
    assert sorted(groups(owner)) == [[0, 1], [1, 2]], groups(owner)
    assert max(math.dist(a, b) for a, b in zip(before, after)) < 1e-6, "a refused gesture moved a point"


def fused_pinned():
    """Two curves pinned together, then fused at their ends: the pin would
    hold two points of the one curve; it goes, and the program says so
    (PIN-12)."""
    owner = ball()
    three_arcs(owner)
    pin(owner, (0, 1), (1, 1))
    ends = (0, len(items(owner)[0].controls) - 1), (1, len(items(owner)[1].controls) - 1)
    said = pin(owner, *ends)
    assert len(items(owner)) == 2, said
    assert groups(owner) == [], f"a pin holds two points of one curve: {groups(owner)}"
    assert "pin" in said.lower() and "removed" in said.lower(), f"nothing said of the pin removed: {said}"


def fused_pinned_three():
    """The same with a third curve in the pin: the pin goes whole, as the
    rule says, and the other pins stay."""
    owner = ball()
    three_arcs(owner)
    pin(owner, (0, 1), (1, 1))
    pin(owner, (2, 1), (1, 1))
    pin(owner, (2, 2), (1, 2))
    assert sorted(groups(owner)) == [[0, 1, 2], [1, 2]], groups(owner)
    said = pins.join(context, owner, (0, 0), (1, 0))
    assert len(items(owner)) == 2, said
    assert groups(owner) == [[0, 1]], f"{groups(owner)} after {said}"


def simplified():
    """Simplify takes points away, never a pinned one (PIN-05, EDI-13)."""
    owner = ball()
    arc(owner, (-0.8, -0.8, 0.2), (0.8, -0.8, 0.2), 81, 0.002)
    arc(owner, (0.0, -0.8, 0.7), (0.05, -0.8, -0.6))
    count = len(items(owner)[0].controls)
    assert count >= 7, count
    middle = count // 2
    pins.pin_dropped(context, owner, (1, 1), ("POINT", 0, middle), tuple(items(owner)[0].controls[middle].co))
    kept = items(owner)[0].controls[middle].id
    place = tuple(items(owner)[0].controls[middle].co)
    session = edit_session.Session(context, owner, 0)
    done = 0
    while done < 20 and edit.clicked(session, "SIMPLIFY", -1, None):
        done += 1
        ids = [c.id for c in items(owner)[0].controls]
        assert kept in ids, f"the pinned point went at click {done}"
        assert groups(owner) == [[0, 1]], f"the pin went at click {done}"
        assert math.dist(items(owner)[0].controls[ids.index(kept)].co, place) < 1e-5, "the pinned point moved"
    left = len(items(owner)[0].controls)
    print(f"  {count} points, {left} after {done} clicks")
    assert done and left < count, "Simplify did nothing"


def middle_of_lines():
    """A group with a curve taken by its line: every point goes to the
    middle of the points taken, the line's too (CON-10)."""
    owner = ball()
    three_arcs(owner)
    a, b = (0, 1), (2, 1)
    middle = bezier.scale(bezier.add(tuple(items(owner)[0].controls[1].co), tuple(items(owner)[2].controls[1].co)), 0.5)
    middle = mesh_surface.surface_of(mesh_surface.surface_tree(context, owner))(bezier.add(middle, (0.0, 0.0, 0.1)))[0]
    # The first moved so that the middle is off the line of the curve taken.
    pins.move_points(context, owner, {a: bezier.add(tuple(items(owner)[0].controls[1].co), (0.0, 0.0, 0.2))})
    ends = [tuple(items(owner)[k].controls[n].co) for k, n in (a, b)]
    middle = mesh_surface.surface_of(mesh_surface.surface_tree(context, owner))(
        bezier.scale(bezier.add(*ends), 0.5))[0]
    said = pins.pin_inside(context, owner, {0: {1}, 2: {1}}, [1], lambda place: True)
    assert groups(owner) == [[0, 1, 2]], (said, groups(owner))
    place = tuple(items(owner)[0].controls[1].co)
    step = mesh_surface.step_of(owner)
    assert together(owner) < 1e-4, together(owner)
    assert math.dist(place, middle) < 0.05 * step, f"{math.dist(place, middle) / step:.2f} steps from the middle"


def cut_by_mirror():
    """A curve that crosses the cut, taken for the first time: the side
    where it lies most is kept, the rest goes, and its end is held on the
    cut (MIR-24)."""
    owner = ball()
    index = arc(owner, (-0.3, -0.8, 0.2), (0.8, -0.8, 0.2), 61, 0.004)
    layer_to_write(owner.data).mirror = "X"
    layer_to_write(owner.data).mirror_side = "POSITIVE"
    before = [tuple(p.co) for p in items(owner)[index].points]
    count = len(items(owner)[index].controls)
    session = edit_session.Session(context, owner, index)
    # Taken by its last point, moved a little.
    last = len(session.curve) - 1
    start = session.curve[last][0]
    drag = edit.Drag(session, "POINT", last, start, "EDIT")
    assert drag.to(bezier.unit(bezier.add(start, (0.0, 0.0, 0.03))))
    loop = items(owner)[index]
    step = mesh_surface.step_of(owner)
    line = [tuple(p.co) for p in loop.points]
    assert min(p[0] for p in line) > -1e-3, f"the curve still crosses ({min(p[0] for p in line)})"
    held = [n for n, c in enumerate(loop.controls) if c.mirror_axis]
    assert held == [0], f"held on the cut: {held} of {len(loop.controls)} (it had {count})"
    # The part kept is where it was, but near the point dragged.
    crossing = min((p for p in before), key=lambda p: abs(p[0]))
    assert math.dist(tuple(loop.controls[0].co), crossing) < 2.0 * step, "the end is not where the curve met the cut"
    kept = [p for p in before if 0.02 < p[0] < 0.25]
    off = max(min(math.dist(p, q) for q in line) for p in kept)
    assert off < step, f"the part kept moved by {off / step:.2f} steps"


def state(owner):
    """Everything of the curves an Esc is to put back."""
    return [(loop.closed, [(tuple(c.co), tuple(c.left), tuple(c.right), c.id, c.pin_kind, c.pin_target, c.mirror_axis)
                           for c in loop.controls], [tuple(p.co) for p in loop.points]) for loop in items(owner)]


def cut_and_put_back():
    """The cut of MIR-24 with what goes with it: a closed curve opens, a curve
    that comes back to its side gives several, each point keeps its id and
    its pin; and Esc puts every curve, pin and choice back (GES-09)."""
    owner = ball()
    # Round the +X side, a little over the cut: closed.
    ring = [unit(0.5 + 0.7 * math.cos(a), -0.8, 0.7 * math.sin(a)) for a in (2 * math.pi * k / 80 for k in range(80))]
    draw.kept(context, owner, ring, True, MARKS, None, 0.01)
    # Over the cut and back, twice on the +X side.
    wave = [unit(0.25 + 0.45 * math.cos(a), -0.8, -0.75 + 0.06 * a) for a in (4 * math.pi * k / 120 for k in range(121))]
    draw.kept(context, owner, wave, False, MARKS, None, 0.005)
    arc(owner, (0.3, -0.8, 0.9), (0.9, -0.8, 0.5))
    far = max(range(len(items(owner)[0].controls)), key=lambda n: items(owner)[0].controls[n].co[0])
    pin(owner, (2, 1), (0, far))
    pinned = items(owner)[0].controls[far].id
    selection.choose(owner, {0: {far}, 1: {0}})
    layer_to_write(owner.data).mirror = "X"
    layer_to_write(owner.data).mirror_side = "POSITIVE"
    before = state(owner)
    # Following its pin is not being taken: the ring stays whole.
    pins.move_points(context, owner, {(2, 1): bezier.unit(bezier.add(tuple(items(owner)[2].controls[1].co), (0.0, 0.0, 0.03)))})
    assert items(owner)[0].closed and len(items(owner)[0].controls) == len(before[0][1]), "a curve that follows a pin was cut"
    assert together(owner) < 1e-4, together(owner)
    before = state(owner)
    for index, parts in ((0, 1), (1, 3)):
        session = edit_session.Session(context, owner, index)
        assert session.side == 1, session.side
        was = {c.id for c in items(owner)[index].controls if c.co[0] > 0.1}
        assert session.take(session.curve)
        new = [index] + list(range(3, len(items(owner))))
        assert len(new) == parts, f"{len(new)} curves of curve {index}"
        now = set()
        for k in new:
            loop = items(owner)[k]
            assert not loop.closed and min(p.co[0] for p in loop.points) > -0.02, (k, min(p.co[0] for p in loop.points))
            ends = [c.mirror_axis for c in loop.controls]
            assert ends[0] or ends[-1], f"curve {k} is not held on the cut"
            now |= {c.id for c in loop.controls}
        assert was <= now, "points of the side kept lost their ids"
        if index == 0:
            assert [0, 2] in groups(owner), groups(owner)
            assert pinned in selection.chosen_ids(owner), "the choice was lost"
        session.put_back()
        after = state(owner)
        assert len(after) == len(before), f"{len(after)} curves after Esc, {len(before)} before"
        for k, (a, b) in enumerate(zip(before, after)):
            assert a == b, f"Esc did not put curve {k} back"
        assert selection.chosen(owner) == {0: {far}, 1: {0}}, selection.chosen(owner)


def dragged_over_the_cut():
    """A curve that crosses the cut dragged by a point, by its line, and by
    the pull of its brush's session: it goes with the mouse on the side it is
    cut to, and Esc puts it back."""
    for kind in ("POINT", "LINE"):
        owner = ball()
        arc(owner, (-0.35, -0.8, 0.1), (0.8, -0.8, 0.1))
        layer_to_write(owner.data).mirror = "X"
        before = state(owner)
        loop = items(owner)[0]
        far = max(range(len(loop.controls)), key=lambda n: loop.controls[n].co[0])
        start = tuple(loop.controls[far].co) if kind == "POINT" else bezier.unit(tuple(min(loop.points, key=lambda p: abs(p.co[0] - 0.4)).co))
        session = edit_session.Session(context, owner, 0)
        drag = edit.Drag(session, kind, far if kind == "POINT" else -1, start, "EDIT")
        for step in range(1, 5):
            target = bezier.unit(bezier.add(start, (0.0, 0.0, 0.04 * step)))
            assert drag.to(target), f"{kind}: not laid at step {step}"
        line = [tuple(p.co) for p in items(owner)[0].points]
        assert min(p[0] for p in line) > -0.02, f"{kind}: goes over the cut"
        assert min(math.dist(p, target) for p in line) < 0.05, f"{kind}: did not follow the mouse"
        session.put_back()
        assert state(owner) == before, f"{kind}: Esc did not put the curve back"


def simplified_ring():
    """Simplify a closed curve with two pinned points: they stay, and the
    curve has no corner there."""
    owner = ball()
    ring = [unit((0.7 + 0.12 * math.cos(6 * a)) * math.cos(a), -0.9, (0.7 + 0.12 * math.cos(6 * a)) * math.sin(a))
            for a in (2 * math.pi * k / 120 for k in range(120))]
    draw.kept(context, owner, ring, True, MARKS, None, 0.01)
    arc(owner, (-0.9, -0.5, 0.0), (0.9, -0.5, 0.0))
    count = len(items(owner)[0].controls)
    for n, m in ((1, 1), (2, count // 2)):
        pin(owner, (1, n), (0, m))
    kept = {items(owner)[0].controls[m].id: tuple(items(owner)[0].controls[m].co) for m in (1, count // 2)}
    session = edit_session.Session(context, owner, 0)
    clicks = 0
    while clicks < 20 and edit.clicked(session, "SIMPLIFY", -1, None):
        clicks += 1
        found = {c.id: c for c in items(owner)[0].controls}
        assert items(owner)[0].closed
        for one, place in kept.items():
            assert one in found and math.dist(found[one].co, place) < 1e-5, f"click {clicks}: a pinned point went"
            arms = [bezier.unit(bezier.sub(tuple(getattr(found[one], side)), place)) for side in ("left", "right")]
            assert found[one].corner or bezier.dot(*arms) < -0.99, "a corner where there was none"
    print(f"  {count} points, {len(items(owner)[0].controls)} after {clicks} clicks")
    assert clicks and len(items(owner)[0].controls) < count
    assert groups(owner) == [[0, 1], [0, 1]], groups(owner)


def join_in_menu():
    """Join is in the menu Curve (RAC-24)."""
    from openclare.mesh_overlay import keyboard

    said = []

    class Layout:
        def operator(self, idname, text=""):
            said.append((idname, text))

        def separator(self):
            pass

        def menu(self, idname):
            pass

    class Menu:
        layout = Layout()

    keyboard.OPENCLARE_MT_loops_curve.draw(Menu(), context)
    assert ("object.openclare_loops_join", "Join") in said, said


def hidden_overlay():
    """Nothing is drawn in an overlay not shown: refused, with the reason
    (CAL-11, GES-16)."""
    owner = ball()
    three_arcs(owner)
    layer_to_write(owner.data).show = False
    count = len(items(owner))
    refused = []
    stroke = [unit(-0.6 + 0.03 * k, -0.8, 0.2) for k in range(41)]
    for name, gesture in (("stroke", lambda: draw.stroke_made(context, owner, stroke, False, MARKS, None, 0.01, 0.03)),
                          ("ring", lambda: draw.ring_made(context, owner, stroke, MARKS, 0.01, 0.03)),
                          ("point", lambda: point_edits.lone_point(owner, stroke[0])),
                          ("extrude", lambda: pins.extrude(context, owner, 0, 0, unit(-0.7, -0.6, 0.6)))):
        try:
            gesture()
        except pins.Refused as why:
            assert "hidden" in str(why).lower(), why
            refused.append(name)
    assert len(items(owner)) == count, f"{len(items(owner)) - count} curves drawn unseen"
    assert refused == ["stroke", "ring", "point", "extrude"], refused
    selection.CHOSEN[owner.data.as_pointer()] = {0: {1}}
    assert not selection.chosen(owner), "a point of a hidden overlay is taken"
    layer_to_write(owner.data).show = True
    assert selection.chosen(owner) == {0: {1}}, "the points chosen are lost by hiding their overlay"


FAILED = []
for rule in (merged_pins, fused_pinned, fused_pinned_three, simplified, middle_of_lines, cut_by_mirror, cut_and_put_back,
             dragged_over_the_cut, simplified_ring, join_in_menu, hidden_overlay):
    try:
        rule()
        print(f"RULE {rule.__name__}: holds")
    except AssertionError as error:
        FAILED.append(rule.__name__)
        print(f"RULE {rule.__name__}: BROKEN: {error}")
    except Exception:
        FAILED.append(rule.__name__)
        traceback.print_exc()
openclare.unregister()
assert not FAILED, FAILED
print("RULES OK")
