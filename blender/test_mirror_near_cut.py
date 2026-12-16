"""`mirror.near_cut` called as the keyboard mode calls it: it answers whether
the cut of the mirror is near the mouse, and does not fail (a parameter once
shadowed the `pixels` module).

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_mirror_near_cut.py"""

import os
import pathlib
import sys
import traceback

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import pixels  # noqa: E402
from openclare.mesh_overlay import mirror, tool_state  # noqa: E402

openclare.register()


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def setup():
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


def check():
    window, area, region = view()
    owner = bpy.context.active_object
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.openclare_loops_mirror(axis="X")
        assert mirror.axis_of(owner) == 0
        rv3d = area.spaces.active.region_3d
        # The cut of an X mirror is the plane x = 0: its front side meets the
        # sphere at (0, -1, 0).
        at = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector((0.0, -1.0, 0.0)))
        on = (at.x, at.y)
        assert mirror.near_cut(bpy.context, owner, on, pixels.PICK) is True
        far = (at.x + 400.0, at.y)
        assert mirror.near_cut(bpy.context, owner, far, pixels.PICK) is False
    print("near_cut: on the cut true, far from it false")


STEPS = [setup, check]


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("MIRROR NEAR CUT OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.5


bpy.app.timers.register(run, first_interval=2.0)
