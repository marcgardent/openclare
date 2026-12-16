"""The panel of the loops of a mesh in the Properties editor, on the tab of
the mesh of the object: their list, and the loop chosen. Drawn inside the
panel `hooks.panel_parent` names, if any; what a row says of its loop and
what is said above the list come from `hooks`."""

import bpy

from ..base.objects import object_to_remesh
from . import draw, hooks, loops


class DataPanel:
    """Where the panels are: in the Properties editor, on the tab of the
    mesh of the object."""

    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "data"


class OPENCLARE_UL_loops(bpy.types.UIList):
    """The loops of the project as the outliner lists collections: a
    checkbox that takes one out of the remesh, its name (double click to
    rename), its quads, and an eye that hides it in the viewport. The rest of
    the loop chosen is in the panel below (`OPENCLARE_PT_loop`)."""

    def draw_item(self, context, layout, data, loop, icon, active_data, active_property, index=0, flt_flag=0):
        alarm, said = hooks.curve_said(object_to_remesh(context), loop, index)
        row = layout.row(align=True)
        row.prop(loop, "use", text="")
        name = row.row(align=True)
        name.active = loop.use
        name.prop(loop, "name", text="", emboss=False, icon="ERROR" if alarm else "CURVE_PATH")
        if not loop.use:
            name.label(text="left out")
        elif said:
            name.label(text=said)
        if any(loop.mirror):
            name.label(text="", icon="MOD_MIRROR")
        row.prop(loop, "hide", text="", icon="HIDE_ON" if loop.hide else "HIDE_OFF", emboss=False)


class OPENCLARE_PT_loops(DataPanel, bpy.types.Panel):
    """The loops of the retopo project: lines on the object the result is to
    have edges along"""

    bl_label = "Loops"
    bl_idname = "OPENCLARE_PT_loops"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and hooks.source_of(owner) is None

    def draw(self, context):
        layout = self.layout
        owner = object_to_remesh(context)
        project = owner.data.openclare_loops
        if not project.items:
            layout.label(text="Draw with the Draw Loop tool (T)", icon="INFO")
        else:
            layout.label(text=loops.summary(project))
            hooks.list_header(layout, owner)
            row = layout.row()
            row.template_list(
                "OPENCLARE_UL_loops", "", project, "items", project, "active", rows=min(max(len(project.items), 3), 10)
            )
            side = row.column(align=True)
            gone = side.row()
            gone.enabled = 0 <= project.active < len(project.items)
            gone.operator(draw.OPENCLARE_OT_loop_delete.bl_idname, text="", icon="X").index = project.active
            layout.prop(project, "show")
            layout.operator(loops.OPENCLARE_OT_loops_clear.bl_idname)
        # The curve objects of before the loops, which a remesh no longer
        # reads: made loops here.
        curves = loops.old_curves(owner)
        if curves:
            box = layout.box()
            box.label(text=f"{len(curves)} curves of an older openclare, no longer read", icon="OUTLINER_OB_CURVE")
            box.operator(loops.OPENCLARE_OT_curves_to_loops.bl_idname)


class OPENCLARE_PT_loop(DataPanel, bpy.types.Panel):
    """The loop chosen in the list of the loops: what the remesh is to do
    along it, and its mirrors"""

    bl_label = "Loop"
    bl_idname = "OPENCLARE_PT_loop"
    bl_parent_id = "OPENCLARE_PT_loops"

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and loops.chosen(owner.data) is not None

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        loop = loops.chosen(object_to_remesh(context).data)
        layout.prop(loop, "name")
        layout.active = loop.use
        layout.prop(loop, "locked")
        column = layout.column(heading="Mark")
        column.prop(loop, "sharp", icon="EDGE_SHARP")
        column.prop(loop, "seam", icon="EDGE_SEAM")
        row = layout.row(heading="Mirror", align=True)
        for k, axis in enumerate("XYZ"):
            row.prop(loop, "mirror", index=k, text=axis, toggle=True)
        across = [axis for axis, on, crosses in zip("XYZ", loop.mirror, loops.crossed(loops.points_of(loop)))
                  if on and crosses]
        if across:
            layout.label(text=f"It crosses the {', '.join(across)} plane: it is its own mirror there", icon="INFO")


CLASSES = (OPENCLARE_UL_loops, OPENCLARE_PT_loops, OPENCLARE_PT_loop)


def register():
    parent = hooks.panel_parent()
    if parent is not None:
        OPENCLARE_PT_loops.bl_parent_id = parent
    elif "bl_parent_id" in vars(OPENCLARE_PT_loops):
        del OPENCLARE_PT_loops.bl_parent_id
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
