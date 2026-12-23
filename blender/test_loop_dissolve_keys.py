"""Ctrl+X dissolves the points chosen in every mode of the Loops tool
(docs/MESH_OVERLAY.md SUP-05 and GES-03), driven by real events: an inner point of a
wavy curve chosen in the keyboard mode, Ctrl+X pressed in the Draw mode,
leaves the curve with one point fewer and its line where it was; X, in the
same place, would have cut it in two: X in the Slide mode does. A pinned
point dissolved in the Edit mode takes its pin with it: the point of the
other curve stays, free. The Delete Point mode, for a pen: a click
dissolves, or deletes with Delete set in its header.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_dissolve_keys.py"""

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
from openclare.mesh_overlay import draw, pin_cycles, pins, selection, tool_state  # noqa: E402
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
    STATE["wave"] = [tuple(c.co) for c in wave.controls]
    STATE["line"] = [tuple(p.co) for p in wave.points]
    STATE["inner"] = inner = len(wave.controls) // 2
    click(pixel(tuple(wave.controls[inner].co)))


def draw_mode():
    assert selection.chosen(owner()) == {0: {STATE["inner"]}}, selection.chosen(owner())
    click(column_button(tool_state.MODES["DRAW"]))


def press_ctrl_x_in_draw_mode():
    assert tool_state.loop_tool(bpy.context) == tool_state.MODES["DRAW"], tool_state.loop_tool(bpy.context)
    ctrl_x(pixel((0.0, -1.0, 0.9)))


def check_dissolved():
    wave = items()[0]
    before = STATE["wave"]
    assert len(wave.controls) == len(before) - 1, (len(wave.controls), len(before))
    left = [tuple(c.co) for c in wave.controls]
    kept = before[:STATE["inner"]] + before[STATE["inner"] + 1:]
    moved = max(math.dist(a, b) for a, b in zip(left, kept))
    assert moved < 1e-4, ("the other points stay where they were", moved)
    old = STATE["line"]
    gap = max(min(math.dist(point, other) for other in old) for point in (tuple(p.co) for p in wave.points))
    assert gap < 0.02, gap
    print("DISSOLVE: Ctrl+X in the Draw mode took a point away, the line kept within", round(gap, 4))


def pin_crossing():
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        pins.pin_inside(bpy.context, owner(), {}, [0, 1], lambda place: True)
    found = pin_cycles.by_id(layer_to_write(owner().data))
    pinned = {k: [n for n, c in enumerate(items()[k].controls) if c.pin_kind] for k in (0, 1)}
    assert pinned[0] and pinned[1], pinned
    STATE["pinned"] = pinned
    STATE["upright"] = len(items()[1].controls)
    STATE["waved"] = len(items()[0].controls)
    assert found


def edit_mode():
    click(column_button(tool_state.MODES["EDIT"]))


def choose_pinned():
    assert tool_state.loop_tool(bpy.context) == tool_state.MODES["EDIT"], tool_state.loop_tool(bpy.context)
    selection.choose(owner(), {1: {STATE["pinned"][1][0]}})


def press_ctrl_x_in_edit_mode():
    ctrl_x(pixel((0.0, -1.0, 0.9)))


def check_pin_gone():
    assert len(items()[1].controls) == STATE["upright"] - 1, (len(items()[1].controls), STATE["upright"])
    assert not any(c.pin_kind for k in (0, 1) for c in items()[k].controls), "the pin went with its point"
    assert len(items()[0].controls) == STATE["waved"], "the point of the other curve stays"
    print("DISSOLVE: Ctrl+X in the Edit mode took a pinned point away, its pin with it")


def tool_settings():
    return tool_state.active_tool(bpy.context).operator_properties("object.openclare_loop_edit")


def longest():
    return max(range(len(items())), key=lambda k: len(items()[k].controls))


def slide_mode():
    k = longest()
    STATE["k"], STATE["count"], STATE["loops"] = k, len(items()[k].controls), len(items())
    selection.choose(owner(), {k: {STATE["count"] // 2}})
    click(column_button(tool_state.MODES["SLIDE"]))


def press_x_in_slide_mode():
    assert tool_state.loop_tool(bpy.context) == tool_state.MODES["SLIDE"], tool_state.loop_tool(bpy.context)
    key = pixel((0.0, -1.0, 0.9))
    event("MOUSEMOVE", "NOTHING", key)
    event("X", "PRESS", key)
    event("X", "RELEASE", key)


def check_cut():
    count, inner = STATE["count"], STATE["count"] // 2
    assert len(items()) == STATE["loops"] + 1, (len(items()), STATE["loops"])
    first, second = items()[STATE["k"]], items()[-1]
    assert (len(first.controls), len(second.controls)) == (inner, count - inner - 1), (
        len(first.controls), len(second.controls), count)
    assert not first.closed and not second.closed
    print("DELETE: X in the Slide mode cut the curve in two at the point")


def dissolve_mode():
    click(column_button(tool_state.MODES["DISSOLVE"]))


def remove_mode():
    click(column_button(tool_state.MODES["REMOVE"]))


def click_dissolve():
    assert tool_state.loop_tool(bpy.context) == tool_state.MODES["DISSOLVE"], tool_state.loop_tool(bpy.context)
    k = longest()
    STATE["k"], STATE["count"], STATE["loops"] = k, len(items()[k].controls), len(items())
    click(pixel(tuple(items()[k].controls[1].co)))


def check_dissolve_click():
    assert len(items()) == STATE["loops"] and len(items()[STATE["k"]].controls) == STATE["count"] - 1
    print("DISSOLVE: a click of Dissolve Point took the point away, the loop whole")


def click_delete():
    assert tool_state.loop_tool(bpy.context) == tool_state.MODES["REMOVE"], tool_state.loop_tool(bpy.context)
    k = longest()
    STATE["k"], STATE["count"], STATE["loops"] = k, len(items()[k].controls), len(items())
    assert STATE["count"] >= 5, STATE["count"]
    click(pixel(tuple(items()[k].controls[2].co)))


def check_delete_click():
    assert len(items()) == STATE["loops"] + 1, (len(items()), STATE["loops"])
    assert len(items()[STATE["k"]].controls) == 2 and len(items()[-1].controls) == STATE["count"] - 3
    print("DELETE: a click of Delete Point cut the loop at the point")


def wait():
    pass


PAUSE = [wait] * 6
STEPS = ([warm_up, wait, choose_inner] + PAUSE + [draw_mode] + PAUSE
         + [press_ctrl_x_in_draw_mode, wait, check_dissolved] + PAUSE + [pin_crossing] + PAUSE + [edit_mode] + PAUSE
         + [choose_pinned, press_ctrl_x_in_edit_mode, wait, check_pin_gone] + PAUSE + [slide_mode] + PAUSE
         + [press_x_in_slide_mode, wait, check_cut] + PAUSE + [dissolve_mode] + PAUSE + [click_dissolve, wait,
                                                                                       check_dissolve_click]
         + PAUSE + [remove_mode] + PAUSE + [click_delete, wait, check_delete_click])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("DISSOLVE KEYS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
