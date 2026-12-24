"""What a file keeps of the overlays, looked over once when it is opened or
appended from (docs/MESH_OVERLAY.md, Files from elsewhere). A .blend may come
from anyone, and Blender keeps whatever number it finds in it. What cannot be
used is taken out here, in memory, and said; the file on disk is not touched
until it is saved. So the tools, the timers and the remesh read curves whose
coordinates are numbers and whose pins go round.

What a file may well hold and that is no longer true, as the anchors of a
curve on a mesh changed since, is checked where it is read (`anchor.follow`).
"""

import bpy
import numpy

from ..base import errors
from . import anchor, pin_cycles
from .anchor import FAR, read

# Past this, an id has little room left for those to come: all are given anew.
LAST_ID = 2 ** 30
# How long what was left out stays said in the status bar, in seconds.
SAID_FOR = 20.0


def in_place(curve):
    """Whether every coordinate of `curve` is a number, and one a model may
    have."""
    kept = [(curve.points, "co")] + [(curve.controls, name) for name in ("co", "left", "right")]
    # Not a number is not below FAR either.
    return all((numpy.abs(read(one, name, 3, numpy.float32)) <= FAR).all() for one, name in kept if len(one))


def leave_out(overlay):
    """The curves of `overlay` that are not `in_place` taken away; how many."""
    gone = [index for index, curve in enumerate(overlay.items) if not in_place(curve)]
    for index in reversed(gone):
        overlay.items.remove(index)
    return len(gone)


def on_cycles(ids, kinds, targets):
    """Which control points, given by their ids, kinds and targets, are on a
    true cycle of pins (`pin_cycles`): each of its points named by one other,
    and round to the first."""
    found = numpy.zeros(len(ids), bool)
    after = {}
    for n in numpy.flatnonzero((kinds == pin_cycles.X) & (ids > 0)).tolist():
        after.setdefault(int(ids[n]), (n, int(targets[n])))
    done = set()
    for start in after:
        path, at = {}, start
        while at in after and at not in done:
            done.add(at)
            path[at] = len(path)
            at = after[at][1]
        # Back on this path: a cycle from there, the rest a tail into it.
        cycle = list(path)[path[at]:] if at in path else []
        if len(cycle) > 1:
            found[[after[one][0] for one in cycle]] = True
    return found


def mend_points(overlay):
    """The numbers the control points of `overlay` name each other by put
    right: a pin that goes round no cycle, or a hold on no mirror, taken away;
    an id two points bear, or one out of range, given anew. How many points
    were let go of."""
    controls = [control for curve in overlay.items for control in curve.controls]
    if not controls:
        return 0
    ids, kinds, targets, axes = (
        numpy.concatenate([read(curve.controls, name, 1, numpy.int32)[:, 0] for curve in overlay.items])
        for name in ("id", "pin_kind", "pin_target", "mirror_axis"))
    # The kind 1, of before, is taken away by the first edit (`pin_cycles.tidy`).
    lost = (kinds != pin_cycles.NONE) & (kinds != 1) & ~on_cycles(ids, kinds, targets)
    astray = (axes < 0) | (axes > 3)
    for n in numpy.flatnonzero(lost).tolist():
        pin_cycles.unpin(controls[n])
    for n in numpy.flatnonzero(astray).tolist():
        controls[n].mirror_axis = 0
    mend_ids(overlay, controls, ids)
    return int((lost | astray).sum())


def mend_ids(overlay, controls, ids):
    """Each id of `controls` borne by one of them alone, and the next one of
    `overlay` past them all. A pin keeps the first point of the id it names,
    the one `on_cycles` followed."""
    known = ids > 0
    _, first = numpy.unique(ids, return_index=True)
    twice = known.copy()
    twice[first] = False
    if ids.max() >= LAST_ID or overlay.next_id >= LAST_ID:
        # Few enough points for ids from 1: a point is hundreds of bytes.
        kept = numpy.flatnonzero(known & ~twice).tolist()
        new = {int(ids[n]): k + 1 for k, n in enumerate(kept)}
        for n in kept:
            controls[n].id = new[int(ids[n])]
            if controls[n].pin_kind == pin_cycles.X:
                controls[n].pin_target = new[controls[n].pin_target]
        overlay.next_id = len(new) + 1
    elif overlay.next_id <= ids.max():
        overlay.next_id = int(ids.max()) + 1
    for n in numpy.flatnonzero(twice).tolist():
        # Given an id as a new point is (`loops.give_ids`).
        controls[n].id = 0


def said(curves, points):
    """What was taken out, in words."""
    parts = [f"{count} {what}{'s' if count > 1 else ''} {done}"
             for count, what, done in ((curves, "curve", "left out"), (points, "point", "unpinned")) if count]
    return f"openclare: damaged Mesh Overlay data in this file: {', '.join(parts)}. The file keeps them until you save"


def look_over(meshes):
    """The overlays of `meshes` looked over: what cannot be used taken out,
    and said once for them all."""
    curves = points = 0
    for mesh in meshes:
        for overlay in mesh.mesh_overlays.items:
            curves += leave_out(overlay)
            points += mend_points(overlay)
    if curves or points:
        anchor.say(bpy.context, said(curves, points), SAID_FOR)


@bpy.app.handlers.persistent
@errors.guarded
def imported(*_):
    """Objects appended, linked or pasted, and their meshes with them. The
    others have been looked over already, and lose nothing."""
    look_over(bpy.data.meshes)


def register():
    bpy.app.handlers.blend_import_post.append(imported)


def unregister():
    if imported in bpy.app.handlers.blend_import_post:
        bpy.app.handlers.blend_import_post.remove(imported)
