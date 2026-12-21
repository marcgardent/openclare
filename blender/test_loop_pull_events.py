"""Pull to Hard Edges driven by real events (blender/openclare/mesh_overlay/pull.py):
the mode picked in the column of the Draw on Mesh tool, a stroke of the
brush along the top edge of a cube pulls a curve drawn below it up onto
that edge; a second stroke given up with Esc leaves the curve as it was.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_pull_events.py"""

import os
import pathlib
import sys
import traceback

import bmesh
import bpy
import numpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import column, draw, loops, pull, tool_state  # noqa: E402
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


def owner():
    return bpy.context.active_object


def line():
    return loops.points_of(layer_to_write(owner().data).items[0]).astype(float)


def setup():
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    mesh = bpy.data.meshes.new("Cube")
    made = bmesh.new()
    bmesh.ops.create_cube(made, size=2.0)
    bmesh.ops.subdivide_edges(made, edges=made.edges[:], cuts=7, use_grid_fill=True)
    made.to_mesh(mesh)
    made.free()
    cube = bpy.data.objects.new("Cube", mesh)
    bpy.context.collection.objects.link(cube)
    bpy.context.view_layer.objects.active = cube
    cube.select_set(True)
    bpy.context.view_layer.update()
    # On the front face, below its top edge.
    draw.kept(bpy.context, cube, [(float(x), -1.0, 0.75) for x in numpy.linspace(-0.8, 0.8, 81)], False,
              (False, False), None, 0.01)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)
        column.set_mode(bpy.context, pull.MODE)


def event(kind, value, at):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1])


def wait():
    pass


def press():
    assert tool_state.loop_tool(bpy.context) == pull.MODE, tool_state.loop_tool(bpy.context)
    # A brush 0.4 across on the cube as the view shows it, at full strength.
    properties = pull.tool_properties(bpy.context)
    a, b = pixel((0.0, -1.0, 0.5)), pixel((0.0, -1.0, 0.9))
    properties.radius, properties.strength = float(abs(b[1] - a[1])), 1.0
    STATE["before"] = line()
    at = pixel((-0.3, -1.0, 0.92))
    event("MOUSEMOVE", "NOTHING", at)
    event("LEFTMOUSE", "PRESS", at)


def drag(x):
    return lambda: event("MOUSEMOVE", "NOTHING", pixel((x, -1.0, 0.92)))


def release():
    event("LEFTMOUSE", "RELEASE", pixel((0.3, -1.0, 0.92)))


def check_pulled():
    after = line()
    middle = after[numpy.abs(after[:, 0]) < 0.2]
    assert len(middle) and numpy.abs(middle[:, 2] - 1.0).max() < 0.03, numpy.abs(middle[:, 2] - 1.0).max()
    ends = after[numpy.abs(after[:, 0]) > 0.75]
    assert numpy.abs(ends[:, 2] - 0.75).max() < 0.01, numpy.abs(ends[:, 2] - 0.75).max()
    STATE["pulled"] = after
    print("PULL EVENTS: a stroke of the brush along the edge pulled the curve onto it, its ends left")


def press_again():
    at = pixel((0.55, -1.0, 0.85))
    event("MOUSEMOVE", "NOTHING", at)
    event("LEFTMOUSE", "PRESS", at)


def move_again():
    event("MOUSEMOVE", "NOTHING", pixel((0.62, -1.0, 0.85)))


def escape():
    now = line()
    assert now.shape != STATE["pulled"].shape or numpy.abs(now - STATE["pulled"]).max() > 1e-3, \
        "the second stroke moved nothing"
    event("ESC", "PRESS", pixel((0.6, -1.0, 0.85)))


def check_put_back():
    now = line()
    assert now.shape == STATE["pulled"].shape and numpy.abs(now - STATE["pulled"]).max() < 1e-6
    print("PULL EVENTS: Esc put the curve back")


PAUSE = [wait] * 4
STEPS = ([wait] + PAUSE + [press] + PAUSE + [drag(x) for x in numpy.linspace(-0.25, 0.3, 12) for _ in (0, 1)]
         + [release] + PAUSE + [check_pulled, press_again] + PAUSE + [move_again] + PAUSE + [escape]
         + PAUSE + [check_put_back])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("PULL EVENTS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.15


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
