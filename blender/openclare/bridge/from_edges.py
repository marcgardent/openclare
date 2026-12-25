"""Curves made of the edges selected in Edit Mode (docs/MESH_OVERLAY.md
CAL-12 to CAL-16, docs/MESH_OVERLAY_IMPLEMENTATION.md OEG-01 to OEG-05): in a
new Mesh Overlay, or added to the active one. The edges are read from the edit
mesh, joined into runs as the computed overlay does (`remesh.convert.runs`),
and written by the overlay (`mesh_overlay.convert`)."""

import bmesh
import bpy
import numpy

from ..mesh_overlay import convert as overlay_convert, loops
from ..remesh import convert
from ..remesh.edges import branches_of

# What a new overlay of selected edges is named.
NAME = "Edges"
# The first Blender whose undo in Edit Mode takes back what an operator wrote
# on the mesh beside its geometry, the overlays among it. Before it, Ctrl+Z
# leaves the curves in place (OEG-06).
UNDONE_SINCE = (5, 3, 0)


def lines_of(owner):
    """The curves of the edges selected of `owner`, in Edit Mode: (points,
    closed, (sharp, seam)) each, cut where the edges branch and where their
    marks change."""
    edited = bmesh.from_edit_mesh(owner.data)
    edited.verts.index_update()
    edges = [edge for edge in edited.edges if edge.select and not edge.hide]
    if not edges:
        return []
    pairs = numpy.array([(edge.verts[0].index, edge.verts[1].index) for edge in edges], numpy.int64)
    marks = numpy.array([(not edge.smooth, edge.seam) for edge in edges], bool)
    positions = numpy.array([tuple(vertex.co) for vertex in edited.verts], numpy.float32)
    cuts, found = branches_of(pairs, marks), []
    for sharp in (False, True):
        for seam in (False, True):
            alike = (marks == (sharp, seam)).all(axis=1)
            found += [(points, closed, (sharp, seam)) for points, closed in convert.runs(positions, pairs[alike], cuts)]
    return found


def make(owner, append):
    """Makes curves of the edges selected of `owner`, Strict, in its active
    overlay if `append`, else in a new one. Returns (the overlay, how many
    curves); (None, 0) if the mirror leaves none, and nothing is made."""
    # What the overlay reads of the mesh is that of the edit mesh.
    owner.update_from_editmode()
    overlay = loops.layer(owner.data) if append else loops.NO_OVERLAY
    lines = overlay_convert.reaching(owner, lines_of(owner), overlay)
    if not lines:
        return None, 0
    curves = [(None if append else f"{NAME} {k + 1}", points, closed,
               {"sharp": sharp, "seam": seam, "locked": True})
              for k, (points, closed, (sharp, seam)) in enumerate(lines)]
    if append:
        overlay_convert.add_curves(owner, curves)
        return loops.layer(owner.data), len(curves)
    return overlay_convert.write_curves(owner, NAME, curves), len(curves)


def edited_object(cls, context):
    """The object whose selected edges can be made curves; None otherwise,
    `cls` saying why."""
    if bpy.app.version < UNDONE_SINCE:
        cls.poll_message_set("Needs Blender 5.3: before it, undo in Edit Mode does not remove the curves")
        return None
    owner = context.active_object
    if owner is None or owner.type != "MESH" or owner.mode != "EDIT" or not owner.data.is_editable:
        return None
    if getattr(owner, "oc1_source", None) is not None:
        cls.poll_message_set("This is a result of openclare: select edges on its original")
        return None
    if not owner.data.total_edge_sel:
        cls.poll_message_set("Select edges first")
        return None
    return owner


class Making:
    bl_options = {"REGISTER", "UNDO"}
    append = False

    def execute(self, context):
        overlay, count = make(context.active_object, self.append)
        if overlay is None:
            self.report({"WARNING"}, "openclare: no curve made: the edges are on the mirrored side")
            return {"CANCELLED"}
        self.report({"INFO"}, f"openclare: {count} curve{'s' * (count > 1)} made in {overlay.name}")
        return {"FINISHED"}


class OPENCLARE_OT_edges_new_overlay(Making, bpy.types.Operator):
    """Make curves of the selected edges, in a new Mesh Overlay"""

    bl_idname = "mesh.openclare_edges_new_overlay"
    bl_label = "New Overlay from Edges"

    @classmethod
    def poll(cls, context):
        return edited_object(cls, context) is not None


class OPENCLARE_OT_edges_add_to_overlay(Making, bpy.types.Operator):
    """Add curves of the selected edges to the active Mesh Overlay"""

    bl_idname = "mesh.openclare_edges_add_to_overlay"
    bl_label = "Add Edges to Overlay"
    append = True

    @classmethod
    def poll(cls, context):
        owner = edited_object(cls, context)
        if owner is None:
            return False
        if loops.layer(owner.data) is loops.NO_OVERLAY:
            cls.poll_message_set("This mesh has no overlay yet")
            return False
        hidden = loops.hidden_said(owner.data)
        if hidden is not None:
            cls.poll_message_set(hidden)
            return False
        return True


CLASSES = (OPENCLARE_OT_edges_new_overlay, OPENCLARE_OT_edges_add_to_overlay)


def draw_entries(menu, context):
    """In the menu Edge (Ctrl+E)."""
    menu.layout.separator()
    for operator in CLASSES:
        menu.layout.operator(operator.bl_idname)


def draw_context_entries(menu, context):
    """In the right click menu, when edges are selected by edges."""
    if context.tool_settings.mesh_select_mode[1]:
        draw_entries(menu, context)


def menus():
    return ((bpy.types.VIEW3D_MT_edit_mesh_edges, draw_entries),
            (bpy.types.VIEW3D_MT_edit_mesh_context_menu, draw_context_entries))


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    for menu, draw in menus():
        menu.append(draw)


def unregister():
    for menu, draw in menus():
        menu.remove(draw)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
