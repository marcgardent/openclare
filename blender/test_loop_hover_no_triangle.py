"""A mesh with faces whose shown shape has no triangle (a Mask modifier that
keeps nothing) is nothing to hover: the cursor of the Loops tool raises
nothing ("the mesh has no triangle" from the engine, in a loop at every
move of the mouse).

Run with (no screen needed):
scratch/blender-hidden.sh --factory-startup --enable-event-simulate \\
    --python-exit-code 1 --python blender/test_loop_hover_no_triangle.py"""

import os
import pathlib
import sys
import traceback

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import column, draw, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def step():
    from mathutils import Vector

    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
    ball = bpy.context.active_object
    draw.kept(bpy.context, ball, [tuple(Vector((-0.6 + 0.015 * k, -0.8, 0.3)).normalized()) for k in range(40)],
              False, (False, False), None, 0.02)
    layer_to_write(ball.data).active = 0
    ball.vertex_groups.new(name="none")
    mask = ball.modifiers.new("mask", "MASK")
    mask.vertex_group = "none"
    bpy.context.view_layer.update()
    assert len(ball.data.polygons) > 0
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)
        for mode in ("KEYBOARD", "EDIT", "SLIDE", "EXTRUDE", "SPLIT"):
            bpy.ops.object.openclare_loops_mode(mode=mode)
            for at in ((region.x + 100, region.y + 100), (region.x + 300, region.y + 200)):
                column.draw_cursor(at)
    print("HOVER NO TRIANGLE OK")


def run():
    try:
        step()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    sys.stdout.flush()
    os._exit(0)


bpy.app.timers.register(run, first_interval=3.0)
