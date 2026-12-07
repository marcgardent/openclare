"""Which model of a remesh a result shows, chosen in its Modifiers panel:
the source it was remeshed from, the draft (its loops left as they come) or
the refined mesh (its loops closed). A Geometry Nodes modifier at the end of
the stack of the result, "openclare Show", has a menu of the three: Source
reads the original by Object Info, Draft reads a hidden object that holds
the draft, Refined lets the mesh of the result through. It is Blender's own:
the choice is undone as any other, and Apply makes the model shown the mesh
of the result. Nothing of the add-on watches it. The original, which lies
where the result does, is hidden once the result is made, so that one model
is seen at a time; its mesh is never touched.
"""

import re

import bpy

GROUP = "openclare Show"
MODIFIER = "openclare Show"
CHOICES = ("Source", "Draft", "Refined")


def group():
    """The node group of the modifier, made once per file."""
    there = bpy.data.node_groups.get(GROUP)
    if there is not None and there.bl_idname == "GeometryNodeTree":
        return there
    tree = bpy.data.node_groups.new(GROUP, "GeometryNodeTree")
    sockets = tree.interface
    sockets.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    shown = sockets.new_socket("Show", in_out="INPUT", socket_type="NodeSocketMenu")
    shown.description = "Which model of the remesh is shown: Apply makes it the mesh of the result"
    sockets.new_socket("Source", in_out="INPUT", socket_type="NodeSocketObject")
    sockets.new_socket("Draft", in_out="INPUT", socket_type="NodeSocketObject")
    sockets.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = tree.nodes, tree.links
    given, made = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    switch = nodes.new("GeometryNodeMenuSwitch")
    switch.data_type = "GEOMETRY"
    switch.enum_items.clear()
    for name in CHOICES:
        switch.enum_items.new(name)
    source, draft = nodes.new("GeometryNodeObjectInfo"), nodes.new("GeometryNodeObjectInfo")
    for info in (source, draft):
        # Where the object is, seen from the result: the same place.
        info.transform_space = "RELATIVE"
    links.new(given.outputs["Show"], switch.inputs["Menu"])
    links.new(given.outputs["Source"], source.inputs["Object"])
    links.new(given.outputs["Draft"], draft.inputs["Object"])
    links.new(source.outputs["Geometry"], switch.inputs["Source"])
    links.new(draft.outputs["Geometry"], switch.inputs["Draft"])
    links.new(given.outputs["Geometry"], switch.inputs["Refined"])
    links.new(switch.outputs[0], made.inputs["Geometry"])
    given.location, source.location, draft.location = (-500, 0), (-250, 150), (-250, -150)
    switch.location, made.location = (50, 0), (300, 0)
    return tree


def socket(modifier, name):
    """The input `name` of the modifier: its `value` is what is set there."""
    tree = modifier.node_group
    key = next(item.identifier for item in tree.interface.items_tree
               if getattr(item, "in_out", None) == "INPUT" and item.name == name)
    return getattr(modifier.properties.inputs, key)


def modifier_of(result):
    found = result.modifiers.get(MODIFIER)
    return found if found is not None and found.type == "NODES" else None


def choice(result):
    """The model the modifier of `result` shows: one of `CHOICES`, or None
    without the modifier."""
    modifier = modifier_of(result)
    if modifier is None:
        return None
    return socket(modifier, "Show").value


def choose(result, name):
    """Shows the model `name` (one of `CHOICES`), as the menu would."""
    socket(modifier_of(result), "Show").value = name
    result.update_tag()


def draft_holder(result, mesh):
    """The hidden object that holds the draft of `result`, made if need be,
    with `mesh`: beside the result, parented to it, never selected."""
    holder = result.openclare_draft
    if holder is None:
        holder = bpy.data.objects.new(f"{result.name} draft", mesh)
        for collection in result.users_collection:
            collection.objects.link(holder)
        holder.parent = result
        holder.hide_render, holder.hide_select = True, True
        result.openclare_draft = holder
    else:
        holder.data = mesh
    holder.matrix_parent_inverse.identity()
    holder.matrix_basis.identity()
    try:
        holder.hide_set(True)
    except RuntimeError:  # not in the view layer
        pass
    return holder


def record(result, draft, refined):
    """What `result`, the object of a remesh holding the mesh just made,
    keeps and shows: the meshes of its draft and refined mesh, either None
    (the triangles have no draft, a Draft no refined mesh). With a draft,
    the modifier is put at the end of its stack and shows the newest of the
    two; a mesh it held before and no longer does is removed if nothing else
    uses it."""
    holder = result.openclare_draft
    before = holder.data if holder is not None else None
    if draft is None:
        if holder is not None:
            result.openclare_draft = None
            bpy.data.objects.remove(holder)
        modifier = modifier_of(result)
        if modifier is not None:
            result.modifiers.remove(modifier)
    else:
        holder = draft_holder(result, draft)
        modifier = modifier_of(result)
        if modifier is None:
            modifier = result.modifiers.new(MODIFIER, "NODES")
            # Edited, the mesh of the result is what is seen.
            modifier.show_in_editmode = False
        tree = group()
        if modifier.node_group != tree:
            modifier.node_group = tree
        socket(modifier, "Source").value = result.openclare_source
        socket(modifier, "Draft").value = holder
        # Last whatever is added after it (Multires, say), for Apply to
        # give the model shown.
        modifier.use_pin_to_last = True
        choose(result, "Refined" if refined is not None else "Draft")
        # One model at a time: the original, which lies where the result
        # does, is hidden; Source shows it through the result, and Select
        # Original brings it back to edit it.
        source = result.openclare_source
        if source is not None:
            try:
                source.hide_set(True)
            except RuntimeError:  # not in the view layer
                pass
    if before is not None and before not in (draft, refined) and before.users == 0:
        bpy.data.meshes.remove(before)
    if draft is not None and refined is not None and draft != refined:
        base = re.sub(r"( draft)?(\.\d{3})?$", "", refined.name)
        draft.name = f"{base} draft"
        refined.name = base


def register():
    bpy.types.Object.openclare_draft = bpy.props.PointerProperty(
        name="Draft",
        description="The hidden object that holds the draft of this result, its loops left as they come",
        type=bpy.types.Object,
    )


def unregister():
    del bpy.types.Object.openclare_draft
