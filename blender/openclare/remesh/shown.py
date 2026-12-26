"""The models of a remesh, in the object remeshed: its own shape (the
source), its forms (the source with its details smoothed out, `forms`),
the draft (the quads with their loops left as they come) and the refined
mesh (its loops closed). A Geometry Nodes modifier pinned last in its stack,
"openclare Show", has a menu of them in the Modifiers panel: Source lets the
object's own shape through, the others read the mesh made by Object Info, from objects that hold it and are in no scene, so that
nothing else is seen or listed. It is Blender's own: the choice is undone as
any other, and Apply makes the model shown the mesh of the object. Nothing
watches the menu; the mesh of the object is never touched.

The same modifier shades the draft and the refined mesh as the settings of
the object say (`shade`; docs/SHADING.md), and subdivides a cage: a change of
the shading is one of its inputs, no other remesh. What Apply makes of a cage
is put right by `cage`.

An object duplicated in Blender, or pasted, keeps the models it has: the
copy points to the same holders, and each object shows them where it is.
What then changes the models of one of them, a remesh, new forms, their
sculpt, gives it holders of its own first (`_hold`, `own`), and what drops
them leaves those another object uses (`_drop`): the others keep theirs. A
holder knows nothing of the objects that use it. It goes with the last of
them, as any datablock of Blender nothing uses.

What reads the object reads its own shape: a remesh shows the source
first (`ensure_source`), the tools that draw on it read its mesh while
another model is shown (`evaluated`).
"""

import math

import bpy

from ..base import errors, keys
from .report import REPORT

GROUP = "openclare Show"
MODIFIER = "openclare Show"
CHOICES = ("Source", "Forms", "Draft", "Refined")
# The models held, each by an object in no scene, and the property of the
# object that points to it.
HELD = {"Forms": keys.FORMS, "Draft": keys.DRAFT, "Refined": keys.REFINED}
# The objects (by name) whose model shown the add-on changed since Blender
# last told its updates (`generations.shape_changed`): the update that
# follows is no change of their shape.
WRITTEN = set()


# The models the shading acts on: the results.
SHADED = ("Draft", "Refined")
# The inputs of the modifier that shade a result, each with the type of its
# socket and what it says. The panel Shading sets them: the modifier does not
# show them.
SHADING = {
    "Smooth": ("NodeSocketBool", "The faces of the result are smooth"),
    "Angle": ("NodeSocketFloat", "The edges of the result sharper than this are sharp"),
    "Subdivisions": ("NodeSocketInt", "How many times the refined mesh, a cage, is subdivided"),
}


def _subdivided(tree, geometry, given, at):
    """The node of `tree`, at the place `at`, that subdivides the `geometry`
    of the refined mesh, its creases used, by the inputs `given`: its
    output."""
    nodes, links = tree.nodes, tree.links
    creases = nodes.new("GeometryNodeInputNamedAttribute")
    creases.data_type = "FLOAT"
    creases.inputs["Name"].default_value = "crease_edge"
    subdivision = nodes.new("GeometryNodeSubdivisionSurface")
    links.new(geometry, subdivision.inputs["Mesh"])
    links.new(given.outputs["Subdivisions"], subdivision.inputs["Level"])
    links.new(creases.outputs["Attribute"], subdivision.inputs["Edge Crease"])
    subdivision.location, creases.location = at, (at[0] - 100, at[1] - 180)
    return subdivision.outputs["Mesh"]


def _shaded(tree, geometry, given, at):
    """The nodes of `tree` that shade the `geometry` of a result by the inputs
    `given`, the first at the place `at`: the output of the last."""
    nodes, links = tree.nodes, tree.links
    faces = nodes.new("GeometryNodeSetShadeSmooth")
    links.new(geometry, faces.inputs["Geometry"])
    links.new(given.outputs["Smooth"], faces.inputs["Shade Smooth"])
    # The marks of the result stay: the sharper edges add to them.
    angle, sharper = nodes.new("GeometryNodeInputMeshEdgeAngle"), nodes.new("FunctionNodeCompare")
    sharper.data_type, sharper.operation = "FLOAT", "GREATER_THAN"
    links.new(angle.outputs["Unsigned Angle"], sharper.inputs["A"])
    links.new(given.outputs["Angle"], sharper.inputs["B"])
    edges = nodes.new("GeometryNodeSetShadeSmooth")
    edges.domain = "EDGE"
    edges.inputs["Shade Smooth"].default_value = False
    links.new(faces.outputs["Geometry"], edges.inputs["Geometry"])
    links.new(sharper.outputs["Result"], edges.inputs["Selection"])
    for column, (node, below) in enumerate(((faces, angle), (edges, sharper))):
        node.location = at[0] + 200 * column, at[1]
        below.location = at[0] + 200 * column - 100, at[1] - 180
    return edges.outputs["Geometry"]


def group(choices=CHOICES):
    """The node group of the modifier for the models `choices` (the source
    and those held), made once per file: the menu offers no model that
    does not exist."""
    offered = "shaded " + ", ".join(choices[1:])
    there = next((tree for tree in bpy.data.node_groups
                  if tree.library is None and tree.get(keys.NODE_GROUP) == offered), None)
    if there is not None:
        return there
    tree = bpy.data.node_groups.new(f"{GROUP} ({', '.join(choices[1:])})", "GeometryNodeTree")
    tree[keys.NODE_GROUP] = offered
    sockets = tree.interface
    sockets.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    shown = sockets.new_socket("Show", in_out="INPUT", socket_type="NodeSocketMenu")
    shown.description = "Which model of the remesh is shown: Apply makes it the mesh of the object"
    for item in HELD:
        sockets.new_socket(item, in_out="INPUT", socket_type="NodeSocketObject")
    for name, (kind, says) in SHADING.items():
        asked = sockets.new_socket(name, in_out="INPUT", socket_type=kind)
        asked.description, asked.hide_in_modifier = says, True
    sockets.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = tree.nodes, tree.links
    given, made = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    switch = nodes.new("GeometryNodeMenuSwitch")
    switch.data_type = "GEOMETRY"
    switch.enum_items.clear()
    for item in choices:
        switch.enum_items.new(item)
    links.new(given.outputs["Show"], switch.inputs["Menu"])
    links.new(given.outputs["Geometry"], switch.inputs["Source"])
    links.new(switch.outputs[0], made.inputs["Geometry"])
    for row, item in enumerate(HELD):
        if item not in choices:
            continue
        info = nodes.new("GeometryNodeObjectInfo")
        # Read in the space of the object that shows the model, wherever it is.
        info.transform_space = "ORIGINAL"
        links.new(given.outputs[item], info.inputs["Object"])
        info.location = (-250, 150 - 400 * row)
        read = info.outputs["Geometry"]
        # Only the refined mesh may be a cage.
        if item == "Refined":
            read = _subdivided(tree, read, given, (0, 150 - 400 * row))
        if item in SHADED:
            read = _shaded(tree, read, given, (200, 150 - 400 * row))
        links.new(read, switch.inputs[item])
    given.location, switch.location, made.location = (-500, 0), (650, 0), (900, 0)
    return tree


def models_held(owner):
    """The models `owner` offers: its source and those it holds."""
    return ("Source",) + tuple(name for name in HELD if holder(owner, name) is not None)


def applied(owner):
    """Whether the modifier was applied: it is gone, and the object's mesh is
    one of the models it held, as many vertices, edges and faces. Removed
    instead, the object keeps its own mesh, and its project goes on: the
    models stay, the modifier comes back to show one."""
    if owner is None or owner.type != "MESH" or modifier_of(owner) is not None:
        return False
    counts = counts_of(owner.data)
    return any(held is not None and counts in (counts_of(held.data), counts_of(held.data, levels_of(held.data)))
               for held in (holder(owner, name) for name in HELD))


def levels_of(mesh):
    """How many times the modifier subdivides `mesh`, a model held: 0 but for
    a cage."""
    return mesh.get(keys.CAGE, 0)


def counts_of(mesh, levels=0):
    """The vertices, edges and faces of `mesh`, or of it subdivided `levels`
    times."""
    vertices, edges, faces, corners = len(mesh.vertices), len(mesh.edges), len(mesh.polygons), len(mesh.loops)
    for _ in range(levels):
        vertices, edges, faces, corners = vertices + edges + faces, 2 * edges + corners, corners, 4 * corners
    return vertices, edges, faces


def forget(owner):
    """Drops the models of an object whose modifier was applied."""
    if applied(owner):
        for name in HELD:
            _drop(owner, name)


class _StoredInput:
    """An input of the modifier before Blender 5.2, where it is a custom
    property of the modifier: a menu is kept there as the number of its
    item. Read and written as the input of later versions, by its `value`."""

    def __init__(self, modifier, key):
        self.modifier, self.key = modifier, key

    def _items(self):
        """The items of the menu, name and number; none if it is no menu."""
        shape = self.modifier.id_properties_ui(self.key).as_dict() if self.key == self._menu() else {}
        return [(item[0], item[-1]) for item in shape.get("items") or ()]

    def _menu(self):
        return next((item.identifier for item in self.modifier.node_group.interface.items_tree
                     if getattr(item, "socket_type", None) == "NodeSocketMenu"), None)

    @property
    def value(self):
        stored = self.modifier.get(self.key)
        if self.key != self._menu():
            return stored
        # Never set, the menu is at its first item.
        return next((name for name, number in self._items() if number == stored), CHOICES[0])

    @value.setter
    def value(self, wanted):
        if self.key == self._menu():
            wanted = dict(self._items())[wanted]
        self.modifier[self.key] = wanted


def socket(modifier, name):
    """The input `name` of the modifier: its `value` is what is set there;
    None if its node group has none."""
    tree = modifier.node_group
    key = next((item.identifier for item in tree.interface.items_tree
                if getattr(item, "in_out", None) == "INPUT" and item.name == name), None)
    if key is None:
        return None
    if not hasattr(modifier, "properties"):
        return _StoredInput(modifier, key)
    return getattr(modifier.properties.inputs, key)


def modifier_of(owner):
    if owner is None or owner.type != "MESH":
        return None
    # By its name, and with a node group of this version: a modifier of the
    # same name that openclare 0.x left is not this one.
    return next((found for found in owner.modifiers
                 if found.type == "NODES" and found.name.split(".")[0] == MODIFIER and ours(found.node_group)), None)


def ours(tree):
    """Whether the node group `tree` is one this version made."""
    return tree is not None and keys.NODE_GROUP in tree


def choice(owner):
    """The model the object shows: one of `CHOICES`; Source without the
    modifier, or with it turned off in the viewport."""
    modifier = modifier_of(owner)
    if modifier is None or not modifier.show_viewport:
        return "Source"
    return socket(modifier, "Show").value


def choose(owner, name):
    """Shows the model `name` (one of `CHOICES`), as the menu would."""
    WRITTEN.add(owner.name)
    socket(modifier_of(owner), "Show").value = name
    owner.update_tag()


def shading_of(owner):
    """The inputs `SHADING` of the modifier of `owner`, by its settings."""
    settings, refined = owner.oc1_settings, holder(owner, "Refined")
    return {
        "Smooth": settings.shading != "FLAT",
        # No edge is sharper than half a turn.
        "Angle": settings.shading_angle if settings.shading == "BY_ANGLE" else math.pi,
        "Subdivisions": levels_of(refined.data) if refined is not None else 0,
    }


def shade(owner):
    """Shades the results `owner` shows as its settings say."""
    modifier = modifier_of(owner)
    if modifier is None:
        return
    WRITTEN.add(owner.name)
    for name, value in shading_of(owner).items():
        given = socket(modifier, name)
        if given is not None:
            given.value = value
    owner.update_tag()


def written_models():
    """The objects whose model shown the add-on changed since this was last
    asked, by name: taken, and forgotten."""
    taken = set(WRITTEN)
    WRITTEN.clear()
    return taken


def ensure_source(owner):
    """Shows the source of `owner` if it shows another model: what remeshes
    it is to read its own shape, with all its modifiers. Returns whether
    the source is shown: not where Blender lets nothing be written (while a
    panel is drawn, say)."""
    if choice(owner) == "Source":
        return True
    try:
        choose(owner, "Source")
    except (AttributeError, RuntimeError):
        return False
    return True


def evaluated(owner, depsgraph):
    """`owner`'s own shape as it is seen, to be read without changing what
    is shown: the evaluated object while the source is shown; otherwise the
    object itself, whose mesh is its shape without its modifiers."""
    if choice(owner) == "Source":
        return owner.evaluated_get(depsgraph)
    return owner


def holder(owner, name):
    """The object that holds the model `name` ("Forms", "Draft" or
    "Refined") of `owner`, or None."""
    return getattr(owner, HELD[name]) if name in HELD else None


def shown_holder(owner):
    """The holder of the model `owner` shows, or None if it shows its own."""
    return holder(owner, choice(owner))


def _shared(held, owner):
    """Whether an object other than `owner` uses the holder `held`: a copy of
    `owner`, or the object it is a copy of."""
    users = bpy.data.user_map(subset={held}).get(held, ())
    return any(isinstance(user, bpy.types.Object) and user != owner for user in users)


def _hold(owner, name, mesh):
    """Puts `mesh` into the holder of the model `name` of `owner`, made if
    need be, or if another object uses the one it has; the mesh it held goes
    if nothing else uses it."""
    held = holder(owner, name)
    if held is None or _shared(held, owner):
        held = bpy.data.objects.new(f"{owner.name} {name.lower()}", mesh)
        setattr(owner, HELD[name], held)
        return held
    before = held.data
    held.data = mesh
    if before != mesh and before.users == 0:
        bpy.data.meshes.remove(before)
    return held


def own(owner, name):
    """The holder of the model `name` of `owner`, its mesh to be written: a
    copy of its own if another object uses it. None if it has none."""
    held = holder(owner, name)
    if held is None or not _shared(held, owner):
        return held
    WRITTEN.add(owner.name)
    held = held.copy()
    held.data = held.data.copy()
    setattr(owner, HELD[name], held)
    if modifier_of(owner) is not None:
        _offer(owner)
    return held


def _drop(owner, name):
    held = holder(owner, name)
    if held is None:
        return
    setattr(owner, HELD[name], None)
    if _shared(held, owner):
        return
    mesh = held.data
    bpy.data.objects.remove(held)
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)


def adopt(owner, made, name, keep_draft=True):
    """Takes the object `made` by a run of the engine on `owner` into it as
    the model `name`: its mesh into the holder of that model, its report on
    `owner`, and the model shown; `made` goes. A draft alone drops the
    refined mesh, made with other settings; a refined mesh without its own
    draft (`keep_draft` false) drops the draft."""
    WRITTEN.add(owner.name)
    mesh = made.data
    report = made.get(REPORT)
    report = {key: report[key] for key in report.keys()} if report is not None else None
    bpy.data.objects.remove(made)
    mesh.name = f"{owner.name} {name.lower()}"
    _hold(owner, name, mesh)
    if name == "Draft":
        _drop(owner, "Refined")
    elif not keep_draft:
        _drop(owner, "Draft")
    if report is not None:
        owner[REPORT] = report
    _offer(owner)
    choose(owner, name)


def hold_model(owner, mesh, name, show):
    """Takes `mesh` into `owner` as its model `name`, made apart from a run
    of the remesh (the forms): the others stay. `show` shows it. Returns
    its holder."""
    WRITTEN.add(owner.name)
    mesh.name = f"{owner.name} {name.lower()}"
    held = _hold(owner, name, mesh)
    _offer(owner)
    if show:
        choose(owner, name)
    return held


def drop_model(owner, name):
    """Drops the model `name` of `owner`, made apart from a run of the
    remesh: the menu no longer offers it, and the source is shown if it
    was."""
    if holder(owner, name) is None:
        return
    WRITTEN.add(owner.name)
    if choice(owner) == name:
        choose(owner, "Source")
    _drop(owner, name)
    if modifier_of(owner) is not None:
        _offer(owner)


def release(owner):
    """Takes the models of `owner` and the modifier that shows them away:
    what it shows is its own shape again. A modifier the user renamed or
    copied goes too, and the node groups no modifier uses any more."""
    for modifier in list(owner.modifiers):
        tree = modifier.node_group if modifier.type == "NODES" else None
        if not ours(tree):
            continue
        WRITTEN.add(owner.name)
        owner.modifiers.remove(modifier)
    for name in HELD:
        _drop(owner, name)
    for tree in list(bpy.data.node_groups):
        if ours(tree) and tree.users == 0:
            bpy.data.node_groups.remove(tree)


def offer(owner):
    """The modifier of `owner` made again if it was removed, offering the
    models it holds."""
    _offer(owner)


def _offer(owner):
    """The modifier of `owner`, made if need be, offering in its menu the
    models it holds."""
    modifier = modifier_of(owner)
    if modifier is None:
        modifier = owner.modifiers.new(MODIFIER, "NODES")
        # Edited, the object's own mesh is what is seen.
        modifier.show_in_editmode = False
        # Last whatever is added after it, for Apply to give the model shown.
        modifier.use_pin_to_last = True
    # The menu offers the models there are.
    wanted = group(models_held(owner))
    if modifier.node_group != wanted:
        # The menu of another group numbers its models otherwise: the one
        # shown is chosen again there.
        before = socket(modifier, "Show").value if modifier.node_group is not None else "Source"
        modifier.node_group = wanted
        socket(modifier, "Show").value = before if before in models_held(owner) else "Source"
    for item in HELD:
        given = socket(modifier, item)
        if given is not None:
            given.value = holder(owner, item)
    shade(owner)


def holders():
    """The objects that hold a model of another one."""
    return {holder(owner, name) for owner in bpy.data.objects for name in HELD} - {None}


@bpy.app.handlers.persistent
@errors.guarded
def imported(context, *_):
    """Objects appended or pasted: Blender puts in the scene all they come
    with that is in no collection, their holders too, which go out of it."""
    pointed = holders()
    for item in context.import_items:
        held = item.id
        if held in pointed and held.library is None:
            for collection in held.users_collection:
                collection.objects.unlink(held)
            held.parent = held.oc1_source = None


HANDLERS = ((bpy.app.handlers.blend_import_post, imported),)


def register():
    bpy.types.Object.oc1_forms = bpy.props.PointerProperty(
        name="Forms", description="The object, in no scene, that holds the forms of this object: its shape with the "
        "details smaller than its Detail Size smoothed out",
        type=bpy.types.Object,
    )
    bpy.types.Object.oc1_draft = bpy.props.PointerProperty(
        name="Draft", description="The object, in no scene, that holds the draft of this object's remesh",
        type=bpy.types.Object,
    )
    bpy.types.Object.oc1_refined = bpy.props.PointerProperty(
        name="Refined", description="The object, in no scene, that holds the refined mesh of this object's remesh",
        type=bpy.types.Object,
    )
    for handlers, handler in HANDLERS:
        handlers.append(handler)


def unregister():
    for handlers, handler in HANDLERS:
        if handler in handlers:
            handlers.remove(handler)
    del bpy.types.Object.oc1_refined
    del bpy.types.Object.oc1_draft
    del bpy.types.Object.oc1_forms
