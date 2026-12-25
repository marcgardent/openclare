"""The panel Openclare Inspect, in the sidebar of the 3D viewport (N), tab
openclare: what the viewport shows of a retopo project outside the tools
that edit it (`base.inspect`), and what it means for the curves, which
know nothing of the marks the remesh gives them (`curve_inspected`)."""

import bpy

from ..base import inspect
from ..base.icons import draw_logo
from ..mesh_overlay.overlay import RED
from ..remesh import curves, helices, marked_drawn, preview, shown, tmesh


def curve_inspected(loop):
    """Whether Openclare Inspect shows the curve `loop`: Strict or Loose is
    ticked, as the curve is followed, or Let Go and the last remesh let go
    of it."""
    boxes = inspect.of()
    if boxes.let_go and loop.get(curves.LET_GO):
        return True
    return boxes.strict if loop.locked else boxes.loose


def curve_band(loop):
    """The red band a curve the last remesh let go of is drawn on, while Let
    Go is ticked; None for any other."""
    return RED if inspect.of().let_go and loop.get(curves.LET_GO) else None


def let_go_summary(context):
    """What Openclare Inspect says of the curves the last remesh of the
    active object let go of; empty if none."""
    owner = context.active_object
    if owner is None or owner.type != "MESH":
        return ""
    let_go, failed = curves.let_go(owner)
    if not let_go:
        return ""
    said = "Strict, nothing made" if failed else "Loose"
    return f"{len(let_go)} let go ({said})"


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
    # Under the panel of openclare, when the preferences put it in this tab.
    bl_order = 1

    def draw_header(self, context):
        draw_logo(self.layout)

    def draw(self, context):
        layout = self.layout
        boxes = context.scene.oc1_inspect
        layout.label(text="Inputs")
        column = layout.column(align=True)
        column.prop(boxes, "curves")
        marks = column.column(align=True)
        marks.active = boxes.curves
        for name in ("strict", "loose", "let_go"):
            row = marks.row(align=True)
            row.separator(factor=2.0)
            row.prop(boxes, name)
        said = let_go_summary(context)
        if said:
            row = marks.row(align=True)
            row.separator(factor=2.0)
            row.label(text=said, icon="ERROR")
        column.prop(boxes, "symmetry")
        # The preview of the Hard Edges setting, its toggle the window
        # manager's (`remesh.preview`).
        wm = context.window_manager
        column.prop(wm, "openclare_show_hard_edges", text="Hard Edges")
        owner = preview.watched_object()
        if wm.openclare_show_hard_edges and owner is not None:
            row = column.row(align=True)
            row.separator(factor=2.0)
            row.prop(owner.oc1_settings, "hard_edge_angle", text="Angle")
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
