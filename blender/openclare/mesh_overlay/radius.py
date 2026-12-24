"""F sets the radius of the circle round the mouse, as F sets the radius of
a brush in Sculpt Mode: in Draw Curve, the radius of its snap
(`draw.OPENCLARE_OT_draw_loop.snap_radius`); in Pull to Hard Edges, that of
its brush (`pull.OPENCLARE_OT_loop_pull.radius`). The circle stays where it
was, the mouse on its rim: moving the mouse makes it larger or smaller, its
radius written beside it in pixels. A click, Enter or F again keeps it; Esc
or the right button puts the radius back. In the other modes F is the key of
the curves it always was (Join)."""

import math

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from ..base import errors
from . import draw, pull, tool_state

# The key, as `tool_state.signature` writes it, and the modes it sets the
# radius of: each with the operator whose setting it is, and the name of
# that setting.
KEY = "F:PRESS"
SIZED = {
    draw.OPENCLARE_TL_loop_draw.bl_idname: (draw.OPENCLARE_OT_draw_loop.bl_idname, "snap_radius"),
    pull.MODE: (pull.OPENCLARE_OT_loop_pull.bl_idname, "radius"),
}
COLOUR = (1.0, 1.0, 1.0, 0.9)


def sized(context):
    """The settings of the active tool and the name of the radius F sets in
    the mode lit; None in a mode without one."""
    found = SIZED.get(tool_state.loop_tool(context))
    tool = tool_state.active_tool(context)
    if found is None or tool is None:
        return None
    operator, name = found
    return tool.operator_properties(operator), name


def bounded(properties, name, value):
    """`value` kept between the least the setting takes and the most its
    slider shows."""
    rna = properties.bl_rna.properties[name]
    return min(max(value, rna.hard_min), rna.soft_max)


class OPENCLARE_OT_loops_radius(bpy.types.Operator):
    """Set the radius of the circle round the mouse: move the mouse, click to keep it"""

    bl_idname = "object.openclare_loops_radius"
    bl_label = "Draw on Mesh Radius"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D" and sized(context) is not None

    def invoke(self, context, event):
        self.properties_of, self.setting = sized(context)
        self.before = getattr(self.properties_of, self.setting)
        mouse = (event.mouse_region_x, event.mouse_region_y)
        # The circle where the cursor drew it, the mouse on its rim.
        self.centre = (mouse[0] - self.before, mouse[1])
        self.radius = self.before
        tool_state.DRAWING.add(self)
        self.handle = bpy.types.SpaceView3D.draw_handler_add(self.draw_circle, (), "WINDOW", "POST_PIXEL")
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            mouse = (event.mouse_region_x, event.mouse_region_y)
            self.radius = bounded(self.properties_of, self.setting, math.dist(mouse, self.centre))
            setattr(self.properties_of, self.setting, self.radius)
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.value == "PRESS" and event.type in {"LEFTMOUSE", "RET", "NUMPAD_ENTER", "SPACE", "F"}:
            return self.stop(context, {"FINISHED"})
        if event.value == "PRESS" and event.type in {"ESC", "RIGHTMOUSE"}:
            setattr(self.properties_of, self.setting, self.before)
            return self.stop(context, {"CANCELLED"})
        return {"RUNNING_MODAL"}

    def stop(self, context, result):
        bpy.types.SpaceView3D.draw_handler_remove(self.handle, "WINDOW")
        tool_state.DRAWING.discard(self)
        if context.area is not None:
            context.area.tag_redraw()
        return result

    def cancel(self, context):
        """Ended by Blender: the circle goes, the radius as it was."""
        setattr(self.properties_of, self.setting, self.before)
        self.stop(context, {"CANCELLED"})

    @errors.guarded
    def draw_circle(self):
        region = bpy.context.region
        if region is None:
            return
        ring = [(self.centre[0] + self.radius * math.cos(a), self.centre[1] + self.radius * math.sin(a), 0.0)
                for a in (2.0 * math.pi * k / 64 for k in range(64))]
        line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        line.bind()
        line.uniform_float("viewportSize", (region.width, region.height))
        line.uniform_float("lineWidth", 1.5)
        line.uniform_float("color", COLOUR)
        batch_for_shader(line, "LINE_LOOP", {"pos": ring}).draw(line)
        font = 0
        blf.size(font, 13.0)
        blf.color(font, *COLOUR)
        text = f"Radius {self.radius:.0f} px"
        width = blf.dimensions(font, text)[0]
        blf.position(font, self.centre[0] - 0.5 * width, self.centre[1] - 5.0, 0.0)
        blf.draw(font, text)
        gpu.state.blend_set("NONE")


def register():
    bpy.utils.register_class(OPENCLARE_OT_loops_radius)


def unregister():
    bpy.utils.unregister_class(OPENCLARE_OT_loops_radius)
