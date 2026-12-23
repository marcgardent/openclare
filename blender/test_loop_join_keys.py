"""F and Ctrl P join two points in the modes of the Loops tool (docs/PINS.md
UC3, docs/MESH_OVERLAY.md CON-15 and GES-03), driven by real events: two ends of two
curves chosen in the keyboard mode, F pressed in the Pin mode, fuse the curves
into one; an end and an inner point of another curve, Ctrl P pressed in the
Draw mode, where F sets the radius of the snap,
complete the curve of the end with a new point there, pinned with the inner
point; in the Draw mode, a stroke held across a curve lights the pin it
would make before the release.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_join_keys.py"""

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
from openclare.mesh_overlay import draw, pin_cycles, selection, tool_state  # noqa: E402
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
    # 0, 1: two arcs on the front, their ends facing at x = 0.
    for side in (-1.0, 1.0):
        draw.kept(bpy.context, ball, [on_sphere(side * (0.6 - 0.013 * k), -0.8, 0.3) for k in range(40)], False,
                  marks, None, 0.02)
    # 2: a ring lower down, closed: points inside only; 3: an arc ending
    # above it.
    draw.kept(bpy.context, ball, [on_sphere(math.cos(a), math.sin(a), -0.3)
                                   for a in (2 * math.pi * k / 360 for k in range(360))], True, marks, None, 0.02)
    draw.kept(bpy.context, ball, [on_sphere(-0.3 + 0.004 * k, -0.9, 0.0) for k in range(60)], False, marks, None, 0.02)
    assert all(len(loop.controls) >= 2 for loop in layer_to_write(ball.data).items)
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


def key(kind, at, **keys):
    event("MOUSEMOVE", "NOTHING", at)
    event(kind, "PRESS", at, **keys)
    event(kind, "RELEASE", at, **keys)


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


def choose_ends():
    a, b = items()[0], items()[1]
    STATE["counts"] = (len(a.controls), len(b.controls), len(items()))
    click(pixel(tuple(a.controls[-1].co)))


def add_second_end():
    click(pixel(tuple(items()[1].controls[-1].co)), shift=True)
    event("LEFT_SHIFT", "RELEASE", pixel(tuple(items()[1].controls[-1].co)))


def pin_mode():
    assert selection.chosen(owner()) == {0: {len(items()[0].controls) - 1}, 1: {len(items()[1].controls) - 1}}, \
        selection.chosen(owner())
    click(column_button(tool_state.PIN))


def press_f_in_pin_mode():
    assert tool_state.loop_tool(bpy.context) == tool_state.PIN, tool_state.loop_tool(bpy.context)
    key("F", pixel((0.0, -1.0, 0.6)))


def check_fused():
    a, b, count = STATE["counts"]
    assert len(items()) == count - 1, (len(items()), count)
    assert len(items()[0].controls) == a + b and not any(c.pin_kind for c in items()[0].controls)
    print("JOIN: F in the Pin mode fused the two curves at their ends")


def back_to_keys():
    click(column_button(tool_state.PIN))


def choose_end_and_inner():
    # The arc's end (now loop 2) and an inner point of the ring (now loop 1).
    assert tool_state.loop_tool(bpy.context) == tool_state.LOOPS
    # Free points: the Points filter takes them, Pins would not (OUT-05).
    bpy.ops.object.openclare_loops_filter(filter="POINTS")
    arc = items()[2]
    STATE["arc"] = len(arc.controls)
    click(pixel(tuple(arc.controls[-1].co)))


def add_inner():
    ring = items()[1]
    front = min(range(len(ring.controls)), key=lambda n: ring.controls[n].co[1])
    STATE["inner"] = front
    at = pixel(tuple(ring.controls[front].co))
    click(at, shift=True)
    event("LEFT_SHIFT", "RELEASE", at)


def draw_mode():
    assert sum(len(p) for p in selection.chosen(owner()).values()) == 2, selection.chosen(owner())
    click(column_button("openclare.loop_draw"))


def press_ctrl_p_in_draw_mode():
    # In Draw Curve F sets the radius of the snap (radius.py): Ctrl P joins.
    assert tool_state.loop_tool(bpy.context) == "openclare.loop_draw", tool_state.loop_tool(bpy.context)
    at = pixel((0.0, -1.0, 0.6))
    event("LEFT_CTRL", "PRESS", at)
    key("P", at, ctrl=True)
    event("LEFT_CTRL", "RELEASE", at)


def stroke_ahead():
    # Draw mode: a stroke down across the ring, held before the release.
    STATE["loops"] = len(items())
    top, bottom = pixel(on_sphere(0.5, -0.8, -0.1)), pixel(on_sphere(0.5, -0.8, -0.5))
    STATE["bottom"] = bottom
    event("MOUSEMOVE", "NOTHING", top)
    event("LEFTMOUSE", "PRESS", top)
    for k in range(1, 41):
        event("MOUSEMOVE", "NOTHING", (top[0] + (bottom[0] - top[0]) * k // 40, top[1] + (bottom[1] - top[1]) * k // 40))


def check_ahead():
    stroke = next(op for op in tool_state.DRAWING if hasattr(op, "stroke"))
    ahead = getattr(stroke, "ahead", [])
    assert any(abs(place[2] - on_sphere(0.0, -1.0, -0.3)[2]) < 0.05 and word == "Pin" for place, word in ahead), ahead
    if os.environ.get("OPENCLARE_SHOT"):
        bpy.ops.screen.screenshot(filepath=os.environ["OPENCLARE_SHOT"])
    print("JOIN: the pin at the ring's crossing is lit before the release")
    event("LEFTMOUSE", "RELEASE", STATE["bottom"])


def stroke_to_ring():
    # A stroke stopped with the mouse on the ring: the head lags on the rope,
    # the pin is judged under the mouse.
    STATE["loops"] = len(items())
    ring = items()[1]
    STATE["target"] = target = tuple(ring.points[min(range(len(ring.points)),
                                                     key=lambda n: math.dist(ring.points[n].co, on_sphere(0.65, -0.75, -0.3)))].co)
    top, end = pixel(on_sphere(0.75, -0.6, 0.1)), pixel(target)
    STATE["end"] = end
    event("MOUSEMOVE", "NOTHING", top)
    event("LEFTMOUSE", "PRESS", top)
    for k in range(1, 31):
        event("MOUSEMOVE", "NOTHING", (top[0] + (end[0] - top[0]) * k // 30, top[1] + (end[1] - top[1]) * k // 30))


def check_under_mouse():
    stroke = next(op for op in tool_state.DRAWING if hasattr(op, "stroke"))
    head = stroke.stroke.points[-1]
    assert math.dist(head, STATE["target"]) > 0.03, "the head lags the mouse on the rope"
    lit = [(place, word) for place, word in stroke.ahead if math.dist(place, STATE["target"]) < 0.05]
    assert lit and lit[0][1] == "Pin", stroke.ahead
    print("JOIN: the pin is lit under the mouse, not at the head that lags")
    event("LEFTMOUSE", "RELEASE", STATE["end"])


def check_released_on_ring():
    assert len(items()) == STATE["loops"] + 1, (len(items()), STATE["loops"])
    found = pin_cycles.by_id(layer_to_write(owner().data))
    drawn = items()[-1]
    ends = [drawn.controls[0], drawn.controls[-1]]
    pinned = [c for c in ends if c.pin_kind and any(found[one][0] == 1 for one in pin_cycles.group_of(found, c.id))]
    assert pinned and math.dist(pinned[0].co, STATE["target"]) < 0.05, [tuple(c.co) for c in ends]
    print("JOIN: released there, the stroke went on to the mouse and is pinned to the ring")


def check_pinned():
    arc, ring = items()[2], items()[1]
    assert len(arc.controls) == STATE["arc"] + 1, (len(arc.controls), STATE["arc"])
    new = arc.controls[-1]
    inner = ring.controls[STATE["inner"]]
    assert new.pin_kind == pin_cycles.X and math.dist(new.co, inner.co) < 1e-5, (tuple(new.co), tuple(inner.co))
    print("JOIN: Ctrl P in the Draw mode completed the curve of the end and pinned it to the inner point")


def wait():
    pass


PAUSE = [wait] * 6
STEPS = ([warm_up, wait, choose_ends] + PAUSE + [add_second_end] + PAUSE + [pin_mode] + PAUSE
         + [press_f_in_pin_mode, wait, check_fused] + PAUSE + [back_to_keys] + PAUSE + [choose_end_and_inner] + PAUSE
         + [add_inner] + PAUSE + [draw_mode] + PAUSE + [press_ctrl_p_in_draw_mode, wait, check_pinned] + PAUSE
         + [stroke_ahead, wait, check_ahead] + PAUSE + [stroke_to_ring, wait, check_under_mouse, wait, wait,
                                                         check_released_on_ring])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("JOIN KEYS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
