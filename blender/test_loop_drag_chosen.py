"""A drag of one of several points chosen moves them all (docs/MESH_OVERLAY.md
EDI-01, RAC-14), driven by real events: as far on the screen as the mouse,
the others left where they are, in Select and in Edit Curve; a pin of one of
them goes as one place; Esc puts them all back. And a press of Draw Curve in
a hidden overlay draws nothing (CAL-11), a drag there takes nothing (CAL-06).

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_drag_chosen.py"""

import math
import os
import pathlib
import sys
import traceback

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import bezier  # noqa: E402
from openclare.mesh_overlay import draw, edit_session, pin_cycles, pins, selection, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
bpy.context.preferences.view.show_splash = False
STATE = {}


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def pixel(point):
    _, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + int(round(at.x)), region.y + int(round(at.y))


def on_sphere(x, y, z):
    return tuple(Vector((x, y, z)).normalized())


def owner():
    return bpy.context.active_object


def setup():
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    ball = bpy.context.active_object
    # Two curves apart: a high one and a low one, across the front.
    draw.kept(bpy.context, ball, [on_sphere(-0.6 + 0.03 * k, -0.8, 0.35) for k in range(40)], False,
              (False, False), None, 0.02)
    draw.kept(bpy.context, ball, [on_sphere(-0.6 + 0.03 * k, -0.8, -0.35) for k in range(40)], False,
              (False, False), None, 0.02)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def key(kind):
    at = pixel(on_sphere(0.0, -0.8, 0.0))
    event("MOUSEMOVE", "NOTHING", at)
    event(kind, "PRESS", at)
    event(kind, "RELEASE", at)


def drag(start, let_go=True, by=(0, 30)):
    """A press at `start`, moved as far as `by` in steps, and let go (or Esc)."""
    event("MOUSEMOVE", "NOTHING", start)
    event("LEFTMOUSE", "PRESS", start)
    for t in range(1, 11):
        event("MOUSEMOVE", "NOTHING", (start[0] + by[0] * t // 10, start[1] + by[1] * t // 10))
    end = (start[0] + by[0], start[1] + by[1])
    if not let_go:
        event("ESC", "PRESS", end)
        event("ESC", "RELEASE", end)
    event("LEFTMOUSE", "RELEASE", end)


def control(k, n=None):
    """A control point of loop `k`: the one nearest its middle, or `n`."""
    loop = layer_to_write(owner().data).items[k]
    if n is None:
        n = min(range(len(loop.controls)), key=lambda m: abs(loop.controls[m].co[0]))
    return n, pixel(tuple(loop.controls[n].co))


def chosen():
    return selection.chosen(owner())


def warm():
    key("ESC")


def places():
    """Where every control point is on the screen, {(loop, index): pixel}."""
    return {(k, n): pixel(tuple(c.co)) for k, loop in enumerate(layer_to_write(owner().data).items)
            for n, c in enumerate(loop.controls)}


def exact():
    return [tuple(c.co) for loop in layer_to_write(owner().data).items for c in loop.controls]


def went_up(which, by=30, slack=4):
    """The points `which` moved up as far as the mouse, no other."""
    now = places()
    for one, at in STATE["places"].items():
        wanted = (at[0], at[1] + (by if one in which else 0))
        assert math.dist(now[one], wanted) <= slack, f"point {one} is at {now[one]}, not {wanted}, of {sorted(which)}"


def remember():
    STATE["places"], STATE["exact"] = places(), exact()


def mode(name):
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.openclare_loops_mode(mode=name)


def drag_two():
    STATE["two"] = {(0, control(0)[0]), (1, control(1)[0])}
    selection.choose(owner(), {k: {n} for k, n in STATE["two"]})
    remember()
    drag(control(0)[1])


def check_two():
    went_up(STATE["two"])
    assert chosen() == {k: {n} for k, n in STATE["two"]}, chosen()
    print("CHOSEN: Select, the two points chosen went with the mouse, on two curves")
    mode("EDIT")


def drag_edit():
    remember()
    drag(control(1)[1])


def check_edit():
    went_up(STATE["two"])
    print("CHOSEN: Edit Curve, the same")


def drag_esc():
    remember()
    drag(control(0)[1], let_go=False)


def check_esc():
    off = max(math.dist(a, b) for a, b in zip(exact(), STATE["exact"]))
    assert off < 1e-6, f"Esc left a point {off} off"
    print("CHOSEN: Esc puts them all back")
    # A curve down the middle, pinned to the lower one by its end.
    draw.kept(bpy.context, owner(), [on_sphere(0.05, -0.8, -0.35 - 0.02 * k) for k in range(20)], False,
              (False, False), None, 0.02)
    # A point in the middle of the lower curve, for the pin to be on no end.
    session = edit_session.Session(bpy.context, owner(), 1)
    session.take(bezier.with_point(session.curve, False, on_sphere(0.05, -0.8, -0.35), 1e-3, session.surface))
    n = control(1)[0]
    pins.pin_dropped(bpy.context, owner(), (2, 0), ("POINT", 1, n), None)
    assert [len(loop.controls) for loop in layer_to_write(owner().data).items][:2] == [2, 3]
    STATE["pinned"] = {(0, control(0)[0]), (1, n), (2, 0)}
    selection.choose(owner(), {0: {control(0)[0]}, 1: {n}})


def drag_pinned():
    remember()
    drag(control(0)[1])


def check_pinned():
    went_up(STATE["pinned"])
    found = pin_cycles.by_id(layer_to_write(owner().data))
    (group,) = pin_cycles.groups(found)
    assert math.dist(*(found[one][2].co for one in group)) < 1e-5, "the pin came apart"
    print("CHOSEN: a point pinned to one of them goes with it")
    layer_to_write(owner().data).show = False
    remember()


def drag_hidden():
    drag(control(0)[1])


def draw_hidden():
    assert exact() == STATE["exact"], "a drag moved a point of a hidden overlay"
    mode("DRAW")


def stroke_hidden():
    # Longer than the rope that steadies the stroke.
    drag(pixel(on_sphere(-0.3, -0.8, -0.2)), by=(150, 60))


def check_hidden():
    assert len(layer_to_write(owner().data).items) == 3, "a curve was drawn in a hidden overlay"
    assert not tool_state.DRAWING, "a stroke is under way in a hidden overlay"
    layer_to_write(owner().data).show = True


def check_shown():
    assert len(layer_to_write(owner().data).items) == 4, "the same stroke draws once the overlay is shown"
    print("CHOSEN: nothing is drawn nor taken in a hidden overlay")


def wait():
    pass


PAUSE = [wait] * 5
STEPS = [warm]
for step in (drag_two, check_two, drag_edit, check_edit, drag_esc, check_esc, drag_pinned, check_pinned, drag_hidden,
             draw_hidden, stroke_hidden, check_hidden, stroke_hidden, check_shown):
    STEPS += PAUSE + [step]


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("DRAG CHOSEN OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.15


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
