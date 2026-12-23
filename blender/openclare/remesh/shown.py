"""The models of a remesh, in the object remeshed: its own shape (the
source), its forms (the source with its details smoothed out, `forms`),
the draft (the quads with their loops left as they come) and the refined
mesh (its loops closed). A Geometry Nodes modifier pinned last in its stack,
"openclare Show", has a menu of them in the Modifiers panel: Source lets the
object's own shape through, the others read the mesh made by Object Info, from objects that hold it and are in no scene, so that
nothing else is seen or listed. It is Blender's own: the choice is undone as
any other, and Apply makes the model shown the mesh of the object. Nothing
watches the menu; the mesh of the object is never touched.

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

import bpy

from ..base import errors
from .report import REPORT

GROUP = "openclare Show"
MODIFIER = "openclare Show"
# Where files of 1.0.0-beta and before kept the holders, with a fake user.
COLLECTION = "openclare models"
CHOICES = ("Source", "Forms", "Draft", "Refined")
# The models held, each by an object in no scene, and the property of the
# object that points to it.
HELD = {"Forms": "openclare_forms", "Draft": "openclare_draft", "Refined": "openclare_refined"}
# The menu of the files of before Forms, whose node group has the name of
# the modifier.
BEFORE_FORMS = ("Source", "Draft", "Refined")
# The objects (by name) whose model shown the add-on changed since Blender
# last told its updates (`generations.shape_changed`): the update that
# follows is no change of their shape.
WRITTEN = set()


def group(choices=CHOICES):
    """The node group of the modifier for the models `choices` (the source
    and those held), made once per file: the menu offers no model that
    does not exist."""
    name = GROUP if choices == BEFORE_FORMS else f"{GROUP} ({', '.join(choices[1:])})"
    there = bpy.data.node_groups.get(name)
    if there is not None and there.bl_idname == "GeometryNodeTree":
        _shown_in_place(there)
        return there
    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    sockets = tree.interface
    sockets.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    shown = sockets.new_socket("Show", in_out="INPUT", socket_type="NodeSocketMenu")
    shown.description = "Which model of the remesh is shown: Apply makes it the mesh of the object"
    for item in HELD:
        sockets.new_socket(item, in_out="INPUT", socket_type="NodeSocketObject")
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
        links.new(given.outputs[item], info.inputs["Object"])
        links.new(info.outputs["Geometry"], switch.inputs[item])
        info.location = (-250, 150 - 300 * row)
    given.location, switch.location, made.location = (-500, 0), (50, 0), (300, 0)
    _shown_in_place(tree)
    return tree


def _shown_in_place(tree):
    """Has the node group `tree` read the models in the space of the object
    that shows them, wherever it is. Files of 1.0.0-beta and before read
    them from where their holder was, that of the object remeshed: a copy
    moved away showed them there."""
    for node in tree.nodes:
        if node.bl_idname == "GeometryNodeObjectInfo" and node.transform_space != "ORIGINAL":
            node.transform_space = "ORIGINAL"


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
    counts = _counts(owner.data)
    return any(held is not None and _counts(held.data) == counts for held in map(lambda n: holder(owner, n), HELD))


def _counts(mesh):
    return len(mesh.vertices), len(mesh.edges), len(mesh.polygons)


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
    None if its node group has none (that of a file of before Forms)."""
    tree = modifier.node_group
    key = next((item.identifier for item in tree.interface.items_tree
                if getattr(item, "in_out", None) == "INPUT" and item.name == name), None)
    if key is None:
        return None
    if not hasattr(modifier, "properties"):
        return _StoredInput(modifier, key)
    return getattr(modifier.properties.inputs, key)


def modifier_of(owner):
    found = owner.modifiers.get(MODIFIER) if owner is not None and owner.type == "MESH" else None
    return found if found is not None and found.type == "NODES" and found.node_group is not None else None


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
        if tree is None or not tree.name.startswith(GROUP):
            continue
        WRITTEN.add(owner.name)
        owner.modifiers.remove(modifier)
    for name in HELD:
        _drop(owner, name)
    for tree in list(bpy.data.node_groups):
        if tree.name.startswith(GROUP) and tree.users == 0:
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


def adopt_holders():
    """The holders of a file of 1.0.0-beta or before: they named the object
    remeshed, and were kept by a collection with a fake user. Deleted, the
    object stayed in the file with its models; copied to another file, a
    duplicate took it along. They no longer do, and the models are shown
    where each object is."""
    show_in_place()
    kept = bpy.data.collections.get(COLLECTION)
    kept = kept if kept is not None and kept.library is None else None
    for held in holders() | set(kept.objects if kept is not None else ()):
        # One the user put in a scene is an object as any other.
        if held.library is None and not held.users_scene:
            held.parent = held.openclare_source = None
    if kept is not None:
        bpy.data.collections.remove(kept)


def holders():
    """The objects that hold a model of another one."""
    return {holder(owner, name) for owner in bpy.data.objects for name in HELD} - {None}


def show_in_place():
    """Every modifier of the file shows the models where its object is."""
    for tree in bpy.data.node_groups:
        if tree.name.startswith(GROUP) and tree.library is None:
            _shown_in_place(tree)


@bpy.app.handlers.persistent
@errors.guarded
def file_loaded(*_):
    adopt_holders()


@bpy.app.handlers.persistent
@errors.guarded
def imported(context, *_):
    """Objects appended or pasted: Blender puts in the scene all they come
    with that is in no collection, their holders too, which go out of it."""
    show_in_place()
    pointed = holders()
    for item in context.import_items:
        held = item.id
        if held in pointed and held.library is None:
            for collection in held.users_collection:
                collection.objects.unlink(held)
            held.parent = held.openclare_source = None


HANDLERS = ((bpy.app.handlers.load_post, file_loaded), (bpy.app.handlers.blend_import_post, imported))


def register():
    bpy.types.Object.openclare_forms = bpy.props.PointerProperty(
        name="Forms", description="The object, in no scene, that holds the forms of this object: its shape with the "
        "details smaller than its Detail Size smoothed out",
        type=bpy.types.Object,
    )
    bpy.types.Object.openclare_draft = bpy.props.PointerProperty(
        name="Draft", description="The object, in no scene, that holds the draft of this object's remesh",
        type=bpy.types.Object,
    )
    bpy.types.Object.openclare_refined = bpy.props.PointerProperty(
        name="Refined", description="The object, in no scene, that holds the refined mesh of this object's remesh",
        type=bpy.types.Object,
    )
    for handlers, handler in HANDLERS:
        handlers.append(handler)


def unregister():
    for handlers, handler in HANDLERS:
        if handler in handlers:
            handlers.remove(handler)
    del bpy.types.Object.openclare_refined
    del bpy.types.Object.openclare_draft
    del bpy.types.Object.openclare_forms
