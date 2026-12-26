"""The changes of shape of each object, counted (`generation_of`): what was
read of an object's surface is still it while its count stays the same. A
handler of the depsgraph counts them (`shape_changed`); what the add-on
writes itself (the loops, the model shown) is no change of shape."""

import zlib

import bpy
import numpy

from . import errors, views


class State:
    """The changes of shape counted, and what tells an update of Blender
    that is none."""

    def __init__(self):
        # How many times the shape of each object, by `session_uid`, has
        # changed.
        self.generations = {}
        # How many of these were its weights painted, which leave its shape as
        # it is (`shape_generation_of`), and the modifiers it had last.
        self.painted, self.modified = {}, {}
        # The meshes (by address) whose loops or poles the add-on wrote since
        # Blender last told its updates (`loops_written`).
        self.loops_written = set()
        # The objects (by name) whose settings were written since Blender last
        # told its updates (`settings_written`).
        self.settings_written = set()
        # The model each object (by name) was last seen to show (see
        # `shape_changed`).
        self.choices = {}
        # The objects (by name) in Edit Mode: what their mesh was and how
        # many times it had changed when they went in (see `shape_changed`).
        self.edited = {}
        # The mode each object (by name) was last seen in: an update that
        # finds it in Edit Mode after another mode is its going in.
        self.modes = {}
        # The objects whose shape was told of already, by the number Blender
        # gives each for the session: another is new (`copied`).
        self.known = set()


state = State()


def forget():
    """Another file: the counts were of the objects of the one before."""
    state.__init__()
    views.written_models()
    state.modes = {owner.name: owner.mode for owner in bpy.data.objects}
    state.known = {owner.session_uid for owner in bpy.data.objects}


def loops_written(mesh):
    """A property of the loops of `mesh` was set as an attribute (the
    panel, an operator: `loops.written`). They are properties of the mesh,
    and Blender takes a change of them for one of its geometry: the update
    that follows is not counted as a change of shape, so that what was read
    of the surface (its trees, the engine's surface, the hard edges) is not
    read again. Called only where Blender was told: a mark that no update
    clears would take the next true change of shape for a write of loops.
    The tools write the loops with nothing told (`loops.put`)."""
    state.loops_written.add(mesh.as_pointer())


def settings_written(owner):
    """A setting of the remesh of `owner` that answers to its change (its
    `update`) was set: Blender tells that as an update of geometry, which is
    not counted as a change of shape. Forgotten at the next updates, as the
    loops written are."""
    state.settings_written.add(owner.name)


@bpy.app.handlers.persistent
@errors.guarded
def shape_changed(scene, depsgraph):
    """Counts the changes of shape of each object: an edit, a modifier. An
    update of an object whose mesh only had its loops written, or that only
    had its settings written, is none; both are forgotten once Blender has
    told its updates, so that a change that comes after counts. Nor is another model of its remesh
    shown, by the add-on or chosen by hand in the menu of its modifier: the
    source is the same, the modifier taken away too, but for Apply, which
    makes the model shown the mesh. Nor is an object duplicated, which
    Blender tells of it as of its copy. Nor is going into Edit Mode, which
    Blender tells as an update of geometry: the mesh is still as it was; nor
    coming out of it with nothing edited."""
    written, state.loops_written = state.loops_written, set()
    models = views.written_models() | state.settings_written
    state.settings_written = set()
    new = new_objects(depsgraph)
    for update in depsgraph.updates:
        if update.is_updated_geometry and isinstance(update.id, bpy.types.Object):
            owner = getattr(update.id, "original", update.id)
            name = owner.name
            before, state.modes[name] = state.modes.get(name), owner.mode
            choice = views.choice(owner)
            seen, state.choices[name] = state.choices.get(name), choice
            if written and loops_only(owner, written):
                continue
            if name in models:
                continue
            if copied(owner, new):
                continue
            if seen is not None and seen != choice and views.shows_models(owner):
                continue
            entered = state.edited.get(name)
            if owner.mode == "EDIT" and entered is None:
                state.edited[name] = entered = (mesh_signature(owner.data), state.generations.get(owner.session_uid, 0))
                if before is not None and before != "EDIT":
                    # Going into Edit Mode. An object not seen before may
                    # have been in it already, and this be an edit: counted.
                    continue
            uid = owner.session_uid
            state.generations[uid] = state.generations.get(uid, 0) + 1
            if weights_only(owner):
                state.painted[uid] = state.painted.get(uid, 0) + 1
            if owner.mode != "EDIT" and entered is not None:
                del state.edited[name]
                if mesh_signature(owner.data) == entered[0]:
                    # Out of Edit Mode with nothing edited: the same shape.
                    state.generations[uid] = entered[1]


def weights_only(owner):
    """Whether an update of `owner` is that of weights painted, which change
    nothing of its shape: in Weight Paint, with no modifier that may read
    them, nor one just taken away."""
    before, now = state.modified.get(owner.session_uid), views.modifiers(owner)
    state.modified[owner.session_uid] = now
    return owner.mode == "WEIGHT_PAINT" and not before and not now


def new_objects(depsgraph):
    """The mesh objects of these updates never told of before: those just
    made."""
    told = [getattr(update.id, "original", update.id) for update in depsgraph.updates
            if update.is_updated_geometry and isinstance(update.id, bpy.types.Object)]
    new = [owner for owner in told if owner.session_uid not in state.known and owner.type == "MESH"]
    state.known.update(owner.session_uid for owner in told)
    return new


def copied(owner, new):
    """Whether the update of `owner` is that of its being duplicated: one of
    the objects `new` has a mesh of the same sizes, and it is not new."""
    if not new or owner.type != "MESH" or owner in new:
        return False
    return any(mesh_sizes(each.data) == mesh_sizes(owner.data) for each in new)


def mesh_sizes(mesh):
    return len(mesh.vertices), len(mesh.edges), len(mesh.polygons), len(mesh.loops)


def mesh_signature(mesh):
    """What tells `mesh` is the same, for what the engine reads of it: its
    positions, its edges and faces, the marks of its edges and faces and
    the weights of its vertex groups. Read when an object goes into Edit
    Mode and when it comes out, where Blender tells updates of its geometry
    whether it was edited or not. Read through the vertices, edges and
    faces, which in Edit Mode are still the mesh as it was (its attributes
    are those being edited), and with nothing made or removed: this runs in
    a handler of the depsgraph, where a datablock added or freed may be
    left dangling."""
    if not isinstance(mesh, bpy.types.Mesh):
        return None
    signature = [mesh_sizes(mesh)]
    for collection, prop, dtype, width in ((mesh.vertices, "co", numpy.float32, 3),
                                           (mesh.edges, "vertices", numpy.int32, 2),
                                           (mesh.edges, "use_edge_sharp", numpy.bool_, 1),
                                           (mesh.edges, "use_seam", numpy.bool_, 1),
                                           (mesh.polygons, "loop_total", numpy.int32, 1),
                                           (mesh.polygons, "use_smooth", numpy.bool_, 1),
                                           (mesh.polygons, "material_index", numpy.int32, 1),
                                           (mesh.loops, "vertex_index", numpy.int32, 1)):
        data = numpy.empty(len(collection) * width, dtype)
        collection.foreach_get(prop, data)
        signature.append(zlib.crc32(data.tobytes()))
    signature.append(hash(tuple((vertex.index, tuple((g.group, round(g.weight, 6)) for g in vertex.groups))
                                for vertex in mesh.vertices if len(vertex.groups))))
    return tuple(signature)


def loops_only(owner, written):
    """Whether the update of `owner` is that of the loops written to its mesh."""
    data = getattr(owner.original, "data", None)
    return isinstance(data, bpy.types.Mesh) and data.as_pointer() in written


def generation_of(name):
    """How many times the shape of the object `name` changed, as counted
    above: what it was read from is still it while this stays the same.
    The count stays with the object when it is renamed."""
    owner = bpy.data.objects.get(name)
    return 0 if owner is None else state.generations.get(owner.session_uid, 0)


def shape_generation_of(name):
    """The same, the weights painted left out: for what is read of the shape
    alone."""
    owner = bpy.data.objects.get(name)
    return 0 if owner is None else generation_of(name) - state.painted.get(owner.session_uid, 0)
