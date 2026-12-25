"""On a result, the loops of its source are lines alone (docs/CURVE_EDITING.md,
CUR-11): the rows of quads along them are drawn while the source is the
active object, not while a result made from it is, its quads being of a
size of their own. The Loops tool is not the active one here, so the curves
are shown by the checkbox Curves of Openclare Inspect (docs/INSPECT.md,
INS-02).

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup --python-exit-code 1 --python blender/test_loop_result_lines.py"""

import os
import pathlib
import sys
import traceback

import bpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import draw, overlay  # noqa: E402
from openclare.remesh import rows_drawn  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
bpy.context.preferences.view.show_splash = False
STATE = {"rows": 0, "lines": 0}

DRAW_ROWS = rows_drawn.draw_rows


def counted_rows(*args, **kwargs):
    STATE["rows"] += 1
    return DRAW_ROWS(*args, **kwargs)


rows_drawn.draw_rows = counted_rows
LIFTED = overlay.lifted_towards


def counted_lines(points, matrix, *args):
    if tuple(matrix.translation) == tuple(STATE.get("result_at", (None,))):
        STATE["lines"] += 1
    return LIFTED(points, matrix, *args)


overlay.lifted_towards = counted_lines


def on_sphere(x, y, z):
    return tuple(Vector((x, y, z)).normalized())


def redraw():
    for area in bpy.context.window_manager.windows[0].screen.areas:
        area.tag_redraw()


def setup():
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.context.scene.openclare_inspect.curves = True
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    ball = bpy.context.active_object
    ball.openclare.project_enabled = True
    draw.kept(bpy.context, ball, [on_sphere(-0.6 + 0.03 * k, -0.8, 0.0) for k in range(40)], False,
              (False, False), None, 0.02)
    STATE["ball"] = ball
    redraw()


def source_active():
    redraw()


def check_source():
    assert STATE["rows"] > 0, "no row of quads drawn along the loop of the source"
    # A result, elsewhere so that its lines are told apart, made active.
    ball = STATE["ball"]
    result = bpy.data.objects.new("ball.quads", ball.data.copy())
    layer_to_write(result.data).items.clear()
    bpy.context.collection.objects.link(result)
    result.location = (3.0, 0.0, 0.0)
    result.openclare_source = ball
    bpy.context.view_layer.update()
    STATE["result_at"] = result.matrix_world.translation.copy()
    bpy.context.view_layer.objects.active = result
    STATE["rows"], STATE["lines"] = 0, 0
    redraw()


def check_result():
    assert STATE["lines"] > 0, "the loop not drawn as a line on the result"
    assert STATE["rows"] == 0, STATE["rows"]
    print(f"RESULT LINES: the loop drawn on the result ({STATE['lines']} lines), no row of quads")


def wait():
    redraw()


PAUSE = [wait] * 8
STEPS = [setup] + PAUSE + [source_active] + PAUSE + [check_source] + PAUSE + [check_result]


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("RESULT LINES OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.15


bpy.app.timers.register(run, first_interval=2.0)
