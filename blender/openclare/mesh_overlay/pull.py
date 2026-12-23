"""Pull to Hard Edges, a mode of the Draw on Mesh tool (docs/CURVE_EDITING.md):
a brush that pulls the curves under it onto the hard edges of the mesh, a
share of the way at each dab, as a brush of Sculpt Mode does
(`edge_pull`). The hard edges are those the snap of Draw Curve keeps to
(`mesh_surface.hard_edges`, with what `hooks.hard_edges_of` gives).

The left button held down dabs at the mouse, and again each time the mouse
has gone a fifth of the radius. Every curve shown whose line passes under
the brush is pulled, its control points outside the brush and its pinned
points left where they are; each curve is written as Edit Curve writes it
(`edit_session.Session`), so the pins and the mirror follow. One stroke is
one step of undo; Esc or the right button puts the curves back. The circle
of the brush is drawn round the mouse (`column.draw_cursor_hover`)."""

import math

import bpy
import numpy

from ..base import edge_pull, mesh_surface, pixels
from . import edit_session, hooks, loops, selection, tool_state

MODE = tool_state.MODES["PULL"]
# A dab each time the mouse has gone this share of the radius.
SPACING = 0.2
NO_EDGES = "Pull to Hard Edges: this mesh has no hard edge"
LABEL = "Pull"


class OPENCLARE_OT_loop_pull(bpy.types.Operator):
    """Pull the curves under the brush onto the hard edges of the mesh"""

    bl_idname = "object.openclare_loop_pull"
    bl_label = "Pull to Hard Edges"
    bl_options = {"REGISTER", "UNDO"}

    radius: bpy.props.FloatProperty(
        name="Radius",
        description="The radius of the brush, in pixels: a curve under it goes to the hard edge nearest it within it",
        subtype="PIXEL",
        default=40.0,
        min=5.0,
        soft_max=200.0,
    )
    strength: bpy.props.FloatProperty(
        name="Strength",
        description="The share of the way to the hard edge each dab takes the curve, at the centre of the brush; "
        "less toward its rim",
        subtype="FACTOR",
        default=0.5,
        min=0.0,
        max=1.0,
    )

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def invoke(self, context, event):
        if tool_state.other_mode(context, event, {MODE}):
            return {"PASS_THROUGH"}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        owner = tool_state.target(context)
        if owner is None:
            return tool_state.nothing_to_draw_on(mouse)
        if tool_state.hidden(self, owner):
            return {"CANCELLED"}
        self.owner = owner
        self.tree = mesh_surface.surface_tree(context, owner)
        self.edges = mesh_surface.hard_edges(context, owner, hooks.hard_edges_of)
        if not len(self.edges.edges):
            self.report({"WARNING"}, NO_EDGES)
            return {"CANCELLED"}
        self.sessions, self.last, self.moved = {}, None, False
        self.dab(context, mouse)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            mouse = (event.mouse_region_x, event.mouse_region_y)
            if self.last is None or math.dist(mouse, self.last) >= SPACING * self.radius:
                self.dab(context, mouse)
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            loops.redraw_views()
            return {"FINISHED"} if self.moved else {"CANCELLED"}
        if event.type in {"ESC", "RIGHTMOUSE"}:
            # The last first: a curve cut at the mirror added others after it.
            for session in reversed(list(self.sessions.values())):
                if session is not None:
                    session.put_back()
            loops.redraw_views()
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def dab(self, context, mouse):
        """One dab of the brush at `mouse`: the curves under it pulled."""
        self.last = mouse
        centre = pixels.hit(context, self.owner, self.tree, mouse)
        if centre is None:
            return
        centre = tuple(float(x) for x in centre)
        reach = self.radius * pixels.pixel_at(context, self.owner, centre)
        if pull_curves(context, self.owner, self.sessions, self.edges, centre, reach, self.strength):
            self.moved = True
        loops.redraw_views()


def pull_curves(context, owner, sessions, edges, centre, reach, strength):
    """The curves of `owner` whose line passes within `reach` of `centre`
    pulled onto `edges` (`mesh_surface.HardEdges`) by one dab; `sessions`
    keeps each curve's session, by its index, from one dab to the next.
    Whether a curve moved. Nothing here needs a window."""
    moved = False
    items = loops.layer(owner.data).items
    # By their index: a curve cut at the mirror adds one, which moves them all.
    for index in range(len(items)):
        loop = items[index]
        if not loops.visible(loop) or len(loop.points) < 2:
            continue
        line = loops.points_of(loop)
        if numpy.linalg.norm(line - numpy.asarray(centre), axis=1).min() > reach:
            continue
        if index not in sessions:
            session = edit_session.Session(context, owner, index)
            sessions[index] = session if session.curve else None
        session = sessions[index]
        if session is None:
            continue
        controls = loop.controls
        held = [selection.is_pinned(c) for c in controls] if len(controls) == len(session.curve) else []
        found = edge_pull.pulled(session.curve, session.closed, held, edges.positions, edges.edges, centre, reach,
                                 strength, session.tolerance, surface=session.surface)
        if found is not None and session.take(found[0], hurried=True, kept=found[1]):
            moved = True
    return moved


class OPENCLARE_TL_loop_pull(tool_state.LoopTool):
    """Pull to Hard Edges: a brush that pulls the curves onto the hard edges."""

    bl_idname = MODE
    bl_label = "Pull to Hard Edges"
    bl_description = "Brush over curves to pull them onto the hard edges of the mesh, a little at each pass"
    bl_keymap = ((OPENCLARE_OT_loop_pull.bl_idname, {"type": "LEFTMOUSE", "value": "PRESS"}, None),)

    def draw_settings(context, layout, tool):
        # An experimental feature of the Alpha level: the red flask.
        alpha = layout.row()
        alpha.alert = True
        alpha.label(text="Alpha", icon="EXPERIMENTAL")
        properties = tool.operator_properties(OPENCLARE_OT_loop_pull.bl_idname)
        layout.prop(properties, "radius")
        layout.prop(properties, "strength", slider=True)


def tool_properties(context):
    """The settings of the brush on the active tool, or None."""
    tool = tool_state.active_tool(context)
    return tool.operator_properties(OPENCLARE_OT_loop_pull.bl_idname) if tool is not None else None


def register():
    bpy.utils.register_class(OPENCLARE_OT_loop_pull)


def unregister():
    bpy.utils.unregister_class(OPENCLARE_OT_loop_pull)
