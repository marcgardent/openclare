"""The gestures that filled the holes of the table of docs/MESH_OVERLAY.md (Shortcuts
and pen), driven by real events: the header's Extend and Subtract for a
pen; Ctrl I, L, Shift L, Ctrl L; Alt C; the Rotate button of the header;
the Extrude mode.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_pen_keys.py"""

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


def key(kind, at=None, **keys):
    at = at or pixel((0.0, -1.0, 0.9))
    event("MOUSEMOVE", "NOTHING", at)
    for name in keys:
        event({"ctrl": "LEFT_CTRL", "shift": "LEFT_SHIFT", "alt": "LEFT_ALT"}[name], "PRESS", at)
    event(kind, "PRESS", at, **keys)
    event(kind, "RELEASE", at, **keys)
    for name in keys:
        event({"ctrl": "LEFT_CTRL", "shift": "LEFT_SHIFT", "alt": "LEFT_ALT"}[name], "RELEASE", at)


def settings():
    return tool_state.active_tool(bpy.context).operator_properties("object.openclare_loops_select")


def wave_point(n):
    return pixel(tuple(items()[0].controls[n].co))


def extend_taps():
    settings().pen_mode = "EXTEND"
    click(wave_point(1))


def extend_second():
    click(wave_point(3))


def check_extended():
    assert selection.chosen(owner()) == {0: {1, 3}}, selection.chosen(owner())
    settings().pen_mode = "SUBTRACT"
    click(wave_point(1))


def check_subtracted():
    assert selection.chosen(owner()) == {0: {3}}, selection.chosen(owner())
    settings().pen_mode = "SET"
    print("PEN: Extend and Subtract in the header, taps add and take away")
    key("I", ctrl=True)


def check_inverted():
    found = selection.chosen(owner())
    assert 3 not in found.get(0, set()) and 1 in found[0] and found.get(1), found
    print("KEYS: Ctrl I inverted the choice")
    selection.choose(owner(), {})
    upright = items()[1]
    middle = tuple(upright.points[len(upright.points) // 2].co)
    STATE["line"] = pixel(middle)
    key("L", STATE["line"])


def check_l():
    assert selection.chosen(owner()) == {1: set(range(len(items()[1].controls)))}, selection.chosen(owner())
    key("L", STATE["line"], shift=True)


def check_shift_l():
    assert selection.chosen(owner()) == {}, selection.chosen(owner())
    selection.choose(owner(), {0: {2}})
    key("L", ctrl=True)


def check_ctrl_l():
    assert selection.chosen(owner()) == {0: set(range(len(items()[0].controls)))}, selection.chosen(owner())
    print("KEYS: L, Shift L and Ctrl L chose and took away whole loops")
    selection.choose(owner(), {0: {2}})
    key("C", alt=True)


def check_closed():
    assert items()[0].closed, "Alt C closed the loop"
    selection.choose(owner(), {0: {2}})
    key("C", alt=True)


def check_opened():
    assert not items()[0].closed, "Alt C opened it again"
    print("KEYS: Alt C closed the loop, then opened it")
    selection.choose(owner(), {0: {0, 1, 2, 3}})
    STATE["before"] = [tuple(items()[0].controls[n].co) for n in range(4)]
    window, area, _ = view()
    header = next(region for region in area.regions if region.type == "HEADER")
    with bpy.context.temp_override(window=window, area=area, region=header):
        assert bpy.ops.object.openclare_loops_transform_button("INVOKE_DEFAULT", kind="ROTATE") == {"RUNNING_MODAL"}


def turn():
    middle = wave_point(2)
    for k in range(1, 11):
        event("MOUSEMOVE", "NOTHING", (middle[0] + 60 - 3 * k, middle[1] + 6 * k))


def keep():
    at = wave_point(2)
    event("LEFTMOUSE", "PRESS", (at[0] + 30, at[1] + 60))
    event("LEFTMOUSE", "RELEASE", (at[0] + 30, at[1] + 60))


def check_turned():
    after = [tuple(items()[0].controls[n].co) for n in range(4)]
    assert max(math.dist(a, b) for a, b in zip(after, STATE["before"])) > 0.02, "the points turned"
    print("PEN: the Rotate button of the header turned the points chosen, a tap kept it")
    selection.choose(owner(), {})
    click(column_button(tool_state.MODES["EXTRUDE"]))


def tap_end():
    assert tool_state.loop_tool(bpy.context) == tool_state.MODES["EXTRUDE"], tool_state.loop_tool(bpy.context)
    upright = items()[1]
    STATE["count"] = len(upright.controls)
    click(pixel(tuple(upright.controls[-1].co)))


def tap_beyond():
    assert selection.chosen(owner()) == {1: {STATE["count"] - 1}}, selection.chosen(owner())
    click(pixel(on_sphere(0.45, -0.75, 0.75)))


def tap_further():
    assert len(items()[1].controls) == STATE["count"] + 1, (len(items()[1].controls), STATE["count"])
    click(pixel(on_sphere(0.3, -0.7, 0.85)))


def check_extruded():
    assert len(items()[1].controls) == STATE["count"] + 2, (len(items()[1].controls), STATE["count"])
    print("PEN: the Extrude mode chose an end with a tap, then each tap went on from it")


def wait():
    pass


PAUSE = [wait] * 4
STEPS = ([warm_up, wait, extend_taps] + PAUSE + [extend_second] + PAUSE + [check_extended] + PAUSE
         + [check_subtracted] + PAUSE + [check_inverted] + PAUSE + [check_l] + PAUSE + [check_shift_l] + PAUSE
         + [check_ctrl_l] + PAUSE + [check_closed] + PAUSE + [check_opened] + PAUSE + [turn] + PAUSE + [keep]
         + PAUSE + [check_turned] + PAUSE + [tap_end] + PAUSE + [tap_beyond] + PAUSE + [tap_further] + PAUSE
         + [check_extruded])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("PEN KEYS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
