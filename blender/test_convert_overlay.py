"""Curves along edges written into new Mesh Overlays, which the remesh then
follows; and Openclare Inspect, which shows those edges among the inputs of the
remesh, apart from its outputs.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_convert_overlay.py"""

import pathlib
import sys

import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
import curves_of_edges  # noqa: E402
from openclare.mesh_overlay import edit_session  # noqa: E402
from openclare.remesh import curves, marked_drawn, settings  # noqa: E402

openclare.register()
context = bpy.context

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
bpy.ops.mesh.primitive_cube_add()
cube = context.active_object
mesh = cube.data
cube.oc1_settings.project_enabled = True


def edges_along(axis_values):
    """The edges of the cube whose two ends have z of the given values."""
    return [edge.index for edge in mesh.edges
            if sorted(round(mesh.vertices[v].co.z) for v in edge.vertices) == axis_values]


# The four edges round the top marked sharp, the four upright edges marked
# as seams.
top, upright = edges_along([1, 1]), edges_along([-1, 1])
assert len(top) == 4 and len(upright) == 4
sharp = numpy.zeros(len(mesh.edges), bool)
sharp[top] = True
attribute = mesh.attributes.get("sharp_edge") or mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
attribute.data.foreach_set("value", sharp)
for k in upright:
    mesh.edges[k].use_seam = True

# Marked sharp: curves marked Sharp in a new overlay, followed.
assert curves_of_edges.write(cube, "SHARP")[1] == 1
overlays = mesh.oc1_overlays
assert [one.name for one in overlays.items] == ["Marked Sharp"] and overlays.active == 0
made = overlays.items[0]
assert len(made.items) == 1 and made.items[0].sharp and not made.items[0].seam and made.items[0].closed
assert curves.followed(cube) == ["Marked Sharp"]
assert len(curves.loops_of(cube, None)[0]) == 1


def off_the_edges(points):
    """How far the farthest of `points` is from the nearest edge of the cube
    of side 2."""
    return float(numpy.sort(1.0 - numpy.abs(numpy.asarray(points)), axis=1)[:, :2].max())


def check_controls(owner, overlay, counts):
    """The curves of `overlay` have control points, `counts` of them, all
    corners of the cube; laid again, as an edit does, they stay on its
    edges."""
    for k, loop in enumerate(overlay.items):
        assert len(loop.controls) == counts, (loop.name, len(loop.controls))
        for control in loop.controls:
            assert control.corner and all(abs(abs(x) - 1.0) < 1e-6 for x in control.co), tuple(control.co)
        session = edit_session.Session(context, owner, k)
        line, torn = session.lay(session.curve, session.closed)
        assert not torn and off_the_edges(line) < 1e-4, (loop.name, torn, off_the_edges(line))


# The ring is a curve of four control points, the corners of the top.
check_controls(cube, made, 4)

# Marked as seams: four curves marked Seam, in an overlay of their own.
seams, count = curves_of_edges.write(cube, "SEAMS")
assert count == 4 and all(loop.seam and not loop.sharp for loop in seams.items)

# Hard edges: plain curves, the result carries no Sharp it was not given.
assert curves_of_edges.write(cube, "HARD")[1] == 12
assert [one.name for one in overlays.items] == ["Marked Sharp", "Marked Seams", "Hard Edges"] and overlays.active == 2
plain = overlays.items[2]
assert not any(loop.sharp or loop.seam for loop in plain.items)
assert curves.followed(cube) == ["Marked Sharp", "Marked Seams", "Hard Edges"]
# Each a curve of two control points, that stays on its edge when it is laid.
check_controls(cube, plain, 2)
# Dropped by unticking it: kept, no longer followed.
assert bpy.ops.object.openclare_follow_overlay(overlay="Hard Edges", follow=False) == {"FINISHED"}
assert curves.followed(cube) == ["Marked Sharp", "Marked Seams"] and len(overlays.items) == 3
print("OVERLAYS: written from edges, followed at once, dropped by unticking")

# With a mirror, only the curves on the side drawn on: the mirror gives the
# others. The uprights across X: two at +X kept.
cube.oc1_settings.symmetry = "X"
mirrored, count = curves_of_edges.write(cube, "SEAMS")
assert count == 2 and all(loop.points[0].co[0] > 0 for loop in mirrored.items)
cube.oc1_settings.symmetry = "NONE"
print("MIRROR: the curves of one side only")

# Openclare Inspect: the inputs, the marked edges among them, apart from the
# outputs.
boxes = context.scene.oc1_inspect
assert not boxes.marked_sharp and not boxes.marked_seams
assert marked_drawn.marks_shown(context) == []
boxes.marked_sharp = boxes.marked_seams = True
assert marked_drawn.marks_shown(context) == ["sharp", "seam"]
assert marked_drawn.summary(context) == "4 sharp, 4 seam edges", marked_drawn.summary(context)
assert marked_drawn.colour_of("sharp") == curves.colour_of(made.items[0])
assert marked_drawn.colour_of("seam") == curves.colour_of(overlays.items[1].items[0])
assert len(marked_drawn.points_of(mesh, "sharp")) == 8


class Recorder:
    """A layout that writes down what the panel draws: labels and props."""

    def __init__(self, log):
        self.log = log
        self.active = True

    def label(self, text="", **_):
        self.log.append(("label", text))

    def prop(self, data, name, text=None, **_):
        self.log.append(("prop", name if text is None else text))

    def column(self, **_):
        return self

    row = column

    def separator(self, **_):
        pass


log = []
panel = bpy.types.OPENCLARE_PT_inspect
panel.draw(type("Panel", (), {"layout": Recorder(log)})(), context)
said = [text for kind, text in log]
assert said.index("Inputs") < said.index("curves") < said.index("Hard Edges") < said.index("marked_sharp")
assert said.index("marked_seams") < said.index("Outputs") < said.index("poles") < said.index("patches"), said
assert "symmetry" in said[: said.index("Outputs")]
print("INSPECT: Inputs and Outputs apart, the marked edges among the inputs")

openclare.unregister()
print("ALL OK")
