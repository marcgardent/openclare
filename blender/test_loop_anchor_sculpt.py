"""The loops anchored on the mesh follow a stroke of Sculpt Mode, while still
in it (docs/MESH_OVERLAY.md, SUI-01 and SUI-06).

A stroke moves the vertices of the mesh itself and tells Blender a change of
shading, not of geometry: the evaluated mesh keeps the shape from before the
stroke until Sculpt Mode is left. Only a real stroke shows it, so this test
opens a window and drags the Grab brush across a ring drawn on a sphere.

Run with `make addon-test-sculpt`, or (no screen needed, nothing shown on the
desktop; OPENCLARE_SHOT=<file.png> keeps a picture of the window at the end):
scripts/blender-hidden.sh --factory-startup \
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_anchor_sculpt.py"""

import math
import os
import pathlib
import sys
import traceback

import bpy
import numpy
from bpy_extras import view3d_utils
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import loops  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()

HEIGHT = 0.3  # of the ring drawn, on a sphere of radius 1
STATE = {}


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def setup():
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    ball = bpy.context.active_object
    radius = math.sqrt(1.0 - HEIGHT * HEIGHT)
    ring = [(radius * math.cos(a), radius * math.sin(a), HEIGHT) for a in (2 * math.pi * k / 180 for k in range(180))]
    loops.add(ball.data, ring, True, (False, False))
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()


def warm_up():
    window, _, region = view()
    x, y = region.x + 20, region.y + 20
    window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    window.event_simulate(type="ESC", value="PRESS", x=x, y=y)
    window.event_simulate(type="ESC", value="RELEASE", x=x, y=y)


def sculpt():
    ball = bpy.context.active_object
    loop = layer_to_write(ball.data).items[0]
    assert loop.anchored, "the timer did not anchor the loop"
    STATE["before"] = loops.points_of(loop).astype(numpy.float64)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.mode_set(mode="SCULPT")
        bpy.ops.brush.asset_activate(
            asset_library_type="ESSENTIALS",
            relative_asset_identifier="brushes/essentials_brushes-mesh_sculpt.blend/Brush/Grab",
        )
    settings = bpy.context.tool_settings.sculpt.unified_paint_settings
    settings.use_unified_size = True
    settings.size = 400  # pixels: a wide stroke


def press():
    """The Grab brush pressed on the front of the ring..."""
    window, area, region = view()
    start = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector((0.0, -math.sqrt(1 - HEIGHT**2), HEIGHT)))
    STATE["at"] = region.x + int(start.x), region.y + int(start.y)
    x, y = STATE["at"]
    window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    window.event_simulate(type="LEFTMOUSE", value="PRESS", x=x, y=y)


def drag():
    """... dragged down, a little at a time..."""
    window = view()[0]
    x, y = STATE["at"]
    STATE["at"] = x + 4, y - 6
    window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x + 4, y=y - 6)


def release():
    """... and let go."""
    x, y = STATE["at"]
    view()[0].event_simulate(type="LEFTMOUSE", value="RELEASE", x=x, y=y)


def wait():
    pass


def check():
    if os.environ.get("OPENCLARE_SHOT"):
        bpy.ops.screen.screenshot(filepath=os.environ["OPENCLARE_SHOT"])
    ball = bpy.context.active_object
    assert ball.mode == "SCULPT"
    mesh = ball.data
    positions = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", positions)
    positions = positions.reshape(-1, 3)
    sculpted = numpy.abs(numpy.linalg.norm(positions, axis=1) - 1.0).max()
    faces = [tuple(polygon.vertices) for polygon in mesh.polygons]
    tree = BVHTree.FromPolygons([tuple(p) for p in positions], faces)
    now = loops.points_of(layer_to_write(mesh).items[0]).astype(numpy.float64)
    moved = numpy.linalg.norm(now - STATE["before"], axis=1).max()
    gap = max(tree.find_nearest(tuple(point))[3] for point in now)
    print(f"ANCHOR sculpt: the sphere sculpted by {sculpted:.3f}, the ring moved by {moved:.3f}, at most {gap:.1e} off the sculpted surface")
    assert sculpted > 0.02, f"the stroke did not sculpt the sphere ({sculpted})"
    assert moved > 0.01, f"the ring did not follow the stroke ({moved})"
    assert gap < 1e-4, f"the ring is off the sculpted surface ({gap})"


STEPS = [warm_up, wait, sculpt, wait, press] + [drag] * 40 + [release] + [wait] * 20 + [check]


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("ANCHOR SCULPT OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.05


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
