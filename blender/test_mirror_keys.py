"""The mirror of the Loops tool (docs/MESH_OVERLAY.md DOM-24, rules M1 to M4) driven by
real events: the mirror turned on by its operator (the X of the header), the
curves drawn on +X; in the Draw mode, a stroke held across the cut lights
"Mirror" there before the release, and let go it is kept on +X, its end
pinned on the cut; a stroke pressed on -X, the side of the images, and kept
there makes nothing; drawn onto the side drawn on, it starts on the cut; from the end on the cut, a stroke to -X makes no new curve there;
in the keyboard mode, a point chosen and moved by G beyond the cut stops on
it and is pinned there; the side flipped, a stroke on -X is a curve; the
mirror turned off by the same button.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_mirror_keys.py"""

import os
import pathlib
import sys
import traceback

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import draw, mirror, selection, tool_state  # noqa: E402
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


def owner():
    return bpy.context.active_object


def items():
    return layer_to_write(owner().data).items


def setup():
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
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


def column_button(mode):
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        _, buttons = tool_state.column_layout(bpy.context, region)
    _, left, bottom, side = next(button for button in buttons if button[0] == mode)
    return region.x + int(left + side / 2), region.y + int(bottom + side / 2)


def warm_up():
    at = pixel((0.0, -1.0, 0.95))
    event("MOUSEMOVE", "NOTHING", at)
    event("ESC", "PRESS", at)
    event("ESC", "RELEASE", at)


def mirror_on():
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.openclare_loops_mirror(axis="X")
    assert mirror.axis_of(owner()) == 0, layer_to_write(owner().data).mirror
    assert mirror.drawn_side(owner()) == 1
    print("MIRROR: X turned on, drawn on +X")


def draw_mode():
    click(column_button("openclare.loop_draw"))


def stroke_across():
    assert tool_state.loop_tool(bpy.context) == "openclare.loop_draw", tool_state.loop_tool(bpy.context)
    start, end = pixel(on_sphere(0.6, -0.8, 0.3)), pixel(on_sphere(-0.5, -0.8, 0.3))
    STATE["end"] = end
    event("MOUSEMOVE", "NOTHING", start)
    event("LEFTMOUSE", "PRESS", start)
    for k in range(1, 51):
        event("MOUSEMOVE", "NOTHING", (start[0] + (end[0] - start[0]) * k // 50, start[1] + (end[1] - start[1]) * k // 50))


def check_lit():
    stroke = next(op for op in tool_state.DRAWING if hasattr(op, "stroke"))
    lit = [place for place, word in getattr(stroke, "ahead", []) if word == mirror.WORD]
    assert lit and abs(lit[0][0]) < 0.02, stroke.ahead
    shown = getattr(stroke, "shown", None)
    assert shown and all(point[0] >= -0.01 for points, _ in shown for point in points), "the ribbon goes beyond the cut"
    if os.environ.get("OPENCLARE_SHOT"):
        bpy.ops.screen.screenshot(filepath=os.environ["OPENCLARE_SHOT"])
    print("MIRROR: the cut is lit with 'Mirror' before the release, the ribbon stops there")
    event("LEFTMOUSE", "RELEASE", STATE["end"])


def check_drawn():
    assert len(items()) == 1, len(items())
    loop = items()[0]
    assert all(point[0] >= -2e-3 for point in (tuple(p.co) for p in loop.points)), "the loop crosses the cut"
    last = loop.controls[len(loop.controls) - 1]
    assert mirror.is_held(last, 0) and abs(last.co[0]) < 1e-5, tuple(last.co)
    print("MIRROR: the stroke let go is kept on +X, its end pinned on the cut")


def side_shown():
    """The cursor of Draw near the cut shows the side drawn on; on the
    other side, that no stroke starts there."""
    end = tuple(items()[0].controls[len(items()[0].controls) - 1].co)
    STATE["end0"] = end
    window, area, region = view()
    properties = draw.draw_tool_properties(bpy.context)
    with bpy.context.temp_override(window=window, area=area, region=region):
        def side(point):
            at = pixel(point)
            found = draw.mirror_side(bpy.context, owner(), (at[0] - region.x, at[1] - region.y))
            return None if found is None else found[1]

        left, right = side(on_sphere(-0.08, -1.0, -0.3)), side(on_sphere(0.08, -1.0, -0.3))
        on_end, far, far_left = side(end), side(on_sphere(0.9, -0.4, 0.0)), side(on_sphere(-0.9, -0.4, 0.0))
    assert (left, right, on_end, far, far_left) == (0, 1, 1, None, 0), (left, right, on_end, far, far_left)
    print("MIRROR: the cursor of Draw shows +X near the cut, and on -X that the stroke starts on +X")


def stroke_on_image():
    """A stroke pressed on -X, the side of the images."""
    start, end = pixel(on_sphere(-0.7, -0.6, -0.2)), pixel(on_sphere(-0.5, -0.8, -0.4))
    STATE["end"] = end
    event("MOUSEMOVE", "NOTHING", start)
    event("LEFTMOUSE", "PRESS", start)
    for k in range(1, 21):
        event("MOUSEMOVE", "NOTHING", (start[0] + (end[0] - start[0]) * k // 20, start[1] + (end[1] - start[1]) * k // 20))
    event("LEFTMOUSE", "RELEASE", end)


def check_nothing():
    assert len(items()) == 1, len(items())
    print("MIRROR: a stroke pressed on -X and kept there makes nothing")


def stroke_from_end():
    """A stroke pressed on the end held on the cut, drawn to the other side."""
    start, end = pixel(STATE["end0"]), pixel(on_sphere(-0.6, -0.8, 0.3))
    start = (start[0] + 4, start[1])
    STATE["end"] = end
    event("MOUSEMOVE", "NOTHING", start)
    event("LEFTMOUSE", "PRESS", start)
    for k in range(1, 51):
        event("MOUSEMOVE", "NOTHING", (start[0] + (end[0] - start[0]) * k // 50, start[1] + (end[1] - start[1]) * k // 50))


def check_across():
    stroke = next(op for op in tool_state.DRAWING if hasattr(op, "stroke"))
    assert stroke.taken is not None, "the stroke made a new loop on the side of the images"
    event("LEFTMOUSE", "RELEASE", STATE["end"])


def check_new_loop():
    assert len(items()) == 1, [[tuple(c.co) for c in loop.controls] for loop in items()]
    assert all(c.co[0] >= -1e-5 for c in items()[0].controls), "the loop crosses the cut"
    print("MIRROR: from an end on the cut, a stroke to -X makes no curve there")


def keys_mode():
    click(column_button("openclare.loop_draw"))


def choose_first():
    assert tool_state.loop_tool(bpy.context) == tool_state.LOOPS, tool_state.loop_tool(bpy.context)
    STATE["first"] = at = pixel(tuple(items()[0].controls[0].co))
    click(at)


def press_g():
    assert selection.chosen(owner()) == {0: {0}}, selection.chosen(owner())
    key("G", STATE["first"])


def move_beyond():
    to = pixel(on_sphere(-0.6, -0.8, 0.1))
    STATE["to"] = to
    for k in range(1, 21):
        at = STATE["first"]
        event("MOUSEMOVE", "NOTHING", (at[0] + (to[0] - at[0]) * k // 20, at[1] + (to[1] - at[1]) * k // 20))


def confirm():
    click(STATE["to"])


def check_moved():
    first = items()[0].controls[0]
    assert mirror.is_held(first, 0) and abs(first.co[0]) < 1e-5, tuple(first.co)
    print("MIRROR: G beyond the cut stops the point on it, pinned")


def flip():
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.openclare_loops_mirror_side()
    assert mirror.drawn_side(owner()) == -1, layer_to_write(owner().data).mirror_side
    print("MIRROR: the side flipped, drawn on -X")


def check_flipped():
    assert len(items()) == 2, len(items())
    assert all(c.co[0] <= 1e-5 for c in items()[1].controls), "the new loop is not on -X"
    print("MIRROR: flipped, a stroke on -X is a curve")


def stroke_into():
    """A stroke pressed on +X, now the side of the images, drawn onto -X."""
    start, end = pixel(on_sphere(0.6, -0.7, -0.35)), pixel(on_sphere(-0.6, -0.7, -0.35))
    STATE["end"] = end
    event("MOUSEMOVE", "NOTHING", start)
    event("LEFTMOUSE", "PRESS", start)
    for k in range(1, 41):
        event("MOUSEMOVE", "NOTHING", (start[0] + (end[0] - start[0]) * k // 40, start[1] + (end[1] - start[1]) * k // 40))
    event("LEFTMOUSE", "RELEASE", end)


def check_into():
    assert len(items()) == 3, len(items())
    loop = items()[2]
    assert all(c.co[0] <= 1e-5 for c in loop.controls), "the curve is not on -X"
    first = loop.controls[0]
    assert mirror.is_held(first, 0) and abs(first.co[0]) < 1e-5, tuple(first.co)
    assert loop.controls[len(loop.controls) - 1].co[0] < -0.3, "the curve does not reach the mouse"
    print("MIRROR: pressed on the side of the images, the stroke starts on the cut where the mouse crosses it")


def mirror_off():
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.openclare_loops_mirror(axis="X")
    assert mirror.axis_of(owner()) is None, layer_to_write(owner().data).mirror
    assert items()[0].controls[0].mirror_axis == 1, "the mirror pin was not kept"
    print("MIRROR: the same button turned it off, its pins kept")


def wait():
    pass


PAUSE = [wait] * 6
STEPS = ([warm_up, wait, mirror_on] + PAUSE + [draw_mode] + PAUSE + [stroke_across, wait, check_lit] + PAUSE
         + [check_drawn, side_shown] + PAUSE + [stroke_on_image] + PAUSE + [check_nothing]
         + [stroke_from_end, wait, check_across] + PAUSE
         + [check_new_loop, keys_mode] + PAUSE + [choose_first] + PAUSE + [press_g] + PAUSE + [move_beyond] + PAUSE
         + [confirm] + PAUSE + [check_moved, flip, draw_mode] + PAUSE + [stroke_on_image] + PAUSE
         + [check_flipped, stroke_into] + PAUSE + [check_into, mirror_off])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("MIRROR KEYS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
