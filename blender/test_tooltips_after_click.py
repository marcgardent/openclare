"""The tooltips of the Draw on Mesh column stay after a press that does
nothing: a click off the mesh in Draw Curve, and one with no mesh to draw
on. Such a press used to leave its operator among the running ones
(`tool_state.DRAWING`), and the column showed no tooltip, nor the tools
their cursor, for the rest of the session. An operator that ended without
taking itself out is dropped too (`tool_state.drawing`).

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_tooltips_after_click.py"""

import os
import pathlib
import sys
import traceback

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import column, tool_state  # noqa: E402

openclare.register()


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def pixel(point):
    _, area, region = view()
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(point))
    return region.x + int(round(at.x)), region.y + int(round(at.y))


def event(kind, value, at):
    view()[0].event_simulate(type=kind, value=value, x=at[0], y=at[1])


def click(at):
    event("MOUSEMOVE", "NOTHING", at)
    event("LEFTMOUSE", "PRESS", at)
    event("LEFTMOUSE", "RELEASE", at)


def setup():
    for owner in list(bpy.data.objects):
        bpy.data.objects.remove(owner)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)
        bpy.ops.object.openclare_loops_mode(mode="DRAW")


def warm_up():
    event("ESC", "PRESS", pixel((2.5, -1.0, 0.0)))
    event("ESC", "RELEASE", pixel((2.5, -1.0, 0.0)))


def tooltip_shown(why):
    """The cursor over a button of the column draws its tooltip."""
    def step():
        assert tool_state.loop_tool(bpy.context) == "openclare.loop_draw", tool_state.loop_tool(bpy.context)
        assert not tool_state.drawing(), f"{why}: an operator is still taken for running: {tool_state.DRAWING}"
        window, area, region = view()
        with bpy.context.temp_override(window=window, area=area, region=region):
            _, buttons = tool_state.column_layout(bpy.context, region)
            _, left, bottom, side = buttons[2]
            shown = []
            hover = column.draw_hover
            column.draw_hover = lambda context, mouse: shown.append(mouse) or hover(context, mouse)
            try:
                column.draw_cursor_hover((region.x + left + side / 2, region.y + bottom + side / 2))
            finally:
                column.draw_hover = hover
        assert shown, f"{why}: the column's tooltip is not drawn"
        print(f"TOOLTIPS AFTER CLICK: shown after {why}")
    return step


def nothing_selected():
    bpy.context.active_object.select_set(False)


def selected_again():
    bpy.context.active_object.select_set(True)



class OPENCLARE_OT_test_left_running(bpy.types.Operator):
    """An operator that ends at once, left among the running ones"""

    bl_idname = "wm.openclare_test_left_running"
    bl_label = "Left Running"

    def invoke(self, context, event):
        tool_state.DRAWING.add(self)
        return {"CANCELLED"}


bpy.utils.register_class(OPENCLARE_OT_test_left_running)


def left_running():
    window, area, region = view()
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.wm.openclare_test_left_running("INVOKE_DEFAULT")
    assert len(tool_state.DRAWING) == 1


def wait():
    pass


PAUSE = [wait] * 5
STEPS = (
    [warm_up] + PAUSE + [tooltip_shown("nothing")]
    + [lambda: click(pixel((1.4, -1.0, 0.0)))] + PAUSE + [tooltip_shown("a click off the mesh in Draw Curve")]
    + [nothing_selected, lambda: click(pixel((0.0, -1.0, 0.0)))] + PAUSE
    + [selected_again, tooltip_shown("a click with no mesh to draw on")]
    + [left_running, tooltip_shown("an operator left among the running ones")]
)


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("TOOLTIPS AFTER CLICK OK")
        sys.stdout.flush()
        os._exit(0)
    return 0.1


bpy.app.timers.register(setup, first_interval=1.0)
bpy.app.timers.register(run, first_interval=3.0)
