"""Curves from Edges, in the panel of the overlays: one kind of edges
of the object, hard, marked sharp or marked as seams, made curves of a
Mesh Overlay, new or existing (appended or replaced), which the remesh then
follows; the answers of Enable Remesh Project made curves the same way; the
settings of before that read those edges no longer read, and said to be;
and Openclare Inspect, which shows those edges among the inputs of the
remesh, apart from its outputs.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_convert_overlay.py"""

import math
import pathlib
import sys

import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import convert as overlay_convert, edit_session  # noqa: E402
from openclare.remesh import convert, curves, marked_drawn, settings  # noqa: E402

openclare.register()
context = bpy.context

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
bpy.ops.mesh.primitive_cube_add()
cube = context.active_object
mesh = cube.data
cube.openclare.project_enabled = True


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

# The runs: the top a closed ring of four; the uprights four open runs.
lines = convert.lines_of(cube, "SHARP")
assert len(lines) == 1 and lines[0][1] and len(lines[0][0]) == 4, lines
assert all(abs(point[2] - 1.0) < 1e-6 for point in lines[0][0])
lines = convert.lines_of(cube, "SEAMS")
assert len(lines) == 4 and not any(closed for _, closed in lines) and all(len(points) == 2 for points, _ in lines)
# A cube has twelve hard edges, at the angle given.
hard = convert.lines_of(cube, "HARD", math.radians(30.0))
assert sum(len(points) - (0 if closed else 1) for points, closed in hard) == 12, hard
print("SOURCES: marked sharp, marked seams and hard edges joined into runs")

# The popup: the source chosen alone, the destination new or one of the mesh.
known = bpy.ops.object.openclare_convert_to_overlay.get_rna_type().properties
assert [one.key for one in overlay_convert.hooks.convert_sources()] == ["HARD", "SHARP", "SEAMS"]
assert not known["source"].is_enum_flag
# The name the artist reads, in the menu and the popup title.
assert bpy.ops.object.openclare_convert_to_overlay.get_rna_type().name == "Curves from Edges"
# All locked: the quads keep to them, or the remesh says which it could not
# follow.
assert all(one.attributes["locked"] for one in overlay_convert.hooks.convert_sources())
assert [item[0] for item in overlay_convert.destinations(None, context)] == ["NEW"]

# Marked Sharp into a new overlay: curves marked Sharp, the overlay followed.
assert bpy.ops.object.openclare_convert_to_overlay(source="SHARP", destination="NEW", name="Sharp") == {"FINISHED"}
overlays = mesh.mesh_overlays
assert [one.name for one in overlays.items] == ["Sharp"] and overlays.active == 0
made = overlays.items[0]
assert len(made.items) == 1 and made.items[0].sharp and not made.items[0].seam and made.items[0].closed
assert curves.followed(cube) == ["Sharp"]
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

# Marked Seams into the same overlay: added to its curves.
assert [item[0] for item in overlay_convert.destinations(None, context)] == ["NEW", "#0"]
assert bpy.ops.object.openclare_convert_to_overlay(source="SEAMS", destination="#0") == {"FINISHED"}
assert len(made.items) == 5 and all(loop.seam and not loop.sharp for loop in made.items[1:])
assert [one.name for one in overlays.items] == ["Sharp"]
# Replace: the curves of the overlay deleted, these in their place.
assert bpy.ops.object.openclare_convert_to_overlay(source="SEAMS", destination="#0", mode="REPLACE") == {"FINISHED"}
assert len(made.items) == 4 and all(loop.seam for loop in made.items)
assert bpy.ops.object.openclare_convert_to_overlay(source="SHARP", destination="#0", mode="REPLACE") == {"FINISHED"}
assert bpy.ops.object.openclare_convert_to_overlay(source="SEAMS", destination="#0") == {"FINISHED"}
assert len(made.items) == 5 and made.items[0].sharp

# Hard edges into a second new overlay, named after them: plain curves, the
# result carries no Sharp it was not given. Both overlays followed.
assert bpy.ops.object.openclare_convert_to_overlay(source="HARD", destination="NEW", name="Hard Edges") == {"FINISHED"}
assert [one.name for one in overlays.items] == ["Sharp", "Hard Edges"] and overlays.active == 1
plain = overlays.items[1]
assert plain.items and not any(loop.sharp or loop.seam for loop in plain.items)
assert curves.followed(cube) == ["Sharp", "Hard Edges"]
# Each a curve of two control points, that stays on its edge when it is laid.
assert len(plain.items) == 12
check_controls(cube, plain, 2)
# Dropped by unticking it: kept, no longer followed.
assert bpy.ops.object.openclare_follow_overlay(overlay="Hard Edges", follow=False) == {"FINISHED"}
assert curves.followed(cube) == ["Sharp"] and len(overlays.items) == 2
print("CONVERT: new or existing overlay, appended or replaced, its marks by its source, followed at once, dropped by unticking")

# With a mirror, only the curves on the side drawn on: the mirror gives the
# others. The uprights across X: two at +X kept.
cube.openclare.symmetry = "X"
assert bpy.ops.object.openclare_convert_to_overlay(source="SEAMS", destination="NEW", name="Mirrored") == {"FINISHED"}
mirrored = overlays.items[2]
assert len(mirrored.items) == 2, len(mirrored.items)
assert all(loop.points[0].co[0] > 0 for loop in mirrored.items)
cube.openclare.symmetry = "NONE"
print("MIRROR: the curves of one side only")

# Enable Remesh Project with the Default answers on a cube: no hard edge
# sought; with the answer of the questions, its hard edges made curves of an
# overlay of their own, followed; no setting of before set.
from openclare.remesh import setup  # noqa: E402

bpy.ops.mesh.primitive_cube_add(location=(5.0, 0.0, 0.0))
box = context.active_object
setup.enable(box, setup.default_answers())
assert not len(box.data.mesh_overlays.items) and not curves.followed(box)
setup.enable(box, setup.Answers(hard=True))
assert [one.name for one in box.data.mesh_overlays.items] == ["Hard Edges"]
assert len(box.data.mesh_overlays.items[0].items) == 12 and curves.followed(box) == ["Hard Edges"]
assert not settings.legacy_inputs(box.openclare)
# A file of before that followed its marked sharp edges: said, until
# understood.
box.openclare.use_marked_sharp = True
assert settings.legacy_inputs(box.openclare) == ["Marked Sharp"]
assert bpy.ops.object.openclare_forget_inputs() == {"FINISHED"}
assert not settings.legacy_inputs(box.openclare)
bpy.context.view_layer.objects.active = cube
print("ENABLE: the hard edges of the answers made curves")

# Openclare Inspect: the inputs, the marked edges among them, apart from the
# outputs.
boxes = context.scene.openclare_inspect
assert not boxes.marked_sharp and not boxes.marked_seams
assert marked_drawn.marks_shown(context) == []
boxes.marked_sharp = boxes.marked_seams = True
assert marked_drawn.marks_shown(context) == ["sharp", "seam"]
assert marked_drawn.summary(context) == "4 sharp, 4 seam edges", marked_drawn.summary(context)
assert marked_drawn.colour_of("sharp") == curves.colour_of(made.items[0])
assert marked_drawn.colour_of("seam") == curves.colour_of(made.items[1])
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
