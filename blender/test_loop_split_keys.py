"""Y unpins or splits in every mode of the Loops tool, and the Split mode does
it with a pen (docs/MESH_OVERLAY.md SUP-09 and GES-03), driven by real events: an inner
point of a wavy curve chosen, Y pressed in the Draw mode, splits the curve
in two there; the pinned crossing of two curves, tapped in the Split mode,
is unpinned; an inner point tapped there splits its curve.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_split_keys.py"""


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
from openclare.mesh_overlay import draw, pins, selection, tool_state  # noqa: E402
from openclare.mesh_overlay.loops import layer_to_write  # noqa: E402

openclare.register()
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


def setup():
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5)
    ball = bpy.context.active_object
    marks = (False, False)
    # 0: a wavy arc on the front, several points; 1: a short upright arc
    # crossing it on the right.
    draw.kept(bpy.context, ball, [on_sphere(-0.7 + 0.014 * k, -0.8, 0.25 + 0.15 * math.sin(0.25 * k))
                                   for k in range(100)], False, marks, None, 0.01)
    draw.kept(bpy.context, ball, [on_sphere(0.45, -0.8, -0.2 + 0.01 * k) for k in range(80)], False, marks, None, 0.01)
    assert len(layer_to_write(ball.data).items[0].controls) >= 5, len(layer_to_write(ball.data).items[0].controls)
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


def ctrl_x(at):
    event("MOUSEMOVE", "NOTHING", at)
    event("LEFT_CTRL", "PRESS", at)
    event("X", "PRESS", at, ctrl=True)
    event("X", "RELEASE", at, ctrl=True)
    event("LEFT_CTRL", "RELEASE", at)


def owner():
    return bpy.context.active_object


def items():
    return layer_to_write(owner().data).items


def column_button(mode):
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        if tool_state.filter_for(mode) != tool_state.select_filter(bpy.context):
            bpy.ops.object.openclare_loops_filter(filter=tool_state.filter_for(mode))
        _, buttons = tool_state.column_layout(bpy.context, region)
    _, left, bottom, side = next(button for button in buttons if button[0] == mode)
    return region.x + int(left + side / 2), region.y + int(bottom + side / 2)


def warm_up():
    at = pixel((0.0, -1.0, 0.95))
    event("MOUSEMOVE", "NOTHING", at)
    event("ESC", "PRESS", at)
    event("ESC", "RELEASE", at)


def choose_inner():
    wave = items()[0]
    STATE["count"], STATE["loops"] = len(wave.controls), len(items())
    STATE["inner"] = inner = len(wave.controls) // 2
    click(pixel(tuple(wave.controls[inner].co)))


def draw_mode():
    assert selection.chosen(owner()) == {0: {STATE["inner"]}}, selection.chosen(owner())
    click(column_button(tool_state.MODES["DRAW"]))


def press_y_in_draw_mode():
    assert tool_state.loop_tool(bpy.context) == tool_state.MODES["DRAW"], tool_state.loop_tool(bpy.context)
    at = pixel((0.0, -1.0, 0.9))
    event("MOUSEMOVE", "NOTHING", at)
    event("Y", "PRESS", at)
    event("Y", "RELEASE", at)


def check_split():
    assert len(items()) == STATE["loops"] + 1, (len(items()), STATE["loops"])
    first, second = items()[0], items()[-1]
    assert len(first.controls) == STATE["inner"] + 1 and len(second.controls) == STATE["count"] - STATE["inner"]
    assert math.dist(first.controls[-1].co, second.controls[0].co) < 1e-6
    print("SPLIT: Y in the Draw mode split the curve in two at the point")


def pin_crossing():
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        pins.pin_inside(bpy.context, owner(), {}, [1, len(items()) - 1], lambda place: True)
    STATE["pinned"] = pinned = [(k, n) for k in range(len(items())) for n, c in enumerate(items()[k].controls)
                                if c.pin_kind]
    assert len(pinned) == 2, pinned
    click(column_button(tool_state.MODES["SPLIT"]))


def tap_pinned():
    assert tool_state.loop_tool(bpy.context) == tool_state.MODES["SPLIT"], tool_state.loop_tool(bpy.context)
    k, n = STATE["pinned"][1]
    STATE["loops"] = len(items())
    click(pixel(tuple(items()[k].controls[n].co)))


def check_unpinned():
    assert not any(c.pin_kind for loop in items() for c in loop.controls), "the pin went"
    assert len(items()) == STATE["loops"], "nothing split"
    print("SPLIT: a tap on the pinned point in the Split mode unpinned it")


def tap_inner():
    k = max(range(len(items())), key=lambda k: len(items()[k].controls))
    STATE["k"], STATE["count"], STATE["loops"] = k, len(items()[k].controls), len(items())
    assert STATE["count"] >= 3
    click(pixel(tuple(items()[k].controls[1].co)))


def check_tapped_split():
    assert len(items()) == STATE["loops"] + 1, (len(items()), STATE["loops"])
    assert len(items()[STATE["k"]].controls) == 2 and len(items()[-1].controls) == STATE["count"] - 1
    print("SPLIT: a tap on an inner point in the Split mode split its curve")


def wait():
    pass


PAUSE = [wait] * 6
STEPS = ([warm_up, wait, choose_inner] + PAUSE + [draw_mode] + PAUSE + [press_y_in_draw_mode, wait, check_split]
         + PAUSE + [pin_crossing] + PAUSE + [tap_pinned, wait, check_unpinned] + PAUSE + [tap_inner, wait,
                                                                                       check_tapped_split])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("SPLIT KEYS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
