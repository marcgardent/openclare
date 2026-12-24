"""Every overlay of a mesh follows it, not the active one alone
(docs/MESH_OVERLAY.md SUI-06): inactive, hidden, pinned, in Object Mode and in
Edit Mode, through a move of the vertices and a change of the faces; made
active after, its curves are already where they should be. The line between
two control points is laid again on the surface as it is now (SEG-02,
SUI-02), and twice gives the same (SUI-12). The pieces of a face cut have
each a number of their own, so that deleting the one under a curve cuts it
(FAC-09), an undo in Edit Mode taking nothing away. A file whose inactive
overlays were left behind by an openclare of before: they follow where they
can, else are laid on the mesh with all their points, and the status bar
says so.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_overlay_follow.py"""

import math
import pathlib
import sys
import tempfile
import traceback

import bmesh
import bpy
import numpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import mesh_surface  # noqa: E402
from openclare.mesh_overlay import anchor, draw, edit_session, loops, pin_cycles, pins, point_edits  # noqa: E402

openclare.register()
MARKS = (False, False)
TURN = 0.6


def looks():
    bpy.context.view_layer.update()
    for _ in range(5):
        anchor.step(bpy.context)
        bpy.context.view_layer.update()


def fresh(maker):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    maker()
    return bpy.context.active_object


def ball():
    return fresh(lambda: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5))


def grid(cuts=40):
    return fresh(lambda: bpy.ops.mesh.primitive_grid_add(x_subdivisions=cuts, y_subdivisions=cuts, size=2.0))


def ring(z, count=240):
    radius = math.sqrt(1.0 - z * z)
    return [(radius * math.cos(a), radius * math.sin(a), z) for a in (2 * math.pi * k / count for k in range(count))]


def drawn(owner, points, closed, tolerance=0.02):
    draw.kept(bpy.context, owner, points, closed, MARKS, None, tolerance)


def overlay(owner, n):
    return owner.data.mesh_overlays.items[n]


def line(owner, n, k=0):
    return loops.points_of(overlay(owner, n).items[k]).astype(numpy.float64)


def controls(owner, n, k=0):
    return numpy.array([tuple(c.co) for c in overlay(owner, n).items[k].controls], numpy.float64)


def bend(owner, change):
    """The vertices of `owner` moved to `change`(positions), as a script or a
    modifier applied would, out of Edit Mode."""
    mesh = owner.data
    flat = numpy.empty(3 * len(mesh.vertices), numpy.float32)
    mesh.vertices.foreach_get("co", flat)
    mesh.vertices.foreach_set("co", change(flat.reshape(-1, 3).astype(numpy.float64)).astype(numpy.float32).reshape(-1))
    mesh.update()


def twisted(points):
    angle = TURN * (points[:, 2] + 1.0) / 2.0
    cos, sin = numpy.cos(angle), numpy.sin(angle)
    return numpy.stack([cos * points[:, 0] - sin * points[:, 1], sin * points[:, 0] + cos * points[:, 1], points[:, 2]], 1)


def off_surface(owner, points):
    tree = mesh_surface.surface_tree(bpy.context, owner)
    return max(tree.find_nearest(tuple(point))[3] for point in points)


def three_overlays(owner):
    """A ring in each of three overlays, the last hidden; the first active."""
    for n, z in enumerate((0.4, 0.0, -0.4)):
        loops.add_layer(owner.data, f"Overlay {n}")
        drawn(owner, ring(z), True)
    overlay(owner, 2).show = False
    owner.data.mesh_overlays.active = 0
    looks()


def every_overlay_follows():
    owner = ball()
    three_overlays(owner)
    assert all(one.items[0].anchored for one in owner.data.mesh_overlays.items), "an overlay not active is not anchored"
    before = [controls(owner, n) for n in range(3)]
    bend(owner, twisted)
    looks()
    for n in range(3):
        off = numpy.linalg.norm(controls(owner, n) - twisted(before[n]), axis=1).max()
        assert off < 2e-3, f"overlay {n} did not follow ({off:.3f} off)"
        assert off_surface(owner, line(owner, n)) < 1e-5, f"the line of overlay {n} left the surface"
    assert owner.data.mesh_overlays.active == 0, "following changed the active overlay"
    # Made active after: already in its place.
    there = line(owner, 1)
    owner.data.mesh_overlays.active = 1
    looks()
    assert numpy.array_equal(there, line(owner, 1)), "a curve moved when its overlay was made active"


def same_twice():
    """Computed again with no change in between, nothing moves (SUI-12)."""
    owner = ball()
    three_overlays(owner)
    bend(owner, twisted)
    looks()
    there = [line(owner, n) for n in range(3)]
    anchor.STATE["followed"].clear()
    assert not anchor.follow(bpy.context, owner), "a curve moved with no change of the mesh"
    bend(owner, lambda points: points)
    looks()
    assert all(numpy.array_equal(a, line(owner, n)) for n, a in enumerate(there)), "the same mesh gave other lines"


def pins_of_two_overlays():
    """The pins of an inactive overlay stay together; and the points of two
    overlays, of the same ids, are not taken one for the other."""
    owner = ball()
    for n, z in enumerate((0.3, -0.3)):
        loops.add_layer(owner.data, f"Overlay {n}")
        drawn(owner, ring(z), True)
        drawn(owner, [(0.0, -math.cos(a), math.sin(a)) for a in (-0.6 + 1.2 * k / 60 for k in range(61))], False)
        said = pins.pin_inside(bpy.context, owner, {}, [0, 1], lambda place: place[1] < 0.0)
        assert "Pinned" in said, said
    owner.data.mesh_overlays.active = 0
    looks()
    there = [controls(owner, 1, k) for k in range(2)]
    # In overlay 1, worked in after overlay 0, nothing was dragged.
    owner.data.mesh_overlays.active = 1
    moved = edit_session.impose(bpy.context, owner, {0}, settle=True)
    assert not moved and all(numpy.array_equal(a, controls(owner, 1, k)) for k, a in enumerate(there)), \
        "a point of one overlay was taken for one of another"
    owner.data.mesh_overlays.active = 0
    bend(owner, lambda points: twisted(points) * (1.0, 1.3, 1.0))
    looks()
    for n in range(2):
        found = pin_cycles.by_id(overlay(owner, n))
        (group,) = pin_cycles.groups(found)
        a, b = (tuple(found[one][2].co) for one in group)
        assert math.dist(a, b) < 1e-4, f"the pin of overlay {n} came apart ({math.dist(a, b)})"


def faces_deleted_under_inactive():
    owner = ball()
    three_overlays(owner)
    where = numpy.array((math.cos(1.0), math.sin(1.0), 0.0))
    bpy.ops.object.mode_set(mode="EDIT")
    looks()
    mesh = bmesh.from_edit_mesh(owner.data)
    bmesh.ops.delete(mesh, geom=[f for f in mesh.faces if numpy.linalg.norm(numpy.array(f.calc_center_median()) - where) < 0.25],
                     context="FACES")
    bmesh.update_edit_mesh(owner.data)
    looks()
    assert not overlay(owner, 1).items[0].closed, "the inactive overlay was not cut by the faces deleted"
    assert overlay(owner, 0).items[0].closed and overlay(owner, 2).items[0].closed, "a curve away from the hole was cut"
    assert numpy.linalg.norm(line(owner, 1) - where, axis=1).min() > 0.15, "the curve still runs over the hole"
    bpy.ops.object.mode_set(mode="OBJECT")
    looks()
    assert len(overlay(owner, 1).items) == 1


def line_laid_again():
    """The middle of a flat sheet smeared sideways: a straight segment across
    it stays straight, the sheet being as flat as before (SEG-02)."""
    owner = grid()
    loops.add_layer(owner.data)
    drawn(owner, [(-0.8 + 1.6 * k / 80, 0.0, 0.0) for k in range(81)], False)
    looks()
    assert len(controls(owner, 0)) == 2, controls(owner, 0)

    def smeared(points):
        out = points.copy()
        out[:, 1] += 0.15 * numpy.exp(-(points[:, 0] ** 2 + points[:, 1] ** 2) / 0.08)
        return out

    bend(owner, smeared)
    looks()
    off = numpy.abs(line(owner, 0)[:, 1]).max()
    assert off < 1e-3, f"the line was carried by the faces, not laid again: {off:.3f} off the straight way"

    def bumped(points):
        out = points.copy()
        out[:, 2] += 0.12 * numpy.exp(-((points[:, 0]) ** 2 + (points[:, 1] - 0.05) ** 2) / 0.05)
        return out

    # The same line as laid on the whole surface, though only a part of it
    # was taken.
    bend(owner, bumped)
    looks()
    loop = overlay(owner, 0).items[0]
    whole, torn = mesh_surface.laying(bpy.context, owner, mesh_surface.step_of(owner))(loops.curve_of(loop), False)
    now = line(owner, 0)
    assert not torn and len(whole) == len(now), (torn, len(whole), len(now))
    gap = numpy.linalg.norm(numpy.array(whole) - now, axis=1).max()
    assert gap < 1e-5, f"{gap} from the line laid on the whole surface"


def far_carried():
    """The faces under a curve moved far: the part of the mesh taken round
    the line grows until it holds the way."""
    owner = grid(60)
    loops.add_layer(owner.data)
    drawn(owner, [(-0.9 + 1.8 * k / 80, 0.0, 0.0) for k in range(81)], False)
    looks()

    def smeared(points):
        out = points.copy()
        out[:, 1] += 0.6 * numpy.exp(-(points[:, 0] ** 2) / 0.1) * (1.0 - points[:, 1] ** 2)
        return out

    bend(owner, smeared)
    looks()
    off = numpy.abs(line(owner, 0)[:, 1]).max()
    assert off < 0.1 * mesh_surface.step_of(owner), f"{off:.3f} off the straight way"


def torn_kept():
    """A curve that following leaves torn, across a slit opened by the faces
    deleted and the mesh moved, keeps its points (SUI-14)."""
    owner = fresh(lambda: bpy.ops.mesh.primitive_grid_add(x_subdivisions=40, y_subdivisions=40, size=2.0))
    loops.add_layer(owner.data)
    drawn(owner, [(-0.8 + 1.6 * k / 80, 0.3, 0.0) for k in range(81)], False)
    # A hole beside the line, which it does not cross.
    mesh = bmesh.new()
    mesh.from_mesh(owner.data)
    bmesh.ops.delete(mesh, geom=[f for f in mesh.faces if abs(f.calc_center_median().x) < 0.3
                                 and -0.2 < f.calc_center_median().y < 0.2], context="FACES")
    mesh.to_mesh(owner.data)
    mesh.free()
    looks()
    count = len(controls(owner, 0))
    # The faces between the line and the hole drawn down past the straight way.
    bend(owner, lambda points: numpy.stack([points[:, 0], points[:, 1] + 0.6 * numpy.exp(-(points[:, 0] / 0.4) ** 2), points[:, 2]], 1))
    looks()
    assert len(overlay(owner, 0).items) == 1 and len(controls(owner, 0)) == count, "a curve torn lost points"
    assert len(line(owner, 0)) >= 2


def lone_point_kept():
    owner = ball()
    loops.add_layer(owner.data)
    point_edits.lone_point(owner, (0.0, -1.0, 0.0))
    looks()
    mesh = bmesh.new()
    mesh.from_mesh(owner.data)
    bmesh.ops.subdivide_edges(mesh, edges=mesh.edges[:], cuts=1, use_grid_fill=True)
    mesh.to_mesh(owner.data)
    mesh.free()
    looks()
    assert len(overlay(owner, 0).items) == 1, "a point alone went though no face was deleted"


def piece_of(owner_mesh, where):
    return min(owner_mesh.faces, key=lambda f: numpy.linalg.norm(numpy.array(f.calc_center_median()) - where))


def pieces_numbered():
    """A face cut, then the piece under a curve deleted: the curve is cut
    there (FAC-09), in Object Mode between the two, and in one stay in Edit
    Mode."""
    where = numpy.array((0.0, 0.0, 0.0))
    for stay in (False, True):
        # Three by three faces, one of them in the middle under the line.
        owner = fresh(lambda: bpy.ops.mesh.primitive_grid_add(x_subdivisions=3, y_subdivisions=3, size=2.0))
        loops.add_layer(owner.data)
        drawn(owner, [(-0.9 + 1.8 * k / 80, 0.02, 0.0) for k in range(81)], False)
        looks()
        bpy.ops.object.mode_set(mode="EDIT")
        looks()
        mesh = bmesh.from_edit_mesh(owner.data)
        middle = piece_of(mesh, where)
        bmesh.ops.subdivide_edges(mesh, edges=middle.edges[:], cuts=4, use_grid_fill=True)
        bmesh.update_edit_mesh(owner.data)
        looks()
        assert len(overlay(owner, 0).items) == 1, "a face cut took points away"
        if not stay:
            bpy.ops.object.mode_set(mode="OBJECT")
            looks()
            bpy.ops.object.mode_set(mode="EDIT")
            looks()
        mesh = bmesh.from_edit_mesh(owner.data)
        layer = mesh.faces.layers.int[anchor.FACE]
        numbers = [f[layer] for f in mesh.faces]
        assert len(set(numbers)) == len(numbers), "two faces bear one number"
        bmesh.ops.delete(mesh, geom=[piece_of(mesh, where)], context="FACES")
        bmesh.update_edit_mesh(owner.data)
        looks()
        found = len(overlay(owner, 0).items)
        assert found == 2, f"the curve stays over the hole ({found} curves, {'one stay' if stay else 'two stays'} in Edit Mode)"
        for k in range(2):
            assert numpy.abs(line(owner, 0, k)[:, 0]).min() > 0.05, "a piece runs over the hole"
        bpy.ops.object.mode_set(mode="OBJECT")
        looks()


def undone_in_edit_mode():
    """A face cut in Edit Mode, then the cut undone: the mesh is as before,
    and no point goes, though the face bears its old number again."""
    owner = fresh(lambda: bpy.ops.mesh.primitive_grid_add(x_subdivisions=3, y_subdivisions=3, size=2.0))
    loops.add_layer(owner.data)
    # Along the border of the mesh, where a point with no face would go.
    drawn(owner, [(-0.9 + 1.8 * k / 80, 0.995, 0.0) for k in range(81)], False)
    looks()
    before = controls(owner, 0)
    bpy.ops.object.mode_set(mode="EDIT")
    looks()

    def numbers_now():
        edited = bmesh.from_edit_mesh(bpy.context.active_object.data)
        layer = edited.faces.layers.int[anchor.FACE]
        return {face[layer] for face in edited.faces}

    numbers = numbers_now()
    bpy.ops.ed.undo_push(message="before")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.subdivide(number_cuts=2)
    bpy.ops.ed.undo_push(message="cut")
    looks()
    owner = bpy.context.active_object
    assert len(overlay(owner, 0).items) == 1
    bpy.ops.ed.undo()
    owner = bpy.context.active_object
    looks()
    assert numbers_now() == numbers, "the undo did not bring the faces back with their numbers"
    assert len(overlay(owner, 0).items) == 1 and len(controls(owner, 0)) == len(before), "undoing a cut took points away"
    bpy.ops.object.mode_set(mode="OBJECT")
    looks()


def left_behind():
    """A file saved with inactive overlays left behind."""
    said = []
    anchor_say, anchor.say = anchor.say, lambda context, text: said.append(text)
    try:
        # The vertices moved since: the anchors of the file say where.
        owner = ball()
        three_overlays(owner)
        before = [controls(owner, n) for n in range(3)]
        bend(owner, twisted)
        folder = pathlib.Path(tempfile.mkdtemp())
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / "moved.blend"))
        bpy.ops.wm.open_mainfile(filepath=str(folder / "moved.blend"))
        looks()
        owner = bpy.context.active_object
        for n in range(3):
            off = numpy.linalg.norm(controls(owner, n) - twisted(before[n]), axis=1).max()
            assert off < 2e-3, f"overlay {n} of the file did not catch up ({off:.3f} off)"
        assert len(said) == 1 and "Overlay 1, Overlay 2" in said[0], said
        # The faces changed since, some deleted: nothing taken away from the
        # overlays left behind, their curves on what is left, and said.
        said.clear()
        owner = ball()
        three_overlays(owner)
        counts = [len(controls(owner, n)) for n in range(3)]
        where = controls(owner, 1)[0]
        mesh = bmesh.new()
        mesh.from_mesh(owner.data)
        bmesh.ops.delete(mesh, geom=[f for f in mesh.faces if numpy.linalg.norm(numpy.array(f.calc_center_median()) - where) < 0.2],
                         context="FACES")
        mesh.to_mesh(owner.data)
        mesh.free()
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / "cut.blend"))
        bpy.ops.wm.open_mainfile(filepath=str(folder / "cut.blend"))
        looks()
        owner = bpy.context.active_object
        assert [len(one.items) for one in owner.data.mesh_overlays.items] == [1, 1, 1]
        assert [len(controls(owner, n)) for n in range(3)] == counts, "a curve left behind lost points at the opening"
        assert overlay(owner, 1).items[0].closed
        assert all(one.items[0].anchored == anchor.key_of(bpy.context, owner) for one in owner.data.mesh_overlays.items)
        assert off_surface(owner, controls(owner, 1)) < 1e-5
        assert len(said) == 1 and "Overlay 1" in said[0], said
        # From then on as any other: opened again, nothing is said.
        said.clear()
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / "cut.blend"))
        bpy.ops.wm.open_mainfile(filepath=str(folder / "cut.blend"))
        looks()
        assert not said, said
    finally:
        anchor.say = anchor_say


FAILED = []
for case in (every_overlay_follows, same_twice, pins_of_two_overlays, faces_deleted_under_inactive, line_laid_again,
             far_carried, torn_kept, lone_point_kept, pieces_numbered, undone_in_edit_mode, left_behind):
    try:
        case()
        print(f"FOLLOW {case.__name__}: holds")
    except AssertionError as error:
        FAILED.append(case.__name__)
        print(f"FOLLOW {case.__name__}: BROKEN: {error}")
    except Exception:
        FAILED.append(case.__name__)
        traceback.print_exc()
openclare.unregister()
assert not FAILED, FAILED
print("OVERLAYS FOLLOW OK")
