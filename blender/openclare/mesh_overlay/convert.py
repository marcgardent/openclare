"""Curves from Edges: edges of the mesh made curves of an overlay,
chosen in a popup of the panel of the overlays: one source among those
another module declares (`hooks.convert_sources`), and the overlay the
curves go to, a new one or one of the mesh, after its curves (Append) or in
their place (Replace). What the edges are is the source's business: it
gives the curves, as runs of points, and the attributes they take."""

import bpy

from ..base.objects import object_to_remesh
from . import attributes, edit_session, hooks, loops, mirror, rollback

# A new overlay, as the destination of the popup.
NEW = "NEW"
# The items of the enums, kept alive while Blender reads them.
ITEMS = {"source": [], "destination": []}


class Source:
    """What a source of Curves from Edges is: its `key`, its `name`
    (that of a new overlay by default), what it is (`said`), the attributes
    of the curves it makes (name: value), `lines(owner, angle, **options)`,
    its curves, the options being those `write` is given:
    (points in the space of the object, closed) each, and for a source that
    reads an angle, `angle(owner)`, the one the popup starts from."""

    def __init__(self, key, name, said, attributes, lines, angle=None):
        self.key, self.name, self.said, self.attributes = key, name, said, dict(attributes)
        self.lines, self.angle = lines, angle


def source(key):
    return next((one for one in hooks.convert_sources() if one.key == key), None)


def sources(_operator, _context):
    ITEMS["source"] = [(one.key, one.name, one.said, "NONE", k) for k, one in enumerate(hooks.convert_sources())]
    return ITEMS["source"] or [("NONE", "None", "No source known", "NONE", 0)]


def destinations(_operator, context):
    """New Overlay, then the overlays of the mesh, by their names."""
    owner = object_to_remesh(context)
    listed = [(NEW, "New Overlay", "A new Mesh Overlay, named below", "ADD", 0)]
    if owner is not None:
        for k, one in enumerate(owner.data.mesh_overlays.items):
            listed.append((f"#{k}", one.name, f"Put the curves in {one.name}", "CURVE_BEZCURVE", k + 1))
    ITEMS["destination"] = listed
    return listed


def source_changed(operator, _context):
    """The name of a new overlay is that of its source, until typed."""
    names = {one.name for one in hooks.convert_sources()}
    chosen = source(operator.source)
    if chosen is not None and (operator.name in names or not operator.name):
        operator.name = chosen.name


def write(owner, key, destination, name="", replace=False, angle=None, **options):
    """Writes the curves of the source `key` of `owner` into the overlay
    `destination` (`NEW`, named after `name`, or "#k", the k-th of the
    mesh), after its own curves, or in their place if `replace`; `options`
    go to the source, as its own. With a mirror, only the curves that reach
    the side drawn on: the mirror gives the others. Returns (the overlay,
    how many curves); no new overlay is made for no curve."""
    chosen = source(key)
    mesh = owner.data
    lines = chosen.lines(owner, angle, **options)
    if not lines:
        # Nothing to write: nothing is made, nothing replaced.
        return None, 0
    if destination == NEW:
        overlay = loops.add_layer(mesh, name or chosen.name)
    else:
        index = int(destination[1:])
        loops.put(mesh.mesh_overlays, "active", index)
        overlay = mesh.mesh_overlays.items[index]
    with rollback.all_or_nothing(owner) as before:
        if replace and destination != NEW:
            overlay.items.clear()
            loops.put(overlay, "active", -1)
        axis = mirror.axis_of(owner, overlay)
        if axis is not None:
            side, hair = mirror.drawn_side(owner, overlay), mirror.hair_of(owner)
            lines = [(points, closed) for points, closed in lines
                     if (points[:, axis] * side).max() > hair or abs(points[:, axis]).max() <= hair]
        if not lines:
            before.put_back()
        first = len(overlay.items)
        marks = tuple(bool(chosen.attributes.get(one.name, False)) for one in attributes.marks())
        for k, (points, closed) in enumerate(lines):
            loop = loops.add(mesh, points, closed, marks, name=f"{chosen.name} {first + k + 1}")
            for attribute, value in chosen.attributes.items():
                if hasattr(loop, attribute):
                    loops.put(loop, attribute, value)
            # Its control points, to be edited as a curve drawn; its line stays
            # on the edges.
            edit_session.give_points(bpy.context, owner, first + k)
    hooks.overlay_written(owner, overlay)
    loops.redraw_views()
    return overlay, len(lines)


class OPENCLARE_OT_convert_to_overlay(bpy.types.Operator):
    """Make curves of one kind of the object's edges, in a new or existing Mesh Overlay"""

    bl_idname = "object.openclare_convert_to_overlay"
    bl_label = "Curves from Edges"
    bl_options = {"REGISTER", "UNDO"}

    source: bpy.props.EnumProperty(name="Source", description="The edges made curves of", items=sources,
                                   update=source_changed)
    destination: bpy.props.EnumProperty(
        name="Destination", description="The Mesh Overlay the curves are written into", items=destinations
    )
    mode: bpy.props.EnumProperty(
        name="Mode",
        description="What becomes of the curves the overlay chosen holds",
        items=[
            ("APPEND", "Append", "Add the curves after those of the overlay"),
            ("REPLACE", "Replace", "Delete the curves of the overlay, and put these in their place"),
        ],
        default="APPEND",
    )
    name: bpy.props.StringProperty(name="Name", description="The name of the new Mesh Overlay")
    angle: bpy.props.FloatProperty(
        name="Angle", description="The edges sharper than this angle", subtype="ANGLE",
        min=0.0, max=3.14159265, default=0.5235987755982988,
    )

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return (owner is not None and hooks.source_of(owner) is None and owner.mode == "OBJECT"
                and bool(hooks.convert_sources()))

    def invoke(self, context, _event):
        chosen = source(self.source)
        if not self.name:
            self.name = chosen.name if chosen is not None else ""
        angled = next((one for one in hooks.convert_sources() if one.angle is not None), None)
        if angled is not None:
            self.angle = angled.angle(object_to_remesh(context))
        return context.window_manager.invoke_props_dialog(self, width=380, confirm_text="Generate")

    def draw(self, context):
        layout = self.layout
        layout.label(text="Source")
        layout.row().prop(self, "source", expand=True)
        chosen = source(self.source)
        if chosen is not None and chosen.angle is not None:
            layout.prop(self, "angle")
        layout.separator()
        layout.prop(self, "destination")
        if self.destination == NEW:
            layout.prop(self, "name")
        else:
            layout.row().prop(self, "mode", expand=True)

    def execute(self, context):
        owner = object_to_remesh(context)
        chosen = source(self.source)
        if chosen is None:
            return {"CANCELLED"}
        try:
            overlay, made = write(owner, self.source, self.destination, self.name, self.mode == "REPLACE",
                                  self.angle)
        except RuntimeError as error:
            self.report({"ERROR"}, f"{chosen.name} could not be found: {error}")
            return {"CANCELLED"}
        if not made:
            self.report({"WARNING"}, f"No {chosen.name.lower()} on {owner.name}: no curve made")
        else:
            self.report({"INFO"}, f"{made} curve{'s' if made != 1 else ''} written into {overlay.name}")
        return {"FINISHED"}


CLASSES = (OPENCLARE_OT_convert_to_overlay,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
