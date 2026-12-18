"""The seams a result carries: those of the curves marked Seam, and with
Marked Seams on, the edges marked as seams on the original.

    blender -b --factory-startup --python-exit-code 1 --python blender/test_seam_marks.py

A run of edges marked as seams is followed as a curve marked Seam would
be: the result has a line of edges along it, marked as seams, and no other
edge is. Nothing is marked sharp for it.
"""

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh.edges import chains_of  # noqa: E402

openclare.register()

# The runs of edges: a path, a ring, and a cross whose arms meet at its
# middle, each arm a run of its own.
runs = sorted((sorted(run) if closed else run, closed) for run, closed in chains_of([(0, 1), (1, 2), (2, 3)]))
assert runs == [([0, 1, 2, 3], False)] or runs == [([3, 2, 1, 0], False)], runs
runs = chains_of([(5, 6), (6, 7), (7, 5)])
assert len(runs) == 1 and runs[0][1] and sorted(runs[0][0]) == [5, 6, 7], runs
runs = chains_of([(0, 1), (1, 9), (2, 3), (3, 9), (4, 9), (5, 9)])
assert len(runs) == 4 and not any(closed for _, closed in runs), runs
assert sorted(len(run) for run, _ in runs) == [2, 2, 3, 3], runs
assert all(run[0] == 9 or run[-1] == 9 for run, _ in runs), runs


def alone(obj):
    for other in bpy.context.selected_objects:
        other.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


HEIGHT = -0.3


def ball(location):
    """A ball of 64 rings with a ring of its edges marked as a seam at
    height about `HEIGHT`, closed, and the edges of one meridian from it up
    to the ring at about 0.5, open."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=64, radius=1.0, location=location)
    obj = bpy.context.active_object
    mesh = obj.data
    heights = sorted({round(vertex.co.z, 5) for vertex in mesh.vertices})
    low = min(heights, key=lambda z: abs(z - HEIGHT))
    high = min(heights, key=lambda z: abs(z - 0.5))
    for edge in mesh.edges:
        a, b = (mesh.vertices[v].co for v in edge.vertices)
        ring = abs(a.z - low) < 1e-4 and abs(b.z - low) < 1e-4
        meridian = (abs(a.y) < 1e-5 and abs(b.y) < 1e-5 and a.x > 0 and b.x > 0
                    and low - 1e-4 <= min(a.z, b.z) and max(a.z, b.z) <= high + 1e-4 and abs(a.z - b.z) > 1e-6)
        edge.use_seam = ring or meridian
    settings = obj.openclare
    settings.quads, settings.adaptive_size = 600, 0.0
    return obj, low, high


def remeshed(obj):
    alone(obj)
    assert bpy.ops.object.openclare_remesh() == {"FINISHED"}
    return bpy.context.active_object


# Marked Seams off, the default: the seams of the original are not read.
obj, low, high = ball((0.0, 0.0, 0.0))
assert not obj.openclare.use_marked_seams
mesh = remeshed(obj).data
assert not any(edge.use_seam for edge in mesh.edges), "seams nobody asked for"

# On: a ring of edges at the height of the ring, all of it seams, and a line
# along the meridian; no other edge, and nothing sharp.
obj.openclare.use_marked_seams = True
result = remeshed(obj)
mesh = result.data
seams = [edge for edge in mesh.edges if edge.use_seam]
ring = {vertex.index for vertex in mesh.vertices if abs(vertex.co.z - low) < 0.01}
along_ring = [edge for edge in mesh.edges if set(edge.vertices) <= ring]
on_meridian = [edge for edge in seams if all(abs(mesh.vertices[v].co.y) < 0.01 and mesh.vertices[v].co.x > 0
                                              for v in edge.vertices)]
print("MARKED SEAMS:", len(seams), "seam edges,", len(along_ring), "along the ring,", len(on_meridian), "on the meridian")
assert len(along_ring) >= 12 and all(edge.use_seam for edge in along_ring), (len(along_ring), len(seams))
assert len(on_meridian) >= 3, len(on_meridian)
# No other: both ends of each seam on the ring or on the meridian (where the
# meridian meets the ring, an edge may cut across from one to the other).
meridian = {vertex.index for vertex in mesh.vertices if abs(vertex.co.y) < 0.01 and vertex.co.x > 0}
assert all(set(edge.vertices) <= ring | meridian for edge in seams), len(seams)
assert not any(edge.use_edge_sharp for edge in mesh.edges)
report = result[openclare.remesh.report.REPORT]
assert int(report["curve_seams"]) == len(seams), dict(report)

# Experimental: with the experimental features hidden, the setting is not
# read, and the seams of the original are not either.
openclare.remesh.experimental.assumed = False
mesh = remeshed(obj).data
assert not any(edge.use_seam for edge in mesh.edges), "Marked Seams read while hidden"
openclare.remesh.experimental.assumed = True

# With a curve of the overlay marked Seam too: both are seams on the result.
from openclare.mesh_overlay.loops import add  # noqa: E402

radius = math.sqrt(1.0 - 0.6 ** 2)
add(obj.data, [(radius * math.cos(2 * math.pi * k / 96), radius * math.sin(2 * math.pi * k / 96), -0.6)
               for k in range(96)], True, (False, True), "Seam")
mesh = remeshed(obj).data
drawn = {vertex.index for vertex in mesh.vertices if abs(vertex.co.z + 0.6) < 0.01}
along_drawn = [edge for edge in mesh.edges if set(edge.vertices) <= drawn]
print("WITH A CURVE:", sum(edge.use_seam for edge in mesh.edges), "seam edges,", len(along_drawn), "along the curve")
assert len(along_drawn) >= 12 and all(edge.use_seam for edge in along_drawn)
assert all(edge.use_seam for edge in mesh.edges if set(edge.vertices) <= {v.index for v in mesh.vertices
                                                                           if abs(v.co.z - low) < 0.01})

print("SEAM MARKS OK")
