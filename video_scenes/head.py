"""What the scenes on the head of assets/demo.blend share: the head ready to be
remeshed in a window framed for the video, and where the tools are."""

import bpy
import numpy

from follow import along_curve
from stage import expect, module

# The eye, in the scene.
EYE = (0.2647, -0.9725, 0.2824)
# How much higher the 3D viewport ends than in the file, in pixels: the buttons
# of the panel openclare come above what a phone writes at the foot of a video.
RAISED = 220


def prepare(stage, largest_quad):
    """What the video does not show: the head selected and set up for a remesh
    (the button Skip of the wizard), the Properties editor on its modifiers with
    the panel Density folded. Returns the head."""
    owner = bpy.context.view_layer.objects.active
    owner.select_set(True)
    with stage.override():
        bpy.ops.object.openclare_setup()
        bpy.ops.object.openclare_setup_go(action="SKIP")
    owner.oc1_settings.largest_quad = largest_quad
    shown = stage.area().spaces.active.overlay
    shown.show_cursor = shown.show_object_origins = shown.show_floor = shown.show_axis_x = shown.show_axis_y = False
    with stage.override():
        # The stroke under the mouse, and not behind it on a rope.
        bpy.ops.wm.tool_set_by_id(name="openclare.loops")
        tool = bpy.context.workspace.tools.from_space_view3d_mode("OBJECT")
        tool.operator_properties("object.openclare_draw_loop").rope = 0.0
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
    yield from frame_panels(stage)
    return owner


def frame_panels(stage):
    properties = stage.area("PROPERTIES")
    properties.spaces.active.context = "MODIFIER"
    with bpy.context.temp_override(window=stage.window, screen=stage.window.screen):
        bpy.ops.screen.area_move(x=stage.width // 2, y=stage.area().y - 1, delta=RAISED)
    yield from stage.run(4)
    region = stage.region("PROPERTIES")
    at = (region.x + region.width * 0.4, region.y + region.height * 0.5)
    stage.put(at)
    for _ in range(30):
        stage.event("WHEELUPMOUSE", "PRESS")
        yield
    # The first panel is Density: its title is under the button Add Modifier.
    add = yield from stage.button('bpy.ops.wm.call_menu(name="OBJECT_MT_modifier_add")')
    stage.put((at[0], add[1] - 52))
    stage.event("LEFTMOUSE", "PRESS")
    stage.event("LEFTMOUSE", "RELEASE")
    # Blender folds it over a moment.
    yield from stage.run(20)
    stage.put(rest(stage))
    yield from stage.run()


def rest(stage):
    """Where the mouse waits, off what there is to see."""
    region = stage.region()
    return region.x + region.width * 0.8, region.y + region.height * 0.1


def show_edges(stage):
    """The edges of the head, in white: in the orange of the active object, they
    are lost on the red of its material."""
    bpy.context.preferences.themes[0].view_3d.object_active = (0.95, 0.95, 0.95)
    shown = stage.area().spaces.active.overlay
    shown.show_wireframes, shown.wireframe_opacity = True, 1.0


def show_curves(owner, show):
    """The eye of the Mesh Overlay of the head."""
    module("mesh_overlay.loops").layer(owner.data).show = show


def draw_button(stage):
    """The middle of Draw in the column of the tool Draw on Mesh."""
    tool_state = module("mesh_overlay.tool_state")
    with stage.override():
        _, buttons = tool_state.column_layout(bpy.context)
    _, x, y, size = next(button for button in buttons if button[0] == tool_state.MODES["DRAW"])
    region = stage.region()
    return region.x + x + size / 2.0, region.y + y + size / 2.0


def remeshing():
    return module("remesh.job").RUNNING is not None


def shown_model(owner):
    """Which model the head shows: Source, Draft or Refined."""
    return module("remesh.shown").choice(owner)


def curves_of(owner):
    """The curves drawn on the head: for each, its points in the space of the
    head, and whether it is closed."""
    loops = module("mesh_overlay.loops")
    return [(numpy.array([tuple(point) for point in loops.points_of(one)]), one.closed)
            for one in loops.layer(owner.data).items]


def followed(owner, curve):
    """What `along_curve` says of the mesh the head shows."""
    mesh = owner.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    vertices, edges = numpy.empty(len(mesh.vertices) * 3), numpy.empty(len(mesh.edges) * 2, int)
    mesh.vertices.foreach_get("co", vertices)
    mesh.edges.foreach_get("vertices", edges)
    return along_curve(vertices.reshape(-1, 3), edges.reshape(-1, 2), curve)


def remeshed_without_curves(stage, owner):
    """The head remeshed again with no curve followed, off the video."""
    overlay = module("mesh_overlay.loops").layer(owner.data).name
    with stage.override():
        bpy.ops.object.openclare_follow_overlay(overlay=overlay, follow=False)
        bpy.ops.object.openclare_remesh("INVOKE_DEFAULT")
    expect(remeshing(), "the remesh without the curve did not start")
    yield from stage.quietly(lambda: not remeshing())
    expect(shown_model(owner) == "Refined", "the remesh without the curve made nothing")
