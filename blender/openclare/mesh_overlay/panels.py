"""The panels of the overlays of a mesh in the Properties editor, on the tab
of the mesh of the object: the list of its overlays, and in it the curves of
the active one and the curve chosen. What a row says of its curve and what
is said above the list come from `hooks`."""

import bpy

from ..base.icons import draw_logo
from ..base.objects import object_to_remesh
from . import attributes, convert, draw, hooks, loops, mirror


class DataPanel:
    """Where the panels are: in the Properties editor, on the tab of the
    mesh of the object."""

    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "data"


class OPENCLARE_UL_mesh_overlays(bpy.types.UIList):
    """The overlays of the mesh: the name (double click to rename), the
    axis of its mirror, and an eye that hides its curves."""

    def draw_item(self, context, layout, data, overlay, icon, active_data, active_property, index=0, flt_flag=0):
        row = layout.row(align=True)
        row.prop(overlay, "name", text="", emboss=False, icon="CURVE_BEZCURVE")
        row.label(text=f"{len(overlay.items)}")
        axis = mirror.axis_of(object_to_remesh(context), overlay)
        if axis is not None:
            row.label(text="XYZ"[axis], icon="MOD_MIRROR")
        row.prop(overlay, "show", text="", icon="HIDE_OFF" if overlay.show else "HIDE_ON", emboss=False)


class OPENCLARE_PT_mesh_overlays(DataPanel, bpy.types.Panel):
    """The overlays of the mesh: curves drawn on its surface, the tools
    drawing in the active one"""

    bl_label = "Mesh Overlays"
    bl_idname = "OPENCLARE_PT_mesh_overlays"

    def draw_header(self, context):
        draw_logo(self.layout)

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and owner.type == "MESH" and hooks.source_of(owner) is None

    def draw(self, context):
        layout = self.layout
        overlays = object_to_remesh(context).data.mesh_overlays
        row = layout.row()
        row.template_list(
            "OPENCLARE_UL_mesh_overlays", "", overlays, "items", overlays, "active",
            rows=min(max(len(overlays.items), 2), 6),
        )
        side = row.column(align=True)
        side.operator(loops.OPENCLARE_OT_mesh_overlay_add.bl_idname, text="", icon="ADD")
        side.operator(loops.OPENCLARE_OT_mesh_overlay_remove.bl_idname, text="", icon="REMOVE")
        if hooks.convert_sources():
            # Edges of the mesh made curves, into a new overlay or this one.
            layout.operator(convert.OPENCLARE_OT_convert_to_overlay.bl_idname, icon="CURVE_BEZCURVE")
        overlay = loops.layer(overlays.id_data)
        if overlay is loops.NO_OVERLAY:
            layout.label(text="Draw with the Draw on Mesh tool (T): it adds one", icon="INFO")
            return
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.row(heading="Mirror").prop(overlay, "mirror", expand=True)
        owner = object_to_remesh(context)
        if overlay.mirror == "NONE":
            layout.prop(overlay, "mirror_follow")
            followed = mirror.axis_of(owner, overlay)
            if followed is not None:
                layout.label(text=f"Mirrored across {'XYZ'[followed]}, as the Symmetry or the Mirror modifier",
                             icon="MOD_MIRROR")
        if mirror.axis_of(owner, overlay) is not None:
            layout.row(heading="Draw On").prop(overlay, "mirror_side", expand=True)


class OPENCLARE_UL_loops(bpy.types.UIList):
    """The curves of the project as the outliner lists collections: a
    checkbox for each listed attribute (`attributes`), its name (double click
    to rename), what is said of it (`hooks.curve_said`), and an eye that
    hides it in the viewport. The rest of the curve chosen is in the panel
    below (`OPENCLARE_PT_loop`)."""

    def draw_item(self, context, layout, data, loop, icon, active_data, active_property, index=0, flt_flag=0):
        alarm, said = hooks.curve_said(object_to_remesh(context), loop, index)
        row = layout.row(align=True)
        for one in attributes.listed():
            row.prop(loop, one.name, text="")
        name = row.row(align=True)
        name.active = attributes.in_use(loop)
        name.prop(loop, "name", text="", emboss=False, icon="ERROR" if alarm else "CURVE_PATH")
        off = attributes.off_said(loop)
        if off:
            name.label(text=off)
        elif said:
            name.label(text=said)
        if any(loop.mirror):
            name.label(text="", icon="MOD_MIRROR")
        row.prop(loop, "hide", text="", icon="HIDE_ON" if loop.hide else "HIDE_OFF", emboss=False)


class OPENCLARE_PT_loops(DataPanel, bpy.types.Panel):
    """The curves of the retopo project: lines on the object the result is to
    have edges along"""

    bl_label = "Curves"
    bl_idname = "OPENCLARE_PT_loops"
    bl_parent_id = "OPENCLARE_PT_mesh_overlays"

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return owner is not None and owner.type == "MESH" and hooks.source_of(owner) is None

    def draw(self, context):
        layout = self.layout
        owner = object_to_remesh(context)
        project = loops.layer(owner.data)
        if not project.items:
            layout.label(text="Draw with the Draw on Mesh tool (T)", icon="INFO")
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
            layout.operator(loops.OPENCLARE_OT_loops_clear.bl_idname)
        # The curve objects of before the loops, which a remesh no longer
        # reads: made loops here.
        curves = loops.old_curves(owner)
        if curves:
            box = layout.box()
            box.label(text=f"{len(curves)} curve objects of an older openclare, no longer read", icon="OUTLINER_OB_CURVE")
            box.operator(loops.OPENCLARE_OT_curves_to_loops.bl_idname)


class OPENCLARE_PT_loop(DataPanel, bpy.types.Panel):
    """The curve chosen in the list of the curves: its attributes, its marks
    and its mirrors"""

    bl_label = "Curve"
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
        layout.active = attributes.in_use(loop)
        for one in attributes.settings():
            attributes.draw_setting(layout, loop, one)
        if attributes.marks():
            attributes.draw_marks(layout, loop, heading="Mark")
        row = layout.row(heading="Mirror", align=True)
        for k, axis in enumerate("XYZ"):
            row.prop(loop, "mirror", index=k, text=axis, toggle=True)
        across = [axis for axis, on, crosses in zip("XYZ", loop.mirror, loops.crossed(loops.points_of(loop)))
                  if on and crosses]
        if across:
            layout.label(text=f"It crosses the {', '.join(across)} plane: it is its own mirror there", icon="INFO")


CLASSES = (OPENCLARE_UL_mesh_overlays, OPENCLARE_PT_mesh_overlays, OPENCLARE_UL_loops, OPENCLARE_PT_loops,
           OPENCLARE_PT_loop)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
