"""The modes of the Loops tool that act on a click (Split, Extrude, Delete)
own a drag too, driven by real events: a drag in them moves nothing, not the
mesh (Blender's own drag of the object) nor its curves; and their points are
drawn, as in the other modes on points.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_click_modes.py"""

import os
import pathlib
import sys
import traceback

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import draw, edit, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
STATE = {}
MODES = (tool_state.SPLIT, tool_state.EXTRUDE, "openclare.loop_delete")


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


def setup():
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    ball = bpy.context.active_object
    draw.kept(bpy.context, ball, [on_sphere(-0.6 + 0.015 * k, -0.8, 0.3) for k in range(40)], False,
              (False, False), None, 0.02)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def click(at):
    event("MOUSEMOVE", "NOTHING", at)
    event("LEFTMOUSE", "PRESS", at)
    event("LEFTMOUSE", "RELEASE", at)


def drag(start, end):
    def step():
        event("MOUSEMOVE", "NOTHING", start)
        event("LEFTMOUSE", "PRESS", start)
        for t in range(1, 11):
            at = (start[0] + (end[0] - start[0]) * t // 10, start[1] + (end[1] - start[1]) * t // 10)
            event("MOUSEMOVE", "NOTHING", at)
    return step


def release(end):
    def step():
        event("LEFTMOUSE", "RELEASE", end)
    return step


def items():
    return layer_to_write(bpy.context.active_object.data).items


def snapshot():
    owner = bpy.context.active_object
    return (owner.name, tuple(owner.location), owner.select_get(),
            [[tuple(control.co) for control in loop.controls] for loop in items()])


def column_button(mode):
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        if tool_state.filter_for(mode) != tool_state.select_filter(bpy.context):
            bpy.ops.object.openclare_loops_filter(filter=tool_state.filter_for(mode))
        _, buttons = tool_state.column_layout(bpy.context, region)
    _, left, bottom, side = next(button for button in buttons if button[0] == mode)
    return region.x + int(left + side / 2), region.y + int(bottom + side / 2)


def warm_up():
    event("ESC", "PRESS", pixel((0.0, -1.0, 0.95)))
    event("ESC", "RELEASE", pixel((0.0, -1.0, 0.95)))


def pick(mode):
    def step():
        # A mode clicked again goes back to the keys: clicked only once.
        if tool_state.loop_tool(bpy.context) != mode:
            click(column_button(mode))
    return step


def before(mode):
    def step():
        assert tool_state.loop_tool(bpy.context) == mode, (tool_state.loop_tool(bpy.context), mode)
        assert edit.shows_points(mode) == (mode != "openclare.loop_delete"), f"{mode}: its points are not drawn"
        STATE["before"] = snapshot()
    return step


def after(mode):
    def step():
        now = snapshot()
        assert now == STATE["before"], (mode, STATE["before"][:3], now[:3])
        print(f"CLICK MODES: a drag in {mode} moved nothing, its points drawn")
    return step


def wait():
    pass


PAUSE = [wait] * 5


def steps():
    out = [warm_up] + PAUSE
    # From a point of the curve, then from the mesh away from any curve.
    for mode in MODES:
        for start in (on_sphere(-0.3, -0.8, 0.3), on_sphere(0.2, -0.9, -0.4)):
            end = on_sphere(0.5, -0.7, -0.2)
            out += [pick(mode)] + PAUSE + [before(mode)]
            out += [lambda start=start, end=end: drag(pixel(start), pixel(end))()] + PAUSE
            out += [lambda end=end: release(pixel(end))()] + PAUSE + [after(mode)]
        # A click off the curves, in the mesh or beside it, keeps it chosen
        # (Extrude puts a point there).
        for place in (on_sphere(0.2, -0.9, -0.4), (2.5, -1.0, 0.0)) if mode != tool_state.EXTRUDE else ():
            out += [before(mode), lambda place=place: click(pixel(place))] + PAUSE + [after(mode)]
    return out


STEPS = steps()


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("CLICK MODES OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
