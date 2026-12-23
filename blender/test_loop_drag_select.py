"""What a drag deforms is what is selected (docs/MESH_OVERLAY.md SEL-03), driven by real
events: a curve dragged by its line is taken whole, a point dragged is taken
alone in Points and with its curve in Curves, in the Select tool and in Edit
Loop; a drag of what is selected already keeps the choice, as a tweak.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_drag_select.py"""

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
from openclare.mesh_overlay import draw, selection, tool_state  # noqa: E402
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


def drag(start):
    """A press at `start`, moved up 30 pixels in steps, and let go."""
    event("MOUSEMOVE", "NOTHING", start)
    event("LEFTMOUSE", "PRESS", start)
    for t in range(1, 11):
        event("MOUSEMOVE", "NOTHING", (start[0], start[1] + 3 * t))
    event("LEFTMOUSE", "RELEASE", (start[0], start[1] + 30))


def control(k, n=None):
    """A control point of loop `k`: the one nearest its middle, or `n`."""
    loop = layer_to_write(owner().data).items[k]
    if n is None:
        n = min(range(len(loop.controls)), key=lambda m: abs(loop.controls[m].co[0]))
    return n, pixel(tuple(loop.controls[n].co))


def on_line(k):
    """A place of the line of loop `k`, the farthest on screen from its
    control points, so that a press there takes the line."""
    loop = layer_to_write(owner().data).items[k]
    points = [pixel(tuple(c.co)) for c in loop.controls]
    return max((pixel(tuple(p.co)) for p in loop.points),
               key=lambda at: min(math.dist(at, p) for p in points))


def whole(k):
    return set(range(len(layer_to_write(owner().data).items[k].controls)))


def chosen():
    return selection.chosen(owner())


def warm():
    key("ESC")


def points_click():
    assert tool_state.select_filter(bpy.context) == "POINTS"
    n, at = control(0)
    STATE["n0"] = n
    event("MOUSEMOVE", "NOTHING", at)
    event("LEFTMOUSE", "PRESS", at)
    event("LEFTMOUSE", "RELEASE", at)


def drag_line():
    assert chosen() == {0: {STATE["n0"]}}, chosen()
    STATE["before"] = [tuple(p.co) for p in layer_to_write(owner().data).items[1].points]
    drag(on_line(1))


def check_line():
    after = [tuple(p.co) for p in layer_to_write(owner().data).items[1].points]
    assert after != STATE["before"], "the line dragged did not move"
    assert chosen() == {1: whole(1)}, chosen()
    assert layer_to_write(owner().data).active == 1
    print("DRAG: Points, the curve dragged by its line is the one selected, whole")
    n, at = control(0)
    STATE["n0"] = n
    drag(at)


def check_point():
    assert chosen() == {0: {STATE["n0"]}}, chosen()
    assert layer_to_write(owner().data).active == 0
    print("DRAG: Points, the point dragged is the one selected, alone")
    # Everything selected, then a drag of one point: the choice stays.
    key("A")


def drag_chosen():
    assert chosen() == {0: whole(0), 1: whole(1)}, chosen()
    drag(control(1)[1])


def check_kept():
    assert chosen() == {0: whole(0), 1: whole(1)}, chosen()
    print("DRAG: a drag of what is selected keeps the choice")
    key("TWO")


def curves_drag():
    assert tool_state.select_filter(bpy.context) == "CURVES"
    selection.choose(owner(), {1: {0}})
    drag(control(0)[1])


def check_curves_point():
    assert chosen() == {0: whole(0)}, chosen()
    print("DRAG: Curves, a point dragged takes its curve whole")
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.openclare_loops_mode(mode="EDIT")
    assert tool_state.loop_tool(bpy.context) == "openclare.loop_edit", tool_state.loop_tool(bpy.context)


def edit_drag():
    drag(on_line(1))


def check_edit():
    assert chosen() == {1: whole(1)}, chosen()
    print("DRAG: Edit Loop, the curve dragged is the one selected")


def wait():
    pass


PAUSE = [wait] * 5
STEPS = ([warm] + PAUSE + [points_click] + PAUSE + [drag_line] + PAUSE + [check_line] + PAUSE + [check_point]
         + PAUSE + [drag_chosen] + PAUSE + [check_kept] + PAUSE + [curves_drag] + PAUSE + [check_curves_point]
         + PAUSE + [edit_drag] + PAUSE + [check_edit])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("DRAG SELECT OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.15


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
