"""F sets the radius of the circle round the mouse, driven by real events
(blender/openclare/mesh_overlay/radius.py): in Draw Curve that of the snap,
in Pull to Hard Edges that of the brush. The mouse moved away from the
centre makes the circle larger, a click keeps it; Esc puts it back.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_loop_radius_events.py"""

import os
import pathlib
import sys
import traceback

import bmesh
import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import column, draw, pull, tool_state  # noqa: E402

openclare.register()
bpy.context.preferences.view.show_splash = False
STATE = {}


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def centre():
    _, _, region = view()
    return region.x + region.width // 2, region.y + region.height // 2


def event(kind, value, at):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1])


def setup():
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    mesh = bpy.data.meshes.new("Cube")
    made = bmesh.new()
    bmesh.ops.create_cube(made, size=2.0)
    made.to_mesh(mesh)
    made.free()
    cube = bpy.data.objects.new("Cube", mesh)
    bpy.context.collection.objects.link(cube)
    bpy.context.view_layer.objects.active = cube
    cube.select_set(True)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)
        column.set_mode(bpy.context, draw.OPENCLARE_TL_loop_draw.bl_idname)


def setting():
    if tool_state.loop_tool(bpy.context) == pull.MODE:
        return pull.tool_properties(bpy.context).radius
    return draw.draw_tool_properties(bpy.context).snap_radius


def press_f():
    STATE["before"] = setting()
    at = centre()
    event("MOUSEMOVE", "NOTHING", at)
    event("F", "PRESS", at)
    event("F", "RELEASE", at)


def widen():
    x, y = centre()
    # The circle stays where it was, its centre a radius left of the mouse:
    # 30 pixels more to the right, 30 pixels more of radius.
    event("MOUSEMOVE", "NOTHING", (x + 30, y))


def click():
    event("LEFTMOUSE", "PRESS", (centre()[0] + 30, centre()[1]))
    event("LEFTMOUSE", "RELEASE", (centre()[0] + 30, centre()[1]))


def escape():
    event("ESC", "PRESS", (centre()[0] + 30, centre()[1]))


def check_widened(name):
    def check():
        now = setting()
        assert abs(now - (STATE["before"] + 30.0)) < 1.5, (name, STATE["before"], now)
        print(f"RADIUS EVENTS: F then the mouse took the radius of {name} from {STATE['before']:.0f} to {now:.0f}")
    return check


def check_kept():
    assert abs(setting() - STATE["before"]) < 1e-6, (STATE["before"], setting())
    print("RADIUS EVENTS: Esc put the radius back")


def to_pull():
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        column.set_mode(bpy.context, pull.MODE)
    assert tool_state.loop_tool(bpy.context) == pull.MODE


def wait():
    pass


def shot(name):
    def take():
        folder = os.environ.get("RADIUS_SHOTS")
        if folder:
            window, area, region = view()
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.screen.screenshot_area(filepath=os.path.join(folder, name + ".png"))
    return take


PAUSE = [wait] * 4
STEPS = ([wait] + PAUSE + [press_f] + PAUSE + [widen] + PAUSE + [click] + PAUSE + [check_widened("the snap")]
         + [press_f] + PAUSE + [widen] + PAUSE + [escape] + PAUSE + [check_kept]
         + [to_pull, lambda: event("MOUSEMOVE", "NOTHING", centre())] + PAUSE + [shot("pull_hover"), press_f] + PAUSE
         + [widen] + PAUSE + [shot("pull_f"), click] + PAUSE + [check_widened("the brush")])


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("RADIUS EVENTS OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.15


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
