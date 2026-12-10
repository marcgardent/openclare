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
December 2026): a point hanging over a hole, whose nearest place is on an
open edge of the mesh and far from it, goes with its faces, and the curve is
cut there (Marc, 6 December 2026), as Delete cuts it at its points, a
segment that ran over the hole cut too, each piece ending on the rim of the
hole, where its line leaves the surface (Marc, 10 December 2026); a new
topology (Subdivide, Knife, a remesh) moves points without taking any away, for it opens no edge on a closed
surface. A loop left with fewer than two points goes.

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

import bpy

from . import draw, errors, loops, pins, preview

# How often the timer looks, in seconds.
INTERVAL = 0.25
# A loop moved less than this (in the space of the object) is not written.
MOVED = 1e-7
# A point anchored again on an open edge of the mesh (the rim of a hole),
# further than this from it in steps of the object (`draw.step_of`), had its
# faces deleted: it goes with them.
ORPHAN = 2.0
# A line cut at a hole ends where it is no further than this from the
# surface, in steps of the object: on the rim.
CLIP = 0.25

# The generation of each object at the last tick, and the one its loops last
# followed; the topology key of each object as seen, by generation; how many
# times its loops had been written at the last tick.
STATE = {"seen": {}, "followed": {}, "keys": {}, "writes": {}, "sculpted": {}, "settle": set()}


def topology_key(mesh):
    """What tells whether the faces of `mesh` are the same: its counts, and
    checksums of the vertices of its corners and of the sizes of its faces."""
    import numpy

    corners = numpy.empty(len(mesh.loops), numpy.int32)
    mesh.loops.foreach_get("vertex_index", corners)
    sizes = numpy.empty(len(mesh.polygons), numpy.int32)
    mesh.polygons.foreach_get("loop_total", sizes)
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
    to date from the edit mesh; otherwise the evaluated one (`draw.seen_of`)."""
    if sculpting(owner):
        return owner.data
    if owner.mode == "EDIT":
        # Blender tells this as a change of geometry: not one of shape, or
        # each look would see the shape still changing and wait for ever.
        preview.loops_written(owner.data)
        owner.update_from_editmode()
    return draw.seen_of(owner, context.evaluated_depsgraph_get()).data


def generation_of(owner):
    """What changes when the shape of `owner` as seen changes: the changes
    counted by the preview, those of Sculpt Mode, and the mode."""
    name = owner.name
    return preview.generation_of(name), STATE["sculpted"].get(name, 0), owner.mode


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
    import numpy

    first, second = b - a, c - a
    normal = numpy.cross(first, second)
    area = numpy.linalg.norm(normal)
    if area > 0.0:
        normal = normal / numpy.sqrt(area)
    return numpy.array([first, second, normal]).T


def places(context, owner, points):
    """The anchors of `points` (in the space of the object) on `owner` as it
    is seen: their vertices (n × 3) and weights (n × 2); None if the surface
    has no place for one of them."""
    import mathutils
    import numpy

    surface = draw.cut_surface(context, owner)
    tree = draw.SURFACE["tree"]
    polygons = surface.polygons
    points = numpy.asarray(points, numpy.float64).reshape(-1, 3)
    found = [tree.find_nearest(mathutils.Vector(point)) for point in points]
    if any(hit[0] is None for hit in found):
        return None
    if not len(points):
        return numpy.zeros((0, 3), numpy.int32), numpy.zeros((0, 2), numpy.float32)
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
    return vertices, weights.astype(numpy.float32)


def barycentrics(points, a, b, c):
    """The weights on b and on c of each of `points` in the plane of its
    triangle (a, b, c), rows of the arrays; 0 for a flat triangle."""
    import numpy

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
    import numpy

    flat = numpy.empty(width * len(collection), kind)
    collection.foreach_get(name, flat)
    return flat.reshape(-1, width)


def anchor(context, owner, loop):
    """Anchors `loop` on `owner` as it is seen now; leaves it unanchored if
    one of its points has no place."""
    import numpy

    points = loops.points_of(loop).astype(numpy.float64)
    found = places(context, owner, points)
    controls = [numpy.array(control.co, numpy.float64) for control in loop.controls]
    at_controls = places(context, owner, controls) if controls else (numpy.zeros((0, 3), numpy.int32), None)
    if found is None or at_controls is None:
        loop.anchored = ""
        return
    positions = draw.cut_surface(context, owner).positions
    # On their places: a point drawn off the surface is laid on it, as the
    # engine would lay it. Written with nothing tagged (`loops.put`).
    loops.put_points(loop, {"co": located(*found, positions).astype(numpy.float32), "anchor_vertices": found[0],
                            "anchor_weights": found[1]})
    if controls:
        for control, vertices, weights in zip(loop.controls, *at_controls):
            control.anchor_vertices, control.anchor_weights = vertices.tolist(), weights.tolist()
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
    import numpy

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
    near = 1e-4 * draw.step_of(owner)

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


def reanchor(context, owner, index):
    """Loop `index`, anchored on faces that are no longer the mesh's, laid
    again from where its points are: each on the nearest place of the
    surface. Where faces were deleted under it, the loop is cut there
    (docs/DOM.md 1.4, Marc, 10 December 2026): what ran over the faces
    deleted goes, and each piece left ends on the rim of the hole, where its
    line left the surface: a control point is put there, the segment split
    in two (de Casteljau). Each piece left of two points or more is a loop,
    the first keeping `index` (`keyboard.rebuilt`). Returns how many control
    points or points went, and whether the loop went (no piece left).
    Anchored by the timer a moment later."""
    import numpy

    from . import bezier, edit, fit, keyboard

    loop = owner.data.openclare_loops.items[index]
    tree = draw.surface_tree(context, owner)
    step = draw.step_of(owner)
    far, near = ORPHAN * step, CLIP * step
    on_rim = rim(context, owner)

    def placed(point):
        place, _, polygon, gap = tree.find_nearest(tuple(point))
        if place is None or (gap > far and on_rim(place, polygon)):
            return None
        return tuple(place)

    def loose(point):
        """Whether `point` hangs over a hole, however little."""
        place, _, polygon, gap = tree.find_nearest(tuple(point))
        return place is None or (gap > near and on_rim(place, polygon))

    closed = loop.closed and len(loop.points) > 2
    line = loops.points_of(loop).astype(numpy.float64)
    orphans = [n for n, point in enumerate(line) if placed(point) is None]
    if not len(loop.controls):
        runs = bezier.cut_runs(len(line), closed, orphans, ())
        if not runs:
            return len(line), True
        if not orphans:
            loops.set_points(loop, [placed(point) for point in line], closed)
            return 0, False
        pieces = [clip_run(line, run, closed, loose, placed) for run in runs]
        for piece in pieces[1:]:
            loops.add(owner.data, piece, False, loops.marks_of(loop))
            made, loop = owner.data.openclare_loops.items[-1], owner.data.openclare_loops.items[index]
            for name in keyboard.SETTINGS:
                loops.put(made, name, getattr(loop, name))
        loops.set_points(loop, pieces[0], False)
        return len(orphans), False
    old = loops.curve_of(loop)
    # Where the line of each segment leaves the surface or comes back to
    # it: a control point put there, on the rim of the hole.
    samples = 32
    clips = {}
    for segment_index, (start, end) in enumerate(bezier.pairs(old, closed)):
        segment = (start[0], start[2], end[1], end[0])

        def at(t, segment=segment):
            return fit.bezier(segment, t)

        over = [placed(at(k / samples)) is None for k in range(samples + 1)]
        for k in range(samples):
            if over[k] == over[k + 1]:
                continue
            kept, gone = ((k + 1) / samples, k / samples) if over[k] else (k / samples, (k + 1) / samples)
            t = clipped_at(at, kept, gone, loose)
            if 1e-3 < t < 1.0 - 1e-3:
                clips.setdefault(segment_index, []).append(t)
    surface = draw.surface_of(tree)
    curve, origin = list(old), list(range(len(old)))
    for segment_index in sorted(clips, reverse=True):
        # From the last cut of the segment back: its first part is still
        # segment `segment_index`, from 0 to the cut before.
        upper = 1.0
        for t in sorted(clips[segment_index], reverse=True):
            curve = bezier.added(curve, closed, segment_index, t / upper, surface)
            origin.insert(segment_index + 1, None)
            upper = t
    count = len(curve)
    moved, gone = [], set()
    for n, (co, left, right, corner) in enumerate(curve):
        place = placed(co)
        if place is None:
            gone.add(n)
            moved.append((co, left, right, corner))
            continue
        shift = bezier.sub(place, co)
        moved.append((place, bezier.add(left, shift), bezier.add(right, shift), corner))
    # The segments that run over the hole between two points left (the
    # points put on its rim, or a hole under a segment only).
    cuts = set()
    for n, (start, end) in enumerate(bezier.pairs(curve, closed)):
        segment = (start[0], start[2], end[1], end[0])
        if any(placed(fit.bezier(segment, t)) is None for t in (0.25, 0.5, 0.75)):
            cuts.add(n)
    lost = len({origin[n] for n in gone if origin[n] is not None})
    runs = bezier.cut_runs(count, closed, gone, cuts)
    if not runs:
        return len(old), True
    if runs == [list(range(count))]:
        # Nothing cut: the curve laid again where its points are, each
        # keeping its id and its pin (`pins`).
        laid, _ = draw.laying(context, owner, step, 0.25 * step)(moved, closed)
        if len(laid) < 2:
            return len(old), True
        loops.set_curve(loop, moved, laid, closed, origin)
        return 0, False
    session = edit.Session(context, owner, index)
    session.curve = moved
    if not keyboard.rebuilt(context, owner, index, session, runs, origin):
        return len(old), True
    return lost, False


def clip_run(line, run, closed, loose, placed):
    """The points of the run `run` of `line` (a loop kept as points), laid
    on the surface, its ends that hang over the hole taken away and the
    place where the line leaves the surface put at each end instead."""
    import numpy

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


def follow(context, owner):
    """Moves the loops of `owner` anchored on its faces as they are now to
    their anchors. Returns how many moved."""
    import numpy

    key = key_of(context, owner)
    mesh = seen(context, owner)
    positions = None
    moved = 0
    for loop in owner.data.openclare_loops.items:
        if not loop.anchored or loop.anchored != key or not len(loop.points):
            continue
        if positions is None:
            positions = read(mesh.vertices, "co", 3, numpy.float32).astype(numpy.float64)
        vertices = read(loop.points, "anchor_vertices", 3, numpy.int32)
        weights = read(loop.points, "anchor_weights", 2, numpy.float32)
        points = located(vertices, weights, positions)
        if numpy.abs(points - loops.points_of(loop)).max() < MOVED:
            continue
        loops.put_points(loop, {"co": points.astype(numpy.float32), "anchor_vertices": vertices,
                                "anchor_weights": weights})
        for control in loop.controls:
            vertices = numpy.array(control.anchor_vertices, numpy.int32)
            co = located(vertices[None], numpy.array([control.anchor_weights], numpy.float32), positions)[0]
            axes = frame(*(positions[vertex] for vertex in vertices))
            control.co = co.tolist()
            control.left = (co + axes @ numpy.array(control.left_frame)).tolist()
            control.right = (co + axes @ numpy.array(control.right_frame)).tolist()
        moved += 1
    if moved:
        loops.redraw_views()
    return moved


def remove(owner, index):
    """Loop `index` of `owner` taken away, the list keeping its place."""
    project = owner.data.openclare_loops
    pins.forget_loop(project, index)
    project.items.remove(index)
    if project.active > index or project.active >= len(project.items):
        loops.put(project, "active", project.active - 1)
    loops.redraw_views()


def owners():
    """The objects whose mesh has loops, one for each mesh."""
    done = set()
    for owner in bpy.data.objects:
        data = owner.data
        if owner.type != "MESH" or data is None or data.as_pointer() in done:
            continue
        if len(data.openclare_loops.items):
            done.add(data.as_pointer())
            yield owner


def step(context):
    """One look of the timer: the loops of an object whose shape stopped
    changing follow it, and the loops not yet anchored are."""
    if editing(context):
        return
    for owner in owners():
        name, generation = owner.name, generation_of(owner)
        last = STATE["seen"].get(name)
        STATE["seen"][name] = generation
        if last != generation:
            continue  # still changing, or just seen: wait for the next look
        if STATE["followed"].get(name) != generation:
            if follow(context, owner):
                STATE["settle"].add(name)
            STATE["followed"][name] = generation
        writes = loops.WRITES.get(owner.data.as_pointer(), 0)
        if STATE["writes"].get(name) != writes:
            STATE["writes"][name] = writes
            continue  # a tool is writing the loops: anchor them once it stops
        if owner.mode not in {"OBJECT", "EDIT"}:
            # In Sculpt Mode the surface the tools read (`draw.cut_surface`)
            # is the evaluated mesh, from before the strokes: a loop is
            # anchored once back in Object Mode. In Edit Mode it is the mesh
            # brought up to date from the edit mesh (`seen`): the loops are
            # cut at the end of each action there (Marc, 10 December 2026).
            continue
        key = key_of(context, owner)
        items = owner.data.openclare_loops.items
        lost = [0, 0]
        for index in reversed(range(len(items))):
            loop = items[index]
            if not len(loop.points):
                continue
            if not loop.anchored:
                anchor(context, owner, loop)
            elif loop.anchored != key:
                gone, whole = reanchor(context, owner, index)
                STATE["settle"].add(name)
                lost[0] += gone
                if whole:
                    remove(owner, index)
                    lost[1] += 1
        if name in STATE["settle"]:
            # The pins put right on the loops moved by the shape: after the
            # points are found again, the pins are imposed again (docs/DOM.md).
            STATE["settle"].discard(name)
            pins.impose(context, owner, set(), settle=True)
        if any(lost):
            print(f"openclare: {owner.name}: faces gone under the loops: {lost[0]} of their points and "
                  f"{lost[1]} loops went with them")


def tick():
    try:
        step(bpy.context)
    except Exception as error:  # a timer that raises is never called again
        errors.record("anchor.tick", error)
    return INTERVAL


@bpy.app.handlers.persistent
@errors.guarded
def file_loaded(*_):
    STATE.update(seen={}, followed={}, keys={}, writes={}, sculpted={}, settle=set())


def register():
    bpy.app.handlers.load_post.append(file_loaded)
    bpy.app.handlers.depsgraph_update_post.append(sculpted)
    if not bpy.app.timers.is_registered(tick):
        bpy.app.timers.register(tick, first_interval=INTERVAL, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)
    if file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(file_loaded)
    if sculpted in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(sculpted)
    STATE.update(seen={}, followed={}, keys={}, writes={}, sculpted={}, settle=set())
