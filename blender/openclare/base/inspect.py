"""What the 3D viewport shows of a retopo project outside the tools that edit
it: the checkboxes of the panel Openclare Inspect, in the sidebar of the 3D
viewport, kept by the scene (docs/INSPECT.md).

A tool shows what it edits while it is the active tool: the Loops tool its
curves and the cut of their mirror, the Poles tool its poles. Outside it,
each is drawn only while its checkbox here is on, and the curves, the poles
and the mirror no longer at all once the project ended, the model shown
applied as the mesh of the object. Patches and helices have no tool: their
checkboxes alone show them.

The panel has two sections: the inputs of the remesh, what it reads on the
object (the curves, the cut of their mirror, the hard edges, the edges marked
sharp or as seams), and its outputs, what it made (the poles, the helices, the
patches).

The meaning of each checkbox is read where its drawing is: the curves and
the mirror by `mesh_overlay.overlay`, the marked edges by
`remesh.marked_drawn`, the poles by `remesh.poles`, the T-mesh of the
patches by `remesh.tmesh`, the helices by `remesh.helices`. The hard edges
are the preview of the Hard Edges setting (`remesh.preview`), whose toggle
belongs to the window manager.
"""

import bpy


def redraw_views(_settings=None, _context=None):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas if window.screen else ():
            if area.type == "VIEW_3D":
                area.tag_redraw()


class OpenclareInspect(bpy.types.PropertyGroup):
    """What the viewport shows of a retopo project outside its tools."""

    poles: bpy.props.BoolProperty(
        options=set(),
        name="Poles",
        description="Draw the poles of the last result on it outside the Poles tool, which always draws them",
        default=False,
        update=redraw_views,
    )
    curves: bpy.props.BoolProperty(
        options=set(),
        name="Curves",
        description="Draw the curves on the object and its results outside the Draw on Mesh tool, which always draws "
        "them; once the model shown is applied, only the tool draws them",
        default=False,
        update=redraw_views,
    )
    strict: bpy.props.BoolProperty(
        options=set(),
        name="Strict",
        description="Among the curves drawn outside the tool, those the quads keep to (Follow: Strict)",
        default=True,
        update=redraw_views,
    )
    let_go: bpy.props.BoolProperty(
        options=set(),
        name="Let Go",
        description="The curves the last remesh let go of, on a red band: those Strict it could not hold when it "
        "made nothing, or those Loose it made no edge along; drawn whatever Strict and Loose say",
        default=True,
        update=redraw_views,
    )
    loose: bpy.props.BoolProperty(
        options=set(),
        name="Loose",
        description="Among the curves drawn outside the tool, those the quads follow where they can (Follow: Loose)",
        default=True,
        update=redraw_views,
    )
    helices: bpy.props.BoolProperty(
        options=set(),
        name="Helices",
        description="Draw on the result its edge loops that are helices: those that come back beside themselves, "
        "the same way round, along a whole turn",
        default=False,
        update=redraw_views,
    )
    patches: bpy.props.BoolProperty(
        options=set(),
        name="Patches",
        description="Draw over the object the T-mesh of its last remesh: its rectangles, the patches the quads are "
        "laid in, each in a soft colour, with their borders and the cuts of the layout",
        default=False,
        update=redraw_views,
    )
    marked_sharp: bpy.props.BoolProperty(
        options=set(),
        name="Marked Sharp",
        description="Draw on the object the edges of its mesh marked sharp, in the colour of the curves marked Sharp: "
        "what Convert to Mesh Overlay makes curves of",
        default=False,
        update=redraw_views,
    )
    marked_seams: bpy.props.BoolProperty(
        options=set(),
        name="Marked Seams",
        description="Draw on the object the edges of its mesh marked as seams, in the colour of the curves marked "
        "Seam: what Convert to Mesh Overlay makes curves of",
        default=False,
        update=redraw_views,
    )
    symmetry: bpy.props.BoolProperty(
        options=set(),
        name="Symmetry",
        description="Draw the cut of the mirror of the curves on the object outside the Draw on Mesh tool, which "
        "always draws it",
        default=False,
        update=redraw_views,
    )


class Defaults:
    """What `of` gives where no scene holds the checkboxes: each as it is by
    default."""

    def __getattr__(self, name):
        return OpenclareInspect.bl_rna.properties[name].default


def of(context=None):
    """The checkboxes of the scene of `context` (of Blender's context by
    default)."""
    scene = getattr(context or bpy.context, "scene", None)
    found = getattr(scene, "openclare_inspect", None)
    return found if found is not None else Defaults()


def active_tool(context):
    """The idname of the active tool of Object Mode, or None."""
    workspace = getattr(context, "workspace", None)
    tool = workspace.tools.from_space_view3d_mode("OBJECT", create=False) if workspace is not None else None
    return tool.idname if tool is not None else None


def register():
    bpy.utils.register_class(OpenclareInspect)
    bpy.types.Scene.openclare_inspect = bpy.props.PointerProperty(type=OpenclareInspect)


def unregister():
    del bpy.types.Scene.openclare_inspect
    bpy.utils.unregister_class(OpenclareInspect)
