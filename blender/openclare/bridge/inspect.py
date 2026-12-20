"""The panel Openclare Inspect, in the sidebar of the 3D viewport (N), tab
openclare: what the viewport shows of a retopo project outside the tools
that edit it (`base.inspect`), and what it means for the curves, which
know nothing of the marks the remesh gives them (`curve_inspected`)."""

import bpy

from ..base import inspect
from ..base.icons import draw_logo
from ..remesh import experimental, helices, live_patches, shown


def curve_inspected(loop):
    """Whether Openclare Inspect shows the curve `loop`: one of its marks is
    shown, Seam or Sharp (Hard), or it has neither and Soft is."""
    boxes = inspect.of()
    if loop.seam or loop.sharp:
        return (loop.seam and boxes.seam) or (loop.sharp and boxes.hard)
    return boxes.soft


def ended(owner):
    """Whether the project of `owner` ended: the model shown applied as its
    mesh (`remesh.shown.applied`)."""
    return shown.applied(owner)


class OPENCLARE_PT_inspect(bpy.types.Panel):
    """What the 3D viewport shows of the retopo project outside the tools that edit it: each tool always shows
    what it edits"""

    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "openclare"
    bl_label = "Openclare Inspect"
    bl_idname = "OPENCLARE_PT_inspect"

    def draw_header(self, context):
        draw_logo(self.layout)

    def draw(self, context):
        layout = self.layout
        boxes = context.scene.openclare_inspect
        layout.label(text="Display")
        column = layout.column(align=True)
        if experimental.shown():
            draw_experimental(column, boxes, "poles")
        column.prop(boxes, "curves")
        marks = column.column(align=True)
        marks.active = boxes.curves
        for name in ("seam", "hard", "soft"):
            row = marks.row(align=True)
            row.separator(factor=2.0)
            row.prop(boxes, name)
        if experimental.shown():
            draw_experimental(column, boxes, "helices")
            said = helices.summary(context)
            if said:
                column.label(text=said, icon="INFO")
            draw_patches(column, boxes)
        column.prop(boxes, "symmetry")


def draw_experimental(column, boxes, name):
    """The checkbox `name`, with the mark of an experimental feature after
    it; its row, for more."""
    row = column.row(align=True)
    row.prop(boxes, name)
    row.label(text="", icon=experimental.ICON)
    return row


def draw_patches(column, boxes):
    """The checkbox of the patches, the button that makes a mesh of them,
    and what Live Patches says while they are shown."""
    row = draw_experimental(column, boxes, "patches")
    if live_patches.is_on():
        row.operator(live_patches.OPENCLARE_OT_patches_to_mesh.bl_idname, text="", icon="MESH_GRID")
    said = live_patches.status_text()
    if said:
        column.label(text=said, icon="ERROR" if live_patches.STATE["error"] else "INFO")


def register():
    inspect.register()
    helices.register()
    bpy.utils.register_class(OPENCLARE_PT_inspect)


def unregister():
    bpy.utils.unregister_class(OPENCLARE_PT_inspect)
    helices.unregister()
    inspect.unregister()
