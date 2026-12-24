"""The loops anchored on the mesh they are drawn on (docs/DRAW_ON_MESH.md,
milestone G0).

Each point of a loop keeps where it lies on the mesh as seen: the three
vertices of its triangle, and its weights on them. While the faces stay the
same (a sculpt without Dyntopo, Grab in Edit Mode, a shape key, an
armature), a loop follows the surface from its anchors, without a nearest
place looked for: a point stays on its triangle, at its place in it, however
far the sculpt moved it. The handles of a control point are read in the
frame of its triangle, so they turn with it (decision M4).

Whether the faces are the same is told by a key of the topology
(`topology_key`): the counts of the mesh and a checksum of the vertices of
its corners. A loop anchored on other faces (a cut, a dissolve, faces
deleted) is anchored again from where its points are, at the end of the
action in Edit Mode, or once back in Object Mode from Sculpt Mode
(`reanchor`, docs/DRAW_ON_MESH.md section 6): each point goes to the
nearest place of the surface. Only faces deleted take points away (Marc, 4
December 2026): what is drawn on a face goes with it, as a drawing goes
with a piece cut out of a sheet (Marc, 11 December 2026). Each face carries
a hidden number (`FACE`), which Blender copies to the faces cut from it,
and each point keeps the number of its face; a point whose number is gone
went with its face, unless a face merged in its place lies under it (a
Dissolve). The curve is cut there, as Delete cuts it at its points (Marc,
6 December 2026), each piece ending on the rim of what is left, where its
line leaves it (Marc, 10 December 2026). Faces cut (Subdivide, Knife) keep
their numbers and take no point away; each piece is then given a number of
its own, for the next change (`number_faces`). A loop left with fewer than
two points goes.

Every overlay of the mesh follows, active, shown or not (docs/MESH_OVERLAY.md
SUI-06): the functions that read the active one are given each in turn
(`loops.working_in`). The control points alone are held by their anchors:
the line between them is laid again on the surface as it is now (SEG-02,
SUI-02), on the part of the mesh round it (`lay_again`), so that a stroke on
a dense mesh pays for what it moved.

The work is done by a timer, away from the tools: a loop written by a tool
is anchored a moment later, and the loops follow a change of shape once it
has stopped (a sculpt stroke ended), so that a stroke or a move of the mouse
costs nothing more. Nothing runs while the shape stays the same.

In Sculpt Mode the mesh as seen is the mesh itself: a stroke moves its
vertices, Blender draws them as they are, and tells no change of geometry
(only one of shading) while the evaluated mesh keeps the shape from before
the stroke until Sculpt Mode is left. So an update of an object in Sculpt
Mode is counted here as a change of shape (`sculpted`), and the loops follow
the vertices of the mesh itself.

In Edit Mode the shape is in the edit mesh: once a move is confirmed, the
mesh is brought up to date from it (`update_from_editmode`) and the loops
follow its vertices, if the faces are the same; if they are not (faces
deleted, a cut), the loops are anchored again on that mesh at once, without
waiting for Object Mode. Nothing is read while an operator of Edit Mode runs
(a move under way).
"""

import zlib

import bmesh
import bpy
import mathutils
import numpy

from ..base import bezier, errors, generations, mesh_surface
from ..base.fit import bezier as bezier_at
from . import edit_session, loops, pin_cycles, point_edits

# How often the timer looks, in seconds.
INTERVAL = 0.25
# A loop moved less than this (in the space of the object) is not written.
MOVED = 1e-7
# The weights of a place in its triangle are within 0 and 1. Past this they
# were not made by `places`, even on a sliver.
MOST_WEIGHT = 10.0
# A coordinate past this is no place on a model: 32-bit floats would soon be
# off in the infinite, squared.
FAR = 1e12
# A point anchored again on an open edge of the mesh (the rim of a hole),
# further than this from it in steps of the object (`mesh_surface.step_of`), had its
# faces deleted: it goes with them.
ORPHAN = 2.0
# The attribute of the faces that numbers them, hidden (a name that starts
# with a dot): Blender copies it to the faces a face is cut into (Subdivide,
# Knife, Extrude) and it goes with a face deleted, so that a point knows
# whether the face it was drawn on is still there (Marc, 11 December 2026).
FACE = ".openclare_face"
# How far from a point whose face is no longer the mesh's a face merged in
# its place may lie (a dissolve lays a curved region flat), in steps.
REACH = 10.0
# A line cut at a hole ends where it is no further than this from the
# surface, in steps of the object: on the rim.
CLIP = 0.25

# The generation of each object at the last tick, and the one its loops last
# followed; the topology key of each object as seen, by generation; how many
# times its loops had been written at the last tick; the faces of each object
# by number and the way they face, by topology key (`faces_facing`); the
# generation its mesh was last brought up to date from the edit mesh, and the
# one its faces were last numbered at, with their key; the numbers of the
# faces cut in Edit Mode before they were given their own (`number_faces`);
# the overlays whose pins are to be put right, (object, index); and the
# objects looked at since the file was opened (`catch_up`).
def fresh_state():
    return {"seen": {}, "followed": {}, "keys": {}, "writes": {}, "sculpted": {}, "settle": set(), "faces": {},
            "synced": {}, "numbered": {}, "parents": {}, "caught": set()}


STATE = fresh_state()


def topology_key(mesh):
    """What tells whether the faces of `mesh` are the same: its counts, and
    checksums of the vertices of its corners and of the sizes of its faces."""
    corners = mesh_surface.corners_of(mesh)
    starts = numpy.empty(len(mesh.polygons), numpy.int32)
    mesh.polygons.foreach_get("loop_start", starts)
    # Read faster than the sizes themselves, and written as they are.
    sizes = numpy.diff(starts, append=numpy.int32(len(corners)))
    return (
        f"{len(mesh.vertices)}:{len(mesh.polygons)}:{len(mesh.loops)}:"
        f"{zlib.crc32(corners.tobytes()):08x}:{zlib.crc32(sizes.tobytes()):08x}"
    )


def sculpting(owner):
    """Whether `owner` is in Sculpt Mode, where the mesh seen is its own."""
    return owner.mode == "SCULPT"


def seen(context, owner):
    """The mesh of `owner` as it is seen: in Sculpt Mode the mesh itself,
    whose vertices the strokes move; in Edit Mode the mesh itself brought up
    to date from the edit mesh; otherwise the evaluated one (`mesh_surface.seen_of`)."""
    if sculpting(owner):
        return owner.data
    if owner.mode == "EDIT" and STATE["synced"].get(owner.name) != generation_of(owner):
        # Once per shape. Blender tells this as a change of geometry: not
        # one of shape, or each look would see the shape still changing and
        # wait for ever.
        generations.loops_written(owner.data)
        owner.update_from_editmode()
        STATE["synced"][owner.name] = generation_of(owner)
    return mesh_surface.seen_of(owner, context.evaluated_depsgraph_get()).data


def generation_of(owner):
    """What changes when the shape of `owner` as seen changes: the changes
    counted by the preview, those of Sculpt Mode, and the mode."""
    name = owner.name
    return generations.generation_of(name), STATE["sculpted"].get(name, 0), owner.mode


def editing(context):
    """Whether an operator of Edit Mode or a move runs in a window: the edit
    mesh is its own to change until it is confirmed."""
    for window in context.window_manager.windows:
        for operator in getattr(window, "modal_operators", ()):
            if operator.bl_idname.startswith(("TRANSFORM_OT", "MESH_OT")):
                return True
    return False


@bpy.app.handlers.persistent
@errors.guarded
def sculpted(scene, depsgraph):
    """Counts the updates of the objects in Sculpt Mode: a stroke tells only
    one of shading (see above)."""
    for update in depsgraph.updates:
        if isinstance(update.id, bpy.types.Object) and update.id.original.mode == "SCULPT":
            name = update.id.original.name
            STATE["sculpted"][name] = STATE["sculpted"].get(name, 0) + 1


def key_of(context, owner):
    """The topology key of `owner` as it is seen, worked out once per shape."""
    name, generation = owner.name, generation_of(owner)
    kept = STATE["keys"].get(name)
    if kept is None or kept[0] != generation:
        kept = (generation, topology_key(seen(context, owner)))
        STATE["keys"][name] = kept
    return kept[1]


def frame(a, b, c):
    """The frame of triangle (a, b, c): its two edges from a, and its normal
    scaled as they are."""
    first, second = b - a, c - a
    normal = numpy.cross(first, second)
    area = numpy.linalg.norm(normal)
    if area > 0.0:
        normal = normal / numpy.sqrt(area)
    return numpy.array([first, second, normal]).T


def places(context, owner, points):
    """The anchors of `points` (in the space of the object) on `owner` as it
    is seen: their vertices (n × 3), weights (n × 2) and the numbers of their
    faces (`FACE`, 0 where the faces have none); None if the surface has no
    place for one of them."""
    surface = mesh_surface.cut_surface(context, owner)
    tree = mesh_surface.SURFACE["tree"]
    polygons = surface.polygons
    points = numpy.asarray(points, numpy.float64).reshape(-1, 3)
    found = [tree.find_nearest(mathutils.Vector(point)) for point in points]
    if any(hit[0] is None for hit in found):
        return None
    if not len(points):
        return numpy.zeros((0, 3), numpy.int32), numpy.zeros((0, 2), numpy.float32), numpy.zeros(0, numpy.int32)
    places = numpy.array([tuple(hit[0]) for hit in found], numpy.float64)
    faces = numpy.array([hit[2] for hit in found], numpy.int64)
    # The triangles of each face: the one each place is most inside, all
    # places at once, the k-th triangle of their faces at the k-th turn.
    first = numpy.searchsorted(polygons, faces, "left")
    count = numpy.maximum(numpy.searchsorted(polygons, faces, "right") - first, 1)
    best = numpy.full(len(points), -numpy.inf)
    vertices = numpy.zeros((len(points), 3), numpy.int32)
    weights = numpy.zeros((len(points), 2), numpy.float64)
    for k in range(int(count.max())):
        live = count > k
        triangle = numpy.minimum(first + k, len(surface.triangles) - 1)
        corners = surface.triangles[triangle]
        a, b, c = (surface.positions[corners[:, m]] for m in range(3))
        u, v = barycentrics(places, a, b, c)
        inside = numpy.minimum(numpy.minimum(1.0 - u - v, u), v)
        better = live & (inside > best)
        best[better] = inside[better]
        vertices[better] = corners[better]
        weights[better] = numpy.stack([u, v], axis=1)[better]
    numbers, _ = numbers_now(context, owner)
    on = numbers[faces] if numbers is not None and len(numbers) else numpy.zeros(len(points), numpy.int32)
    return vertices, weights.astype(numpy.float32), on.astype(numpy.int32)


# The numbers of the faces of the objects, read once for all their loops in a
# look of the timer (`numbers_now`), by name; None out of a look.
NUMBERS = None


def numbers_now(context, owner):
    """The numbers of the faces of `owner` as it is seen (`face_numbers`),
    and the set of them; (None, None) if they have none."""
    if NUMBERS is not None and owner.name in NUMBERS:
        return NUMBERS[owner.name]
    numbers = face_numbers(seen(context, owner))
    found = numbers, set(numbers.tolist()) if numbers is not None else None
    if NUMBERS is not None:
        NUMBERS[owner.name] = found
    return found


def face_numbers(mesh):
    """The numbers of the faces of `mesh` (`FACE`), or None if it has none."""
    if mesh.is_editmode:
        # In Edit Mode the attributes are those of the edit mesh.
        edited = bmesh.from_edit_mesh(mesh)
        layer = edited.faces.layers.int.get(FACE)
        if layer is None:
            return None
        return numpy.fromiter((face[layer] for face in edited.faces), numpy.int32, len(edited.faces))
    attribute = mesh.attributes.get(FACE)
    if attribute is None or attribute.domain != "FACE" or attribute.data_type != "INT":
        return None
    numbers = numpy.empty(len(mesh.polygons), numpy.int32)
    attribute.data.foreach_get("value", numbers)
    return numbers


def numbers_at(mesh, faces):
    """The numbers of the faces of `mesh` of the indices `faces`, 0 where
    they have none: in Edit Mode, without going over them all."""
    if mesh.is_editmode:
        edited = bmesh.from_edit_mesh(mesh).faces
        layer = edited.layers.int.get(FACE)
        if layer is None:
            return numpy.zeros(len(faces), numpy.int32)
        edited.ensure_lookup_table()
        return numpy.array([edited[index][layer] for index in faces.tolist()], numpy.int32)
    numbers = face_numbers(mesh)
    return numpy.zeros(len(faces), numpy.int32) if numbers is None else numbers[faces]


def faces_facing(mesh):
    """The numbers of the faces of `mesh` in order, and the way each faces
    (its normal), in the same order; empty arrays if they have no numbers."""
    numbers = face_numbers(mesh)
    if numbers is None:
        return numpy.zeros(0, numpy.int32), numpy.zeros((0, 3), numpy.float32)
    normals = read(mesh.polygons, "normal", 3, numpy.float32)
    order = numpy.argsort(numbers, kind="stable")
    return numbers[order], normals[order]


def number_faces(owner, cut=True):
    """Gives a number of its own to each face of the mesh of `owner` that has
    none (all of them the first time), and, with `cut`, to each of those that
    bear one number together, the pieces of a face cut (docs/MESH_OVERLAY.md
    FAC-09): none keeps it, so that the number back means the cut undone
    (`still_there`). In Object Mode the attribute of
    the mesh, in Edit Mode, where it was made before, that of the edit mesh.
    Whether it wrote; the points of the curves are then to be anchored again,
    to take the numbers of their faces."""
    mesh = owner.data
    numbers = face_numbers(mesh)
    if numbers is None:
        if owner.mode != "OBJECT":
            return False
        if mesh.attributes.get(FACE) is not None:
            mesh.attributes.remove(mesh.attributes[FACE])
        mesh.attributes.new(FACE, "INT", "FACE")
        numbers = numpy.zeros(len(mesh.polygons), numpy.int32)
    new = numbers <= 0
    if cut:
        _, which, bearers = numpy.unique(numbers, return_inverse=True, return_counts=True)
        new |= bearers[which.reshape(-1)] > 1
    if not new.any():
        return False
    if int(numbers.max(initial=0)) + int(new.sum()) > numpy.iinfo(numpy.int32).max:
        # No room left past the greatest: every face numbered anew.
        new[:] = True
    start = 1 if new.all() else int(numbers.max(initial=0)) + 1
    fresh = start + numpy.arange(int(new.sum()), dtype=numpy.int32)
    if mesh.is_editmode:
        # What each number was before: undoing the cut in Edit Mode brings
        # back the faces with their old numbers, but not the curves.
        STATE["parents"].setdefault(owner.name, []).append((int(fresh[0]), numbers[new]))
        edited = bmesh.from_edit_mesh(mesh)
        edited.faces.ensure_lookup_table()
        layer, faces = edited.faces.layers.int[FACE], edited.faces
        for index, number in zip(numpy.flatnonzero(new).tolist(), fresh.tolist()):
            faces[index][layer] = number
        return True
    numbers[new] = fresh
    # Not a change of shape: the surface read stays (`generations.loops_written`).
    generations.loops_written(mesh)
    mesh.attributes[FACE].data.foreach_set("value", numbers)
    mesh.update()
    return True


def still_there(owner, face, left):
    """Whether the face numbered `face` is among the numbers `left` of the
    mesh of `owner`, itself or the face it was cut from in Edit Mode, brought
    back by an undo there (`number_faces`)."""
    if face in left:
        return True
    for start, before in reversed(STATE["parents"].get(owner.name, ())):
        if start <= face < start + len(before):
            face = int(before[face - start])
            if face > 0 and face in left:
                return True
    return False


def barycentrics(points, a, b, c):
    """The weights on b and on c of each of `points` in the plane of its
    triangle (a, b, c), rows of the arrays; 0 for a flat triangle."""
    first, second, offset = b - a, c - a, points - a
    d00 = (first * first).sum(1)
    d01 = (first * second).sum(1)
    d11 = (second * second).sum(1)
    d20 = (offset * first).sum(1)
    d21 = (offset * second).sum(1)
    denominator = d00 * d11 - d01 * d01
    flat = denominator <= 0.0
    safe = numpy.where(flat, 1.0, denominator)
    v = numpy.where(flat, 0.0, (d11 * d20 - d01 * d21) / safe)
    w = numpy.where(flat, 0.0, (d00 * d21 - d01 * d20) / safe)
    return v, w


def located(vertices, weights, positions):
    """The positions of anchors on a mesh whose vertices are at `positions`."""
    a, b, c = (positions[vertices[:, k]] for k in range(3))
    u, v = weights[:, :1].astype(positions.dtype), weights[:, 1:].astype(positions.dtype)
    return a * (1.0 - u - v) + b * u + c * v


def read(collection, name, width, kind):
    flat = numpy.empty(width * len(collection), kind)
    collection.foreach_get(name, flat)
    return flat.reshape(-1, width)


def anchor(context, owner, loop):
    """Anchors `loop` on `owner` as it is seen now; leaves it unanchored if
    one of its points has no place."""
    points = loops.points_of(loop).astype(numpy.float64)
    found = places(context, owner, points)
    controls = [numpy.array(control.co, numpy.float64) for control in loop.controls]
    at_controls = places(context, owner, controls) if controls else (numpy.zeros((0, 3), numpy.int32), None, None)
    if found is None or at_controls is None:
        loop.anchored = ""
        return
    positions = mesh_surface.cut_surface(context, owner).positions
    # On their places: a point drawn off the surface is laid on it, as the
    # engine would lay it. Written with nothing tagged (`loops.put`).
    loops.put_points(loop, {"co": located(*found[:2], positions).astype(numpy.float32), "anchor_vertices": found[0],
                            "anchor_weights": found[1], "anchor_face": found[2]})
    if controls:
        for control, vertices, weights, face in zip(loop.controls, *at_controls):
            control.anchor_vertices, control.anchor_weights = vertices.tolist(), weights.tolist()
            control.anchor_face = int(face)
            axes = frame(*(positions[vertex] for vertex in vertices))
            co = located(vertices[None], weights[None], positions)[0]
            handles = [numpy.array(getattr(control, side), numpy.float64) - numpy.array(control.co) for side in ("left", "right")]
            control.co = co.tolist()
            for side, handle in zip(("left", "right"), handles):
                setattr(control, side, (co + handle).tolist())
                setattr(control, side + "_frame", numpy.linalg.lstsq(axes, handle, rcond=None)[0].tolist())
    loop.anchored = key_of(context, owner)


def rim(context, owner):
    """Whether a place on face `polygon` of `owner` as it is seen lies on
    one of its open edges (an edge of a single face, the rim of a hole):
    on_rim(place, polygon)."""
    mesh = seen(context, owner)
    edges = read(mesh.edges, "vertices", 2, numpy.int32)
    corners = numpy.empty(len(mesh.loops), numpy.int32)
    mesh.loops.foreach_get("edge_index", corners)
    open_edges = numpy.bincount(corners, minlength=len(edges)) == 1
    starts = numpy.empty(len(mesh.polygons), numpy.int32)
    mesh.polygons.foreach_get("loop_start", starts)
    sizes = numpy.empty(len(mesh.polygons), numpy.int32)
    mesh.polygons.foreach_get("loop_total", sizes)
    positions = read(mesh.vertices, "co", 3, numpy.float32).astype(numpy.float64)
    near = 1e-4 * mesh_surface.step_of(owner)

    def on_rim(place, polygon):
        if not open_edges.any() or not 0 <= polygon < len(starts):
            return False
        point = numpy.array(place, numpy.float64)
        for edge in corners[starts[polygon]:starts[polygon] + sizes[polygon]]:
            if not open_edges[edge]:
                continue
            a, b = positions[edges[edge, 0]], positions[edges[edge, 1]]
            along = b - a
            t = numpy.clip((point - a) @ along / max(along @ along, 1e-30), 0.0, 1.0)
            if numpy.linalg.norm(a + t * along - point) <= near:
                return True
        return False

    return on_rim


def clipped_at(at, kept, gone, loose, rounds=24):
    """Where the line `at(t)` leaves the surface between `kept` (a parameter
    on it) and `gone` (one over the hole): the last parameter found on it,
    by halves (`loose` tells a point over the hole)."""
    for _ in range(rounds):
        middle = 0.5 * (kept + gone)
        if loose(at(middle)):
            gone = middle
        else:
            kept = middle
    return kept


def reanchor(context, owner, index, before=None, whole=False):
    """Loop `index` of the overlay worked in, anchored on faces that are no longer the mesh's, laid
    again from where its points are: each on the nearest place of the
    surface. What was drawn on faces deleted goes with them, as a drawing
    on a sheet goes with a piece cut out of it (docs/MESH_OVERLAY.md FAC-03, Marc, 11
    December 2026): a point goes if the number of its face (`FACE`) is no
    longer the mesh's and no face is left where it was (a dissolve keeps
    only one of the numbers of the faces it merges). The loop is cut on the
    rim of what is left, where its line leaves it: a control point is put
    there, the segment split in two (de Casteljau). Each piece left of two
    points or more is a loop, the first keeping `index` (`point_edits.rebuilt`).
    `before`, (key, numbers, normals) of the faces before the change
    (`faces_facing`), tells which way a face deleted faced: a point drawn on
    it is looked for on the surface left facing that way only, so that a
    point of the top of a thin plate does not fall on its bottom. `whole`:
    the loop is laid again with all its points, none taken for gone, where
    nothing says which faces went (`catch_up`). Returns how
    many control points or points went, and whether the loop went (no piece
    left). Anchored by the timer a moment later."""
    loop = loops.layer(owner.data).items[index]
    tree = mesh_surface.surface_tree(context, owner)
    step = mesh_surface.step_of(owner)
    far, near, reach = ORPHAN * step, CLIP * step, REACH * step
    numbers, left = numbers_now(context, owner)
    on_rim = None
    known, normals = (before[1], before[2]) if before is not None else (numpy.zeros(0, numpy.int32), None)

    def facing(face):
        """The way the face numbered `face` faced before the change, or None."""
        at = int(numpy.searchsorted(known, face))
        return tuple(map(float, normals[at])) if at < len(known) and known[at] == face else None

    def placed(point):
        place = tree.find_nearest(tuple(point))[0]
        return None if place is None else tuple(place)

    def gone(point, face):
        """Whether a point at `point`, drawn on the face numbered `face`,
        went with its face."""
        nonlocal on_rim
        if whole:
            return False
        place, _, polygon, gap = tree.find_nearest(tuple(point))
        if place is None:
            return True
        if face > 0 and left is not None and (gap <= near or still_there(owner, face, left)):
            return False
        if on_rim is None:
            on_rim = rim(context, owner)
        if face > 0 and left is not None:
            # Its face is not the mesh's: deleted, or merged into another (a
            # dissolve keeps one number of the faces it merges, and lays a
            # curved region flat). It went if no surface facing as its face
            # did is within reach, or if the nearest ends there (the rim of a
            # hole); a face merged lies under it, a little off.
            way = facing(face)
            if way is None:
                return gap > far or on_rim(place, polygon)
            facing_way = [hit for hit in tree.find_nearest_range(tuple(point), reach)
                          if hit[1].dot(way) >= -0.2]
            if not facing_way:
                return True
            place, _, polygon, gap = min(facing_way, key=lambda hit: hit[3])
            return on_rim(place, polygon)
        # A point anchored before the faces were numbered, or a mesh that
        # lost their numbers (a remesh): it went if it hangs over a hole.
        return gap > far and on_rim(place, polygon)

    def facing_place(point, way):
        """The nearest place of the surface to `point` that faces `way`, and
        its normal; the nearest whichever way it faces without a way or
        within reach."""
        if way is not None:
            hits = [hit for hit in tree.find_nearest_range(tuple(point), far) if hit[1].dot(way) >= -0.2]
            if hits:
                place, normal, _, _ = min(hits, key=lambda hit: hit[3])
                return tuple(place), tuple(normal)
        place, normal, _, _ = tree.find_nearest(tuple(point))
        return (tuple(point), (0.0, 0.0, 1.0)) if place is None else (tuple(place), tuple(normal))

    def loose(point):
        """Whether `point` is off what is left of the surface."""
        place, _, _, gap = tree.find_nearest(tuple(point))
        return place is None or gap > near

    closed = loop.closed and len(loop.points) > 2
    line = loops.points_of(loop).astype(numpy.float64)
    faces = read(loop.points, "anchor_face", 1, numpy.int32)[:, 0]
    dead = {n for n, (point, face) in enumerate(zip(line, faces)) if gone(point, int(face))}
    if not len(loop.controls):
        runs = bezier.cut_runs(len(line), closed, dead, ())
        if not runs:
            return len(line), True
        if not dead:
            loops.set_points(loop, [placed(point) for point in line], closed)
            return 0, False
        pieces = [clip_run(line, run, closed, loose, placed) for run in runs]
        for piece in pieces[1:]:
            loops.add(owner.data, piece, False, loops.marks_of(loop))
            made, loop = loops.layer(owner.data).items[-1], loops.layer(owner.data).items[index]
            for name in loops.handed_on():
                loops.put(made, name, getattr(loop, name))
        loops.set_points(loop, pieces[0], False)
        return len(dead), False
    old = loops.curve_of(loop)
    dead_controls = {n for n, control in enumerate(loop.controls) if gone(control.co, control.anchor_face)}
    # Where the line leaves what is left of the surface, or comes back to
    # it: between a point of the line left and its neighbour gone, by halves;
    # a control point put there, on the curve.
    count = len(line)
    # The segment each point of the line is on: from the control point
    # nearest before it (its nearest point of the line) to the next.
    on_line = [int(numpy.argmin(numpy.linalg.norm(line - numpy.array(co), axis=1))) for co, *_ in old]
    order = sorted(range(len(old)), key=lambda n: on_line[n])

    def near_segments(point):
        """The segment the point `point` of the line is on, and those on
        either side of it: where to look for a place of the curve near it."""
        before = [n for n in order if on_line[n] <= point]
        segment = before[-1] if before else order[-1]
        segments = len(old) if closed else len(old) - 1
        return {k % len(old) for k in (segment - 1, segment, segment + 1) if closed or 0 <= k < segments}

    clips = {}
    for n in range(count if closed else count - 1):
        m = (n + 1) % count
        if (n in dead) == (m in dead):
            continue
        kept, lost = (line[m], line[n]) if n in dead else (line[n], line[m])
        # The way the face of the point kept faces: the rim is looked for
        # on that side only (the top of a thin plate, not its bottom).
        way = facing(int(faces[m if n in dead else n]))

        def at(t, kept=kept, lost=lost):
            return kept + t * (lost - kept)

        rim_point = at(clipped_at(at, 0.0, 1.0, loose))
        segment_index, t = parameter_on(old, closed, rim_point, near_segments(n))
        if 1e-3 < t < 1.0 - 1e-3:
            clips.setdefault(segment_index, []).append((t, way))
    curve, origin = list(old), list(range(len(old)))
    for segment_index in sorted(clips, reverse=True):
        # From the last cut of the segment back: its first part is still
        # segment `segment_index`, from 0 to the cut before.
        upper = 1.0
        for t, way in sorted(clips[segment_index], key=lambda clip: clip[0], reverse=True):
            curve = bezier.added(curve, closed, segment_index, t / upper,
                                 lambda point, way=way: facing_place(point, way))
            origin.insert(segment_index + 1, None)
            upper = t
    moved, lost = [], set()
    for n, (co, left_handle, right_handle, corner) in enumerate(curve):
        if origin[n] is not None and origin[n] in dead_controls:
            lost.add(n)
            moved.append((co, left_handle, right_handle, corner))
            continue
        shift = bezier.sub(placed(co) or co, co)
        moved.append((bezier.add(co, shift), bezier.add(left_handle, shift), bezier.add(right_handle, shift), corner))
    # The segments between two points left that ran over faces gone: their
    # middle is nearest a point of the line gone.
    cuts = set()
    for n, (start, end) in enumerate(bezier.pairs(curve, closed)):
        segment = (start[0], start[2], end[1], end[0])
        for t in (0.25, 0.5, 0.75):
            nearest = int(numpy.argmin(numpy.linalg.norm(line - numpy.array(bezier_at(segment, t)), axis=1)))
            if nearest in dead:
                cuts.add(n)
                break
    went = len({origin[n] for n in lost})
    runs = bezier.cut_runs(len(curve), closed, lost, cuts)
    if not runs:
        return len(old), True
    if runs == [list(range(len(curve)))]:
        # Nothing cut: the curve laid again where its points are, each
        # keeping its id and its pin (`pins`).
        laid = ([moved[0][0]] if len(moved) == 1  # a point alone, which has no line
                else mesh_surface.laying(context, owner, step)(moved, closed)[0])
        if len(laid) < min(2, len(moved)):
            return len(old), True
        loops.set_curve(loop, moved, laid, closed, origin)
        return 0, False
    session = edit_session.Session(context, owner, index)
    session.curve = moved
    if not point_edits.rebuilt(context, owner, index, session, runs, origin, whole=True):
        return len(old), True
    return went, False


def parameter_on(curve, closed, point, segments=None, samples=32, rounds=24):
    """The segment of `curve` and the parameter along it of the place of the
    curve nearest `point`, among `segments` (all by default): the nearest of
    a few samples, then by thirds."""
    point = numpy.asarray(point, numpy.float64)
    best = (0, 0.0, numpy.inf)
    for index, (start, end) in enumerate(bezier.pairs(curve, closed)):
        if segments is not None and index not in segments:
            continue
        segment = (start[0], start[2], end[1], end[0])
        for k in range(samples + 1):
            gap = numpy.linalg.norm(numpy.array(bezier_at(segment, k / samples)) - point)
            if gap < best[2]:
                best = (index, k / samples, gap)
    index, t, _ = best
    start, end = bezier.pairs(curve, closed)[index]
    segment = (start[0], start[2], end[1], end[0])
    low, high = max(t - 1.0 / samples, 0.0), min(t + 1.0 / samples, 1.0)

    def gap(t):
        return numpy.linalg.norm(numpy.array(bezier_at(segment, t)) - point)

    for _ in range(rounds):
        a, b = low + (high - low) / 3.0, high - (high - low) / 3.0
        if gap(a) < gap(b):
            high = b
        else:
            low = a
    return index, 0.5 * (low + high)


def clip_run(line, run, closed, loose, placed):
    """The points of the run `run` of `line` (a loop kept as points), laid
    on the surface, its ends that hang over the hole taken away and the
    place where the line leaves the surface put at each end instead."""
    count = len(line)
    points = [line[n] for n in run]
    ends = []
    for side in (0, -1):
        outside = run[side] + (-1 if side == 0 else 1)
        if closed:
            outside %= count
        elif not 0 <= outside < count:
            ends.append(None)
            continue
        out = line[outside]
        # The points of the end that hang over the hole a little go too.
        while len(points) > 2 and loose(points[side]):
            out = points.pop(side)
        inner = points[side]

        def at(t, inner=inner, out=out):
            return inner + t * (out - inner)

        t = clipped_at(at, 0.0, 1.0, loose)
        ends.append(placed(at(t)) if t > 1e-3 else None)
    laid = [placed(point) for point in points]
    if ends[0] is not None:
        laid.insert(0, ends[0])
    if ends[1] is not None:
        laid.append(ends[1])
    return [point for point in laid if point is not None]


def sound(loop, count):
    """Whether the anchors of `loop` can be read on a mesh of `count`
    vertices. A file may hold any (docs/MESH_OVERLAY.md FIC-04)."""
    for kept in (loop.points, loop.controls):
        vertices = read(kept, "anchor_vertices", 3, numpy.int32)
        weights = read(kept, "anchor_weights", 2, numpy.float32)
        # Not a number is not below MOST_WEIGHT either.
        if not (((vertices >= 0) & (vertices < count)).all() and (numpy.abs(weights) <= MOST_WEIGHT).all()):
            return False
    return True


def carried(loop, positions):
    """Where the control points of `loop` and their handles are on a mesh
    whose vertices are at `positions`, by their anchors: three arrays of n by
    3, the points, the left handles and the right ones."""
    vertices = read(loop.controls, "anchor_vertices", 3, numpy.int32)
    points = located(vertices, read(loop.controls, "anchor_weights", 2, numpy.float32), positions)
    first, second = (positions[vertices[:, k]] - positions[vertices[:, 0]] for k in (1, 2))
    normal = numpy.cross(first, second)
    area = numpy.linalg.norm(normal, axis=1, keepdims=True)
    normal = numpy.divide(normal, numpy.sqrt(area), out=numpy.zeros_like(normal), where=area > 0.0)
    axes = numpy.stack([first, second, normal], axis=2)
    sides = [points + numpy.einsum("nij,nj->ni", axes, read(loop.controls, side + "_frame", 3, numpy.float32))
             for side in ("left", "right")]
    return points.astype(numpy.float32), *(side.astype(numpy.float32) for side in sides)


def follow(context, owner):
    """Moves the loops of `owner` anchored on its faces as they are now to
    their anchors, in every overlay, active, shown or not (docs/MESH_OVERLAY.md
    SUI-06): each control point stays at its place in its triangle, and the
    segments that moved are laid again between them (`lay_again`). Returns the
    overlays, by their index, of which a loop moved."""
    key = key_of(context, owner)
    anchored = [(n, loop) for n, overlay in enumerate(owner.data.mesh_overlays.items) for loop in overlay.items
                if loop.anchored and loop.anchored == key and len(loop.points)]
    if not anchored:
        return set()
    mesh = seen(context, owner)
    positions = mesh_surface.positions_of(mesh).astype(numpy.float64)
    moved, segments = set(), []
    for n, loop in anchored:
        line = Line(owner, loop, positions) if sound(loop, len(positions)) else None
        if line is None or not (numpy.abs(line.controls) <= FAR).all():
            # Anchored again from where its points are, by this look.
            loops.put(loop, "anchored", "")
            continue
        if line.still():
            continue
        moved.add(n)
        line.put_controls()
        segments += [(line, k) for k in line.touched]
        if not line.touched:
            line.put()
    lay_again(owner, mesh, positions, segments)
    if moved:
        loops.redraw_views()
    return moved


class Line:
    """A loop whose mesh moved: its points where their anchors take them, its
    control points too, and which of its segments moved."""

    def __init__(self, owner, loop, positions):
        self.loop, self.positions = loop, positions
        before = loops.points_of(loop)
        vertices = read(loop.points, "anchor_vertices", 3, numpy.int32)
        weights = read(loop.points, "anchor_weights", 2, numpy.float32)
        # The points and their anchors, as `loops.put_points` takes them.
        self.columns = {"co": located(vertices, weights, positions).astype(numpy.float32), "anchor_vertices": vertices,
                        "anchor_weights": weights, "anchor_face": read(loop.points, "anchor_face", 1, numpy.int32)[:, 0]}
        self.controls = carried(loop, positions)
        self.closed = loop.closed and len(loop.points) > 2
        count = len(loop.controls)
        self.count = 0 if count < 2 else count if self.closed else count - 1
        step = mesh_surface.step_of(owner)
        self.moved = numpy.abs(self.columns["co"] - before).max(axis=1) >= MOVED
        # A handle turned by less than a hair did not move: it is kept as it
        # was written, and its frame gives it back to a hair only.
        self.turned = numpy.zeros(count, bool)
        for name, now in zip(("co", "left", "right"), self.controls):
            self.turned |= numpy.abs(now - read(loop.controls, name, 3, numpy.float32)).max(axis=1, initial=0.0) >= 1e-4 * step
        # The points of each segment, from its control point to before the
        # next; None where they cannot be told.
        self.spans = self.found_spans(before, 1e-4 * step) if self.count else None
        self.touched = [k for k in range(self.count) if self.is_touched(k)] if not self.still() else []
        # The segments laid again, by their index: their columns.
        self.laid = {}

    def still(self):
        return not self.moved.any() and not self.turned.any()

    def found_spans(self, before, hair):
        """The first point and the one after the last of each segment in the
        line `before`, which goes through the control points."""
        starts, at = [], 0
        for control in read(self.loop.controls, "co", 3, numpy.float32):
            near = numpy.flatnonzero(numpy.abs(before[at:] - control).max(axis=1) <= hair)
            if not len(near):
                return None
            starts.append(at + int(near[0]))
            at = starts[-1] + 1
        if starts[0] != 0 or not self.closed and starts[-1] != len(before) - 1:
            return None
        ends = starts[1:] + ([len(before)] if self.closed else [])
        return list(zip(starts, ends))

    def is_touched(self, k):
        """Whether segment `k` is to be laid again: one of its points, or a
        face it crosses, moved (docs/MESH_OVERLAY.md SUI-02)."""
        after = (k + 1) % len(self.turned)
        if self.spans is None or self.turned[k] or self.turned[after]:
            return True
        start, end = self.spans[k]
        return bool(self.moved[start:end].any() or self.moved[end % len(self.moved)])

    def segment(self, k):
        """The control points at the ends of segment `k`, as `bezier` takes
        them."""
        controls = self.loop.controls
        return [(tuple(c.co), tuple(c.left), tuple(c.right), c.corner) for c in (controls[k], controls[(k + 1) % len(controls)])]

    def round(self, k, step):
        """Where segment `k` is, (points, how far round them its path may
        go), and the vertices of its triangles."""
        start, end = self.spans[k] if self.spans is not None else (0, len(self.moved))
        points, vertices = self.columns["co"][start:end + 1], self.columns["anchor_vertices"][start:end + 1]
        sides = self.positions[vertices] - self.positions[numpy.roll(vertices, 1, axis=1)]
        reach = max(ROUND * step, SHARE * float(numpy.linalg.norm(points.max(axis=0) - points.min(axis=0))),
                    float(numpy.linalg.norm(sides, axis=2).max()))
        return (points, reach), vertices

    def put_controls(self):
        for control, *places in zip(self.loop.controls, *(array.tolist() for array in self.controls)):
            control.co, control.left, control.right = places

    def put(self):
        """Writes the points: the segments laid again, the others as they
        are. A segment that could not be laid, of a line whose segments cannot
        be told, leaves them all where their anchors are."""
        if self.laid and (self.spans is not None or len(self.laid) == self.count):
            parts = [self.laid.get(k) or {name: column[slice(*self.spans[k])] for name, column in self.columns.items()}
                     for k in range(self.count)]
            if not self.closed:
                parts.append({name: column[-1:] for name, column in self.columns.items()})
            self.columns = {name: numpy.concatenate([part[name] for part in parts]) for name in self.columns}
        loops.put_points(self.loop, self.columns)


# How far round a segment laid again the surface is taken first: in steps of
# the object, and as a share of the size of the segment, whose first tries
# end off its end (docs/MESH_OVERLAY.md SEG-10); and how many times farther
# where that is not enough.
ROUND = 0.5
SHARE = 0.06
FARTHER = 4.0


def lay_again(owner, mesh, positions, segments):
    """The `segments` of `owner`, (`Line`, index) each, whose control points
    just followed `mesh` (its vertices at `positions`), laid again between
    them (docs/MESH_OVERLAY.md SEG-02, SUI-02), their points anchored on it.
    Only the part of the mesh round them is given to the engine, a larger one
    where a segment reaches its border, so that a stroke of Sculpt Mode costs
    what it touches and not the whole mesh. A segment torn on the whole mesh
    keeps its best path (SUI-14)."""
    if not segments:
        return
    step = mesh_surface.step_of(owner)
    lines = list(dict.fromkeys(line for line, _ in segments))
    sheet, farther = mesh_surface.Sheet(mesh, positions), 1.0
    while segments:
        rounds, vertices = zip(*(line.round(k, step) for line, k in segments))
        part = sheet.part([(points, farther * reach) for points, reach in rounds], numpy.concatenate(vertices))
        laid, torn = {}, []
        for line, k in segments:
            points, stopped = part.paper.lay(line.segment(k), False, step)
            if stopped and not part.whole:
                torn.append((line, k))
            elif len(points) >= 2:
                laid[line, k] = points[:-1]
        if laid:
            points = numpy.concatenate(list(laid.values())).astype(numpy.float64)
            columns = anchored_on(mesh, part, positions, points)
            at = 0
            for (line, k), own in laid.items():
                line.laid[k] = {name: column[at:at + len(own)] for name, column in columns.items()}
                at += len(own)
        segments, farther = torn, FARTHER * farther
    for line in lines:
        line.put()


def anchored_on(mesh, part, positions, points):
    """`points`, laid on `part` of the surface, each anchored on its triangle:
    the columns `loops.put_points` takes."""
    corners, faces = part.triangles_at(points)
    weights = numpy.stack(barycentrics(points, *(positions[corners[:, k]] for k in range(3))), axis=1).astype(numpy.float32)
    return {"co": located(corners, weights, positions).astype(numpy.float32), "anchor_vertices": corners,
            "anchor_weights": weights, "anchor_face": numbers_at(mesh, faces)}


def remove(owner, index):
    """Loop `index` of the overlay of `owner` worked in taken away, the list
    keeping its place."""
    project = loops.layer(owner.data)
    pin_cycles.forget_loop(project, index)
    project.items.remove(index)
    if project.active > index or project.active >= len(project.items):
        loops.put(project, "active", project.active - 1)
    loops.redraw_views()


def owners():
    """The objects whose mesh has loops, in any overlay, one for each mesh."""
    done = set()
    for owner in bpy.data.objects:
        data = owner.data
        if owner.type != "MESH" or data is None or data.as_pointer() in done:
            continue
        if any(len(overlay.items) for overlay in data.mesh_overlays.items):
            done.add(data.as_pointer())
            yield owner


def step(context):
    """One look of the timer (`look`), the numbers of the faces read once."""
    global NUMBERS
    NUMBERS = {}
    try:
        look(context)
    finally:
        NUMBERS = None


def look(context):
    """The loops of an object whose shape stopped
    changing follow it, and the loops not yet anchored are, in every overlay,
    active, shown or not (docs/MESH_OVERLAY.md SUI-06)."""
    if editing(context):
        return
    for owner in owners():
        name, generation = owner.name, generation_of(owner)
        last = STATE["seen"].get(name)
        STATE["seen"][name] = generation
        if last != generation:
            continue  # still changing, or just seen: wait for the next look
        if STATE["followed"].get(name) != generation:
            moved = follow(context, owner)
            STATE["settle"] |= {(name, n) for n in moved}
            STATE["followed"][name] = generation
            catch_up(context, owner, moved)
        writes = loops.WRITES.get(owner.data.as_pointer(), 0)
        if STATE["writes"].get(name) != writes:
            STATE["writes"][name] = writes
            continue  # a tool is writing the loops: anchor them once it stops
        if owner.mode not in {"OBJECT", "EDIT"}:
            # In Sculpt Mode the surface the tools read (`mesh_surface.cut_surface`)
            # is the evaluated mesh, from before the strokes: a loop is
            # anchored once back in Object Mode. In Edit Mode it is the mesh
            # brought up to date from the edit mesh (`seen`): the loops are
            # cut at the end of each action there (Marc, 10 December 2026).
            continue
        key = key_of(context, owner)
        overlays = owner.data.mesh_overlays.items
        lost = [0, 0]
        for n in range(len(overlays)):
            with loops.working_in(owner.data, n):
                gone = laid_on(context, owner, n, key)
            lost = [lost[0] + gone[0], lost[1] + gone[1]]
        if STATE["numbered"].get(name) != (generation, key):
            # The faces numbered, once the loops that knew the numbers of
            # before are laid on them (docs/MESH_OVERLAY.md FAC-09): every
            # loop is then anchored anew, its points taking the numbers of
            # their faces.
            before = STATE["numbered"].get(name)
            if number_faces(owner, cut=before is None or before[1] != key):
                for overlay in overlays:
                    for loop in overlay.items:
                        loops.put(loop, "anchored", "")
                STATE["faces"].pop(name, None)
            NUMBERS.pop(name, None)
            STATE["numbered"][name] = (generation, key)
        for overlay in overlays:
            for loop in overlay.items:
                if len(loop.points) and not loop.anchored:
                    anchor(context, owner, loop)
        if STATE["faces"].get(name, (None,))[0] != key:
            # The faces as they are now: the way each faces, by its number,
            # for the next change to know where its faces deleted were.
            STATE["faces"][name] = (key, *faces_facing(seen(context, owner)))
        for n in range(len(overlays)):
            if (name, n) in STATE["settle"]:
                # The pins put right on the loops moved by the shape: after the
                # points are found again, the pins are imposed again (docs/MESH_OVERLAY.md).
                STATE["settle"].discard((name, n))
                with loops.working_in(owner.data, n):
                    edit_session.impose(context, owner, set(), settle=True)
        if any(lost):
            say(context, f"openclare: {owner.name}: faces gone under the curves: {lost[0]} of their points and "
                         f"{lost[1]} curves went with them")


def laid_on(context, owner, n, key):
    """The loops of the overlay `n` of `owner`, worked in, that were anchored
    on other faces than those of the topology `key`, laid on these
    (`reanchor`). How many of their points and how many loops went with their
    faces."""
    items = loops.layer(owner.data).items
    lost = [0, 0]
    for index in reversed(range(len(items))):
        loop = items[index]
        if not len(loop.points) or loop.anchored in ("", key):
            continue
        gone, whole = reanchor(context, owner, index, STATE["faces"].get(owner.name))
        STATE["settle"].add((owner.name, n))
        lost[0] += gone
        if whole:
            remove(owner, index)
            lost[1] += 1
    return lost


def catch_up(context, owner, moved):
    """At the first look at `owner` since the file was opened: the overlays
    that are not active may have been left behind, for an openclare of before
    moved the active one only. Those anchored on its faces as they are now
    have just followed (`moved`, their indices). The faces of the others
    changed since, and nothing tells which went: their loops are laid on the
    nearest surface with all their points, none taken for gone. Says which
    overlays moved, for the artist to look at them."""
    if owner.name in STATE["caught"] or owner.mode == "SCULPT":
        return
    STATE["caught"].add(owner.name)
    overlays, key = owner.data.mesh_overlays, key_of(context, owner)
    behind = {n for n in moved if n != overlays.active}
    for n, overlay in enumerate(overlays.items):
        if n == overlays.active:
            continue
        for index, loop in enumerate(overlay.items):
            if len(loop.points) and loop.anchored and loop.anchored != key:
                with loops.working_in(owner.data, n):
                    reanchor(context, owner, index, whole=True)
                behind.add(n)
                STATE["settle"].add((owner.name, n))
    if behind:
        names = ", ".join(overlays.items[n].name for n in sorted(behind))
        say(context, f"openclare: {owner.name}: the mesh changed while these overlays did not follow it, their curves "
                     f"are laid on it again, check them: {names}")


# How long what the look says stays in the status bar, in seconds.
SAID_FOR = 8.0


def say(context, text, seconds=SAID_FOR):
    """`text` in the status bar of every window for a while (there is no
    operator here to report it)."""
    STATE["said"] = text
    for window in context.window_manager.windows:
        window.workspace.status_text_set(text)
    if bpy.app.timers.is_registered(unsay):
        bpy.app.timers.unregister(unsay)
    bpy.app.timers.register(unsay, first_interval=seconds)


def unsay():
    for window in bpy.context.window_manager.windows:
        window.workspace.status_text_set(None)


def tick():
    try:
        step(bpy.context)
    except Exception as error:  # a timer that raises is never called again
        errors.record("anchor.tick", error)
    return INTERVAL


@bpy.app.handlers.persistent
@errors.guarded
def file_loaded(*_):
    STATE.update(fresh_state())
    # The timer that would take it back went with the file before.
    if STATE.pop("said", None):
        unsay()


def register():
    bpy.app.handlers.load_post.append(file_loaded)
    bpy.app.handlers.depsgraph_update_post.append(sculpted)
    if not bpy.app.timers.is_registered(tick):
        bpy.app.timers.register(tick, first_interval=INTERVAL, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(unsay):
        bpy.app.timers.unregister(unsay)
        unsay()
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)
    if file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(file_loaded)
    if sculpted in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(sculpted)
    STATE.update(fresh_state())
