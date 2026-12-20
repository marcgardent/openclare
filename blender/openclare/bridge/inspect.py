"""The panel Openclare Inspect, in the sidebar of the 3D viewport (N), tab
openclare: what the viewport shows of a retopo project outside the tools
that edit it (`base.inspect`), and what it means for the curves, which
know nothing of the marks the remesh gives them (`curve_inspected`)."""

import bpy

from ..base import inspect
from ..base.icons import draw_logo
from ..remesh import helices, marked_drawn, preview, shown, tmesh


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
        layout.label(text="Inputs")
        column = layout.column(align=True)
        column.prop(boxes, "curves")
        marks = column.column(align=True)
        marks.active = boxes.curves
        for name in ("seam", "hard", "soft"):
            row = marks.row(align=True)
            row.separator(factor=2.0)
            row.prop(boxes, name)
        column.prop(boxes, "symmetry")
        # The preview of the Hard Edges setting, its toggle the window
        # manager's (`remesh.preview`).
        wm = context.window_manager
        column.prop(wm, "openclare_show_hard_edges", text="Hard Edges")
        owner = preview.watched_object()
        if wm.openclare_show_hard_edges and owner is not None:
            row = column.row(align=True)
            row.separator(factor=2.0)
            row.prop(owner.openclare, "hard_edge_angle")
            said = preview.status_text()
            if said:
                column.label(text=said, icon="INFO")
        column.prop(boxes, "marked_sharp")
        column.prop(boxes, "marked_seams")
        said = marked_drawn.summary(context)
        if said:
            column.label(text=said, icon="INFO")
        layout.label(text="Outputs")
        column = layout.column(align=True)
        column.prop(boxes, "poles")
        column.prop(boxes, "helices")
        said = helices.summary(context)
        if said:
            column.label(text=said, icon="INFO")
        column.prop(boxes, "patches")
        said = tmesh.summary(context)
        if said:
            column.label(text=said, icon="INFO")

def register():
    inspect.register()
    helices.register()
    tmesh.register()
    marked_drawn.register()
    bpy.utils.register_class(OPENCLARE_PT_inspect)


def unregister():
    bpy.utils.unregister_class(OPENCLARE_PT_inspect)
    marked_drawn.unregister()
    tmesh.unregister()
    helices.unregister()
    inspect.unregister()
