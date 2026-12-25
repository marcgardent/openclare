"""Sculpting the Forms (docs/INSPECT.md, Sculpting the Forms): the artist
smooths the source with the Forms, then finishes the work by hand.

Edit Forms copies the mesh of the forms into an object of its own, "Forms
of <name>", where the source is, hides the source and enters Sculpt Mode:
every tool of Blender is free there, Dyntopo and Voxel Remesh included, and
its undo. Done, or another object made active, stores the copy as the
forms of the source (`store`), sculpted: triangulated, each vertex given
the point of the source nearest to it again, and kept as they are whatever
the source and the Detail Size become (`forms.held`). Cancel, or the copy
deleted, stores nothing. The mesh of the source is never touched.

The copy names its source (`openclare_forms_of`): a file saved while
sculpting opens with Done and Cancel offered again."""

import uuid

import bmesh
import bpy

from ..base import errors, generations
from ..base.objects import object_of, object_to_remesh, select_only
from . import forms, shown

# What the copy is named after its source.
NAME = "Forms of {}"
# The sources hidden while their forms are sculpted, by name: shown again
# once their copy is gone, deleted by hand included.
HIDDEN = set()


def source_of(copy):
    """The object whose forms `copy` is, being sculpted; None for any other
    object, a duplicate the artist made of the one sculpted included."""
    owner = getattr(copy, "openclare_forms_of", None) if copy is not None else None
    return owner if owner is not None and copy_of(owner) == copy else None


def copies_of(owner):
    """The object the forms of `owner` are being sculpted in and its
    duplicates, in the order they were made."""
    return sorted((each for each in bpy.data.objects if each.openclare_forms_of == owner),
                  key=lambda each: each.session_uid)


def copy_of(owner):
    """The object the forms of `owner` are being sculpted in, or None."""
    return next(iter(copies_of(owner)), None) if owner is not None else None


def leave_duplicates(owner, copy):
    """`copy` goes, its sculpt stored or not: its duplicates are the artist's,
    objects as any other."""
    for each in copies_of(owner):
        if each != copy:
            each.openclare_forms_of = None


def edit(context, owner):
    """Copies the forms of `owner` into an object of their own where it is,
    hides `owner` and sculpts the copy. Returns the copy."""
    holder = forms.held(owner)
    if context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    mesh = holder.data.copy()
    mesh.name = NAME.format(owner.name)
    # Left off: Dyntopo would ask about losing it, and Done writes it again.
    if forms.ON_SOURCE in mesh.attributes:
        mesh.attributes.remove(mesh.attributes[forms.ON_SOURCE])
    copy = bpy.data.objects.new(NAME.format(owner.name), mesh)
    collection = owner.users_collection[0] if owner.users_collection else context.scene.collection
    collection.objects.link(copy)
    copy.matrix_world = owner.matrix_world.copy()
    copy.openclare_forms_of = owner
    owner.hide_set(True)
    HIDDEN.add(owner.session_uid)
    select_only(context, copy)
    try:
        bpy.ops.object.mode_set(mode="SCULPT")
    except RuntimeError:
        # Where Blender has no Sculpt Mode to enter (no window): the copy is
        # there, to be edited all the same.
        pass
    return copy


def object_mode(context, copy):
    """`copy` back in Object Mode, its sculpt written to its mesh."""
    if copy.mode == "OBJECT":
        return
    with context.temp_override(active_object=copy, object=copy, selected_objects=[copy],
                               selected_editable_objects=[copy]):
        bpy.ops.object.mode_set(mode="OBJECT")


def triangulated(mesh):
    """`mesh` with its faces of more than three corners cut into triangles:
    the forms are read as triangles."""
    if all(face.loop_total == 3 for face in mesh.polygons):
        return
    made = bmesh.new()
    made.from_mesh(mesh)
    bmesh.ops.triangulate(made, faces=[face for face in made.faces if len(face.verts) > 3])
    made.to_mesh(mesh)
    made.free()


def store(context, copy, focus=True):
    """Stores the sculpt of `copy` as the forms of its source, sculpted, and
    removes `copy`; the source shown again, showing its forms, and with
    `focus` made the active object."""
    owner = source_of(copy)
    object_mode(context, copy)
    if owner is None:
        # Its source was deleted meanwhile: nothing to store the sculpt in.
        drop(copy)
        return None
    owner.hide_set(False)
    HIDDEN.discard(owner.session_uid)
    mesh = copy.data
    triangulated(mesh)
    forms.lay_on_source(owner, mesh, context.evaluated_depsgraph_get())
    holder = shown.holder(owner, forms.MODEL)
    key = holder.get(forms.KEY) if holder is not None else forms.key_of(owner)
    leave_duplicates(owner, copy)
    bpy.data.objects.remove(copy)
    holder = shown.hold_model(owner, mesh, forms.MODEL, show=True)
    holder[forms.KEY] = key
    holder[forms.SCULPTED], holder[forms.STAMP] = True, uuid.uuid4().hex
    forms.MADE_AT[forms.forms_name(owner)] = generations.generation_of(owner.name)
    shown.modifier_of(owner).show_viewport = True
    if focus:
        select_only(context, owner)
    return owner


def drop(copy):
    """Removes `copy` and its mesh, nothing stored; its source shown again."""
    owner = source_of(copy)
    mesh = copy.data
    if owner is not None:
        leave_duplicates(owner, copy)
    bpy.data.objects.remove(copy)
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)
    if owner is not None:
        owner.hide_set(False)
        HIDDEN.discard(owner.session_uid)
    return owner


def cancel(context, copy):
    object_mode(context, copy)
    owner = drop(copy)
    if owner is not None:
        select_only(context, owner)
    return owner


class OPENCLARE_OT_edit_forms(bpy.types.Operator):
    """Sculpt the Forms of this object in an object of their own, where it is, with every tool of Blender: Done
    stores them, sculpted, and the source is never touched"""

    bl_idname = "object.openclare_edit_forms"
    bl_label = "Edit Forms"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        if owner is None or forms.making(owner) or copy_of(owner) is not None:
            return False
        if forms.held(owner) is None:
            cls.poll_message_set("Make the Forms first")
            return False
        return True

    def execute(self, context):
        edit(context, object_to_remesh(context))
        return {"FINISHED"}


class OPENCLARE_OT_forms_done(bpy.types.Operator):
    """Store the sculpted Forms in the project and go back to the source"""

    bl_idname = "object.openclare_forms_done"
    bl_label = "Done"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        return source_of(context.active_object) is not None

    def execute(self, context):
        store(context, context.active_object)
        return {"FINISHED"}


class OPENCLARE_OT_forms_cancel(bpy.types.Operator):
    """Leave the sculpt of the Forms unstored and go back to the source"""

    bl_idname = "object.openclare_forms_cancel"
    bl_label = "Cancel"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        return source_of(context.active_object) is not None

    def execute(self, context):
        cancel(context, context.active_object)
        return {"FINISHED"}


class OPENCLARE_OT_make_forms_again(bpy.types.Operator):
    """Smooth the source again at the Detail Size of now: the sculpt of the Forms is lost"""

    bl_idname = "object.openclare_make_forms_again"
    bl_label = "Make Forms Again"
    bl_options = {"REGISTER", "INTERNAL"}

    @classmethod
    def poll(cls, context):
        owner = object_to_remesh(context)
        return (owner is not None and forms.detail_of(owner) > 0.0 and not forms.making(owner)
                and copy_of(owner) is None)

    def invoke(self, context, event):
        if forms.sculpted(object_to_remesh(context)):
            return context.window_manager.invoke_confirm(
                self, event, title="Make Forms Again", message="The sculpt of the Forms will be lost",
                confirm_text="Make Forms Again", icon="WARNING")
        return self.execute(context)

    def execute(self, context):
        forms.start(object_to_remesh(context))
        return {"FINISHED"}


def draw_copy(layout, copy):
    """What the panel of a copy being sculpted says: whose Forms, Done and
    Cancel."""
    owner = source_of(copy)
    layout.label(text=f"Sculpting the Forms of {owner.name}" if owner is not None else "Sculpting Forms",
                 icon="SCULPTMODE_HLT")
    row = layout.row(align=True)
    row.scale_y = 1.5
    row.operator(OPENCLARE_OT_forms_done.bl_idname, icon="CHECKMARK")
    row.operator(OPENCLARE_OT_forms_cancel.bl_idname, icon="CANCEL")


@errors.guarded
def draw_header(self, context):
    """Done and Cancel in the header of the 3D Viewport while the Forms are
    sculpted."""
    if source_of(context.active_object) is None:
        return
    row = self.layout.row(align=True)
    row.label(text="Sculpting the Forms", icon="SCULPTMODE_HLT")
    row.operator(OPENCLARE_OT_forms_done.bl_idname, icon="CHECKMARK")
    row.operator(OPENCLARE_OT_forms_cancel.bl_idname, text="", icon="CANCEL")


@errors.guarded
def left():
    """Another object made active while a copy is sculpted: the copy is
    stored, the source made active if it is the one chosen."""
    context = bpy.context
    view_layer = getattr(context, "view_layer", None)
    if view_layer is None:
        return None
    active = view_layer.objects.active
    for copy in [each for each in bpy.data.objects if source_of(each) is not None]:
        if copy == active or copy.name not in view_layer.objects:
            continue
        owner = store(context, copy, focus=False)
        if owner is not None and owner == active:
            select_only(context, owner)
        bpy.ops.ed.undo_push(message="Store the sculpted Forms")
    # A copy deleted by hand: a Cancel, its source shown again.
    for uid in list(HIDDEN):
        owner = object_of(uid)
        if owner is None or copy_of(owner) is None:
            HIDDEN.discard(uid)
            if owner is not None and owner.name in view_layer.objects:
                owner.hide_set(False)
                if view_layer.objects.active is None:
                    select_only(context, owner)
    return None


def active_changed():
    # Not here: Blender is telling, and lets no mode change meanwhile.
    bpy.app.timers.register(left, first_interval=0.0)


OWNER = object()


def watch():
    bpy.msgbus.clear_by_owner(OWNER)
    bpy.msgbus.subscribe_rna(key=(bpy.types.LayerObjects, "active"), owner=OWNER, args=(), notify=active_changed,
                             options={"PERSISTENT"})


@bpy.app.handlers.persistent
@errors.guarded
def file_loaded(*_):
    forms.stop_all()
    HIDDEN.clear()
    HIDDEN.update(source_of(each).session_uid for each in bpy.data.objects if source_of(each) is not None)
    watch()


CLASSES = (OPENCLARE_OT_edit_forms, OPENCLARE_OT_forms_done, OPENCLARE_OT_forms_cancel, OPENCLARE_OT_make_forms_again)


def register():
    bpy.types.Object.openclare_forms_of = bpy.props.PointerProperty(
        name="Forms Of", description="The object whose Forms this one is, being sculpted: Done stores them there",
        type=bpy.types.Object,
    )
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_HT_header.append(draw_header)
    bpy.app.handlers.load_post.append(file_loaded)
    watch()


def unregister():
    forms.stop_all()
    bpy.msgbus.clear_by_owner(OWNER)
    if file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(file_loaded)
    bpy.types.VIEW3D_HT_header.remove(draw_header)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    del bpy.types.Object.openclare_forms_of
