"""No mode of the Loops tool has a key of its own (docs/MESH_OVERLAY.md GES-04), driven by
real events: in the Draw mode, R, V, E, S and F no longer switch a snap nor
set its radius (the header does); in the Edit mode, E no longer switches the
Edge Snap but extrudes, as in every mode: E then a click grows the curve of
the end chosen by a point.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_mode_keys.py"""

import os
import pathlib
import sys
import traceback

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import draw, edit, selection, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
STATE = {}
DRAW, EDIT = "openclare.loop_draw", "openclare.loop_edit"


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
    # An arc on the front, its end at x = 0.
    draw.kept(bpy.context, ball, [on_sphere(-0.6 + 0.015 * k, -0.8, 0.3) for k in range(40)], False,
              (False, False), None, 0.02)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


def event(kind, value, at, **keys):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1], **keys)


def click(at, **keys):
    event("MOUSEMOVE", "NOTHING", at)
    event("LEFTMOUSE", "PRESS", at, **keys)
    event("LEFTMOUSE", "RELEASE", at, **keys)


def key(kind, at):
    event("MOUSEMOVE", "NOTHING", at)
    event(kind, "PRESS", at)
    event(kind, "RELEASE", at)


def items():
    return layer_to_write(bpy.context.active_object.data).items


def column_button(mode):
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        if tool_state.filter_for(mode) != tool_state.select_filter(bpy.context):
            bpy.ops.object.openclare_loops_filter(filter=tool_state.filter_for(mode))
        _, buttons = tool_state.column_layout(bpy.context, region)
    _, left, bottom, side = next(button for button in buttons if button[0] == mode)
    return region.x + int(left + side / 2), region.y + int(bottom + side / 2)


def warm_up():
    key("ESC", pixel((0.0, -1.0, 0.95)))


def choose_end():
    STATE["count"] = len(items()[0].controls)
    click(pixel(tuple(items()[0].controls[-1].co)))


def draw_mode():
    assert selection.chosen(bpy.context.active_object) == {0: {STATE["count"] - 1}}, \
        selection.chosen(bpy.context.active_object)
    click(column_button(DRAW))


def snap_keys_in_draw():
    assert tool_state.loop_tool(bpy.context) == DRAW, tool_state.loop_tool(bpy.context)
    properties = draw.draw_tool_properties(bpy.context)
    STATE["draw"] = (properties.edge_snap, properties.snap_radius)


def press(kind):
    # The key starts what it does on the curves (a rotation, a menu, an
    # extrusion, a scale, in Draw the radius of the snap), and Esc gives it up.
    def step():
        at = pixel(on_sphere(0.3, -0.9, 0.0))
        key(kind, at)
        key("ESC", at)
    return step


def check_draw():
    properties = draw.draw_tool_properties(bpy.context)
    assert (properties.edge_snap, properties.snap_radius) == STATE["draw"], (properties.edge_snap, properties.snap_radius)
    # E then Esc keeps the point extruded, where it was, as Blender's does.
    STATE["count"] = len(items()[0].controls)
    print("MODE KEYS: R, V, E, S and F leave the snap of Draw as the header set it")


def edit_mode():
    click(column_button(EDIT))


def extrude_in_edit():
    assert tool_state.loop_tool(bpy.context) == EDIT, tool_state.loop_tool(bpy.context)
    STATE["edge_snap"] = edit.edit_tool_properties(bpy.context).edge_snap
    end = pixel(tuple(items()[0].controls[-1].co))
    click(end)
    key("E", end)
    event("MOUSEMOVE", "NOTHING", pixel(on_sphere(0.35, -0.85, 0.3)))


def click_extruded():
    click(pixel(on_sphere(0.4, -0.85, 0.3)))


def check_edit():
    assert edit.edit_tool_properties(bpy.context).edge_snap == STATE["edge_snap"]
    assert len(items()[0].controls) == STATE["count"] + 1, (len(items()[0].controls), STATE["count"])
    print("MODE KEYS: E in Edit extruded the end, its Edge Snap left as it was")


def wait():
    pass


PAUSE = [wait] * 6
STEPS = ([warm_up, wait, choose_end] + PAUSE + [draw_mode] + PAUSE + [snap_keys_in_draw]
         + [step for kind in ("R", "V", "E", "S", "F") for step in [press(kind)] + PAUSE] + [check_draw]
         + PAUSE + [edit_mode] + PAUSE + [extrude_in_edit] + PAUSE + [click_extruded] + PAUSE + [check_edit])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("MODE KEYS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
