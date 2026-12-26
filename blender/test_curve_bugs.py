"""What the curves must not lose: the points chosen
are those of one overlay; a gesture that cannot be done leaves the curves as
they were, and says so rather than delete one; no edge to make curves of
makes no overlay; Delete Curve takes no curve through the object; a modal
tool ended by Blender takes its drawing away; a key of the curves is a step
of undo, a lasso that only chooses is none.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_curve_bugs.py"""

import contextlib
import math
import pathlib
import sys
import traceback
import types

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import (  # noqa: E402
    convert as overlay_convert, draw, edit_session, keyboard, loops, mirror, pins, radius, selection, tool_state)

import curves_of_edges  # noqa: E402
openclare.register()
MARKS = (False, False)
FAILED = []


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def in_view():
    window, area, region = view()
    return bpy.context.temp_override(window=window, area=area, region=region)


def owner():
    return bpy.context.view_layer.objects.active


def items():
    return loops.layer(owner().data).items


def unit(x, y, z):
    return tuple(Vector((x, y, z)).normalized())


def arc(z, y=-0.8, start=-0.6, count=41):
    return [unit(start + 0.03 * k, y, z) for k in range(count)]


def curve(points):
    with in_view():
        draw.kept(bpy.context, owner(), points, False, MARKS, None, 0.01)


def fresh():
    """A sphere with no curve, seen from the front."""
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    with in_view():
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()


def state():
    """Everything the curves of the active overlay keep."""
    return [(loop.closed,
             [(tuple(c.co), tuple(c.left), tuple(c.right), c.corner, c.id, c.pin_kind, c.pin_target, c.mirror_axis)
              for c in loop.controls],
             [tuple(point.co) for point in loop.points]) for loop in items()]


def same(before, what):
    after = state()
    assert len(after) == len(before), f"{what}: {len(before)} curves became {len(after)}"
    assert after == before, f"{what}: the curves changed"


@contextlib.contextmanager
def replaced(where, name, value):
    was = getattr(where, name)
    setattr(where, name, value)
    try:
        yield
    finally:
        setattr(where, name, was)


def never_laid(when=lambda session: True):
    """Every curve `when` says refused by the surface."""
    take = edit_session.Session.take

    def refused(session, *arguments, **options):
        return False if when(session) else take(session, *arguments, **options)

    return replaced(edit_session.Session, "take", refused)


def overlays_apart():
    fresh()
    curve(arc(0.2))
    selection.choose(owner(), {0: set(range(len(items()[0].controls)))})
    loops.add_layer(owner().data, "Other")
    curve(arc(-0.2))
    before = state()
    assert not selection.chosen(owner()), ("chosen in another overlay", selection.chosen(owner()))
    with in_view():
        bpy.ops.object.openclare_loops_delete()
    same(before, "Delete Point with nothing chosen")
    owner().data.oc1_overlays.active = 0
    assert selection.chosen(owner()), "the choice of the first overlay is kept"


def point_not_dissolved():
    for name, operator in (("Dissolve Point", "openclare_loops_dissolve"), ("Delete Point", "openclare_loops_delete"),
                           ("Split", "openclare_loops_split")):
        fresh()
        curve(arc(0.2))
        curve(arc(-0.2))
        assert len(items()[0].controls) >= 2
        with in_view():
            pins.put_on(bpy.context, owner(), 0, unit(-0.2, -0.8, 0.2))
            pins.put_on(bpy.context, owner(), 0, unit(0.2, -0.8, 0.2))
        inner = 1
        selection.choose(owner(), {0: {inner}})
        before = state()
        with in_view(), never_laid():
            done = getattr(bpy.ops.object, operator)()
        same(before, name)
        assert done == {"CANCELLED"}, (name, done)
        assert selection.chosen(owner()) == {0: {inner}}, (name, selection.chosen(owner()))


def made_of_nothing():
    fresh()
    curve(arc(0.2))
    before = state()
    with in_view():
        assert curves_of_edges.write(owner(), "SEAMS") == (None, 0)
    same(before, "curves made of the seams of a mesh that has none")


def pin_refused():
    fresh()
    curve(arc(0.2))
    curve(arc(-0.2))
    before = state()
    with in_view(), replaced(pins, "move_points", lambda *_: False):
        try:
            pins.pin_together(bpy.context, owner(), [], [0, 1], unit(0.0, -0.8, 0.0))
        except pins.Refused:
            pass
        else:
            raise AssertionError("not refused")
    same(before, "a pin refused")


def hold_refused():
    fresh()
    curve(arc(0.2))
    curve(arc(-0.2))
    loops.layer(owner().data).mirror = "X"
    before = state()
    with in_view(), never_laid(lambda session: session.index == 1):
        try:
            pins.hold_points(bpy.context, owner(), {0: {0}, 1: {0}})
        except pins.Refused:
            pass
        else:
            raise AssertionError("not refused")
    same(before, "a point held on the mirror, refused")


def cut_then_refused():
    """A curve across the mirror is cut there by the gesture, which then
    cannot be done: it is whole again."""
    for name, gesture in (
            ("Toggle Cyclic", lambda: bpy.ops.object.openclare_loops_cyclic()),
            ("Set Handle Type", lambda: bpy.ops.object.openclare_handle_type(type="VECTOR"))):
        fresh()
        curve(arc(0.2, start=-0.3, count=31))
        loops.layer(owner().data).mirror = "X"
        selection.choose(owner(), {0: {0}})
        before = state()
        with in_view(), never_laid(lambda session: not session.side):
            done = gesture()
        same(before, name)
        assert done == {"CANCELLED"}, (name, done)


def delete_behind():
    fresh()
    curve(arc(0.2))
    curve(arc(-0.2, y=0.8))
    with in_view():
        bpy.context.region_data.update()
        for k, hidden in ((0, False), (1, True)):
            point = tuple(items()[k].points[len(items()[k].points) // 2].co)
            _, _, region = view()
            at = view3d_utils.location_3d_to_region_2d(region, bpy.context.region_data, Vector(point))
            found, _ = draw.loop_pressed(bpy.context, owner(), (at.x, at.y), 10.0)
            assert found == (None if hidden else k), ("curve behind the object" if hidden else "curve in front", found)


def ended_by_blender():
    """`cancel`, which Blender calls on a modal operator it ends."""
    missing = []
    for cls in (radius.OPENCLARE_OT_loops_radius, draw.OPENCLARE_OT_draw_loop, draw.OPENCLARE_OT_ring_loop,
                keyboard.OPENCLARE_OT_loops_transform, keyboard.OPENCLARE_OT_loops_lasso,
                keyboard.OPENCLARE_OT_loop_pin_drag):
        if "cancel" not in cls.__dict__:
            missing.append(cls.__name__)
            continue
        plain = {name: value for name, value in cls.__dict__.items() if isinstance(value, types.FunctionType)}
        operator = type("Running", (), plain)()
        handle = bpy.types.SpaceView3D.draw_handler_add(lambda: None, (), "WINDOW", "POST_PIXEL")
        operator.handle = operator.handler = handle
        operator.handles = (handle,)
        operator.wait, operator.before, operator.setting = False, 40.0, "radius"
        operator.properties_of = types.SimpleNamespace(radius=80.0)
        operator.timer = bpy.context.window_manager.event_timer_add(1.0, window=view()[0])
        operator.cutter = types.SimpleNamespace(close=lambda: None, times=[])
        operator.timings = types.SimpleNamespace(report=lambda *_: None)
        tool_state.DRAWING.add(operator)
        with in_view():
            operator.cancel(bpy.context)
        # Ring Curve and the lasso keep no cursor waiting: in no `DRAWING`.
        if cls not in (draw.OPENCLARE_OT_ring_loop, keyboard.OPENCLARE_OT_loops_lasso, keyboard.OPENCLARE_OT_loop_pin_drag):
            assert operator not in tool_state.DRAWING, cls.__name__
        tool_state.DRAWING.discard(operator)
        if cls is not keyboard.OPENCLARE_OT_loops_transform:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
            except ValueError:
                pass
            else:
                raise AssertionError(f"{cls.__name__} left its drawing")
        else:
            bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
    assert not missing, ("no cancel", missing)


# The lasso, by real events: each step a turn of Blender's own loop.
def pixel(point):
    _, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + int(round(at.x)), region.y + int(round(at.y))


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def key(kind):
    at = pixel((0.0, -1.0, 0.9))
    event("MOUSEMOVE", "NOTHING", at)
    event(kind, "PRESS", at)
    event(kind, "RELEASE", at)


def lasso_setup():
    fresh()
    curve(arc(0.2))
    curve(arc(-0.2))
    with in_view():
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)
        bpy.ops.ed.undo_push(message="curves drawn")


def warm_up():
    key("ESC")


def choose_upper():
    selection.choose(owner(), {0: set(range(len(items()[0].controls)))})
    key("X")


def one_curve_left():
    assert len(items()) == 1, ("X deleted the curve", len(items()))


def undo_key():
    at = pixel((0.0, -1.0, 0.9))
    event("LEFT_CTRL", "PRESS", at)
    event("Z", "PRESS", at, ctrl=True)
    event("Z", "RELEASE", at, ctrl=True)
    event("LEFT_CTRL", "RELEASE", at)


def key_undone():
    checked("key_undone", lambda: assert_two("one Ctrl+Z after X brings the curve back"))
    with in_view():
        # Back as `choose_upper` found it, whatever that Ctrl+Z did.
        fresh_curves()
    bpy.ops.ed.undo_push(message="curves drawn again")


def assert_two(what):
    assert len(items()) == 2, (what, len(items()))


def fresh_curves():
    while items():
        items().remove(0)
    curve(arc(0.2))
    curve(arc(-0.2))


def lasso_lower():
    one_curve_left()
    corners = [pixel((x, -1.0, z)) for x, z in ((-0.9, 0.0), (0.9, 0.0), (0.9, -0.5), (-0.9, -0.5), (-0.9, 0.0))]
    event("MOUSEMOVE", "NOTHING", corners[0])
    event("LEFTMOUSE", "PRESS", corners[0])
    for at in corners[1:]:
        event("MOUSEMOVE", "NOTHING", at)
    event("LEFTMOUSE", "RELEASE", corners[-1])


def undo_once():
    assert selection.chosen(owner()), "the lasso chose the points"
    undo_key()


def undone():
    checked("lasso_no_step", lambda: assert_two("one Ctrl+Z after a lasso undoes what was before it, not the lasso"))


def checked(name, check):
    try:
        check()
        print("OK", name)
    except Exception:
        traceback.print_exc()
        print("FAILED", name)
        FAILED.append(name)


def direct():
    for check in (overlays_apart, point_not_dissolved, made_of_nothing, pin_refused, hold_refused,
                  cut_then_refused, delete_behind, ended_by_blender):
        checked(check.__name__, check)


STEPS = [direct, lasso_setup, warm_up, choose_upper, one_curve_left, undo_key, key_undone, choose_upper, lasso_lower,
         undo_once, undone]


def step():
    done = STEPS.pop(0)
    try:
        done()
    except Exception:
        traceback.print_exc()
        FAILED.append(done.__name__)
        STEPS.clear()
    if STEPS:
        return 0.5
    print("FAILED: " + ", ".join(FAILED) if FAILED else "CURVE BUGS OK", flush=True)
    sys.stdout.flush()
    import os
    os._exit(1 if FAILED else 0)


bpy.app.timers.register(step, first_interval=1.0)
