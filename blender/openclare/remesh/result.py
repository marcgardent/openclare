"""What a run made: its mesh, with the marks asked for, and the object made
of it next to the original."""

import pathlib

import bpy
import numpy

from ..base.objects import select_only
from .edges import along_lines, crease_edges, flag_edges, mark_curve_edges, segments_of
from .report import REPORT
from .request import engine_input, engine_run
from .settings import of_cage, of_ngons, output_of
from .shown import socket


def quads_of(
    source, preset, settings, density=None, on_stage=None, materials=False, curves=(), sharp_edges=False,
    creases=False,
):
    """A new mesh datablock: `source`, an evaluated mesh, remeshed into quads
    with the engine's `settings` on top of `preset`, and `density` if given
    (one weight per vertex of `source`), and the report of the run.
    `on_stage`, if given, is told the name of each stage as it begins.
    `materials` gives the mesh the materials of `source`, each face that of
    the surface it lies on, with the borders between them kept as lines of
    edges. `curves` are guide curves, as `loops.loops_of` gives them, in the
    space of `source`. `sharp_edges` marks as sharp the edges that follow a hard
    edge marked sharp on `source` or a sharp curve; `creases` gives a crease
    weight to the edges that should stay sharp when the mesh is subdivided,
    what the faces of many sides and the extensions need. The three
    steps, for a run that does not wait: `engine_input`, `engine_run`,
    `mesh_of`."""
    given = engine_input(
        source, preset, settings, density, materials, curves=curves, sharp_edges=sharp_edges, creases=creases
    )
    return mesh_of(engine_run(given, on_stage), given)


def mesh_of(made, given):
    """The mesh datablock of what a run made, with what `given` asked for
    (materials, sharp edges, creases), and the report of the run."""
    mesh = bpy.data.meshes.new("openclare")
    positions = made.positions
    if given.stretch is not None:
        positions = (positions.reshape(-1, 3) / given.stretch).astype(numpy.float32).ravel()
    mesh.vertices.add(len(positions) // 3)
    mesh.vertices.foreach_set("co", positions)
    mesh.loops.add(len(made.corners))
    mesh.loops.foreach_set("vertex_index", made.corners.astype(numpy.int32))
    mesh.polygons.add(len(made.sizes))
    starts = numpy.zeros(len(made.sizes), numpy.int32)
    numpy.cumsum(made.sizes[:-1], out=starts[1:])
    mesh.polygons.foreach_set("loop_start", starts)
    mesh.polygons.foreach_set("loop_total", made.sizes.astype(numpy.int32))
    mesh.update(calc_edges=True)
    mesh.validate()
    report = made.report
    if made.face_groups is not None:
        for material in given.materials:
            mesh.materials.append(material)
        mesh.polygons.foreach_set("material_index", made.face_groups.astype(numpy.int32))
        report["materials"] = len(numpy.unique(made.face_groups))
    if given.sharp_edges:
        hard = made.hard_edges.reshape(-1, 2)
        marked = hard[along_lines(segments_of(mesh, hard), given.marked_lines)]
        report["sharp_edges"] = flag_edges(mesh, "use_edge_sharp", marked)
    if given.creases:
        report["creases"] = crease_edges(mesh, *made.creases)
    if made.curve_edges is not None:
        mark_curve_edges(mesh, made.curve_edges, given.curve_marks, report, given.sharp_edges)
    return mesh, report


def shade(mesh, shading):
    """The faces of `mesh` flat or smooth, as the setting `shading` says;
    By Angle is smooth, and sharp across the edges by `smooth_by_angle`,
    on the object."""
    if shading == "FLAT":
        mesh.shade_flat()
    else:
        mesh.shade_smooth()


SMOOTH_BY_ANGLE = "Smooth by Angle"


def is_smooth_by_angle(modifier):
    group = modifier.node_group if modifier.type == "NODES" else None
    return group is not None and group.name.startswith(SMOOTH_BY_ANGLE)


def _smooth_group():
    """The node group of Blender's Smooth by Angle: the file's, or else read
    from the assets Blender comes with; None if they do not have it."""
    there = bpy.data.node_groups.get(SMOOTH_BY_ANGLE)
    if there is not None:
        return there
    path = pathlib.Path(bpy.utils.system_resource("DATAFILES"), "assets", "geometry_nodes", "smooth_by_angle.blend")
    if not path.exists():
        return None
    with bpy.data.libraries.load(str(path), link=False) as (held, wanted):
        wanted.node_groups = [name for name in held.node_groups if name == SMOOTH_BY_ANGLE]
    return next(iter(wanted.node_groups), None)


def smooth_by_angle(obj, shading, angle):
    """The modifier of Blender that shades `obj` sharp across the edges
    sharper than `angle` and those marked sharp, when `shading` is By
    Angle; none otherwise. No edge of the mesh is marked for it: the only
    sharp marks are those the user made."""
    for modifier in list(obj.modifiers):
        if is_smooth_by_angle(modifier):
            obj.modifiers.remove(modifier)
    if shading != "BY_ANGLE":
        return
    with bpy.context.temp_override(
        object=obj, active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]
    ):
        try:
            bpy.ops.object.shade_auto_smooth(angle=angle)
        except RuntimeError:
            pass
    # Before Blender 5 the operator does nothing, or fails, until Blender has
    # read its own assets: the modifier is then made here, as it would.
    if not any(is_smooth_by_angle(modifier) for modifier in obj.modifiers):
        group = _smooth_group()
        if group is not None:
            modifier = obj.modifiers.new(SMOOTH_BY_ANGLE, "NODES")
            modifier.use_pin_to_last = True
            modifier.node_group = group
            socket(modifier, "Angle").value = angle


CAGE = ".cage"


def kind_of(settings):
    """What the names of a result end with, by what these settings make of it."""
    if output_of(settings) == "TRIANGLES":
        return ".tris"
    return ".ngons" if of_ngons(settings) else CAGE if of_cage(settings) else ".quads"


def subdivided(obj):
    """`obj`, a cage, with the Subdivision Surface modifier it is made for:
    two levels in the viewport and for the render, its creases used."""
    modifier = obj.modifiers.new("Subdivision", "SUBSURF")
    modifier.levels = modifier.render_levels = 2
    modifier.use_creases = True


def place_result(context, original, mesh, kind, report):
    """The object of `mesh`, remeshed from `original` and named after it with
    `kind`: shaded as its settings say, where `original` is, in its
    collections, keeping `original` for Remesh Again and `report` for its
    panel; made the only one selected, and the active one."""
    settings = original.oc1_settings
    shade(mesh, settings.shading)
    mesh.name = f"{original.data.name}{kind}"
    remeshed = bpy.data.objects.new(f"{original.name}{kind}", mesh)
    remeshed.matrix_world = original.matrix_world
    remeshed.oc1_source = original
    remeshed[REPORT] = {key: str(value) for key, value in report.items()}
    for collection in original.users_collection or [context.collection]:
        collection.objects.link(remeshed)
    if kind == CAGE:
        subdivided(remeshed)
    smooth_by_angle(remeshed, settings.shading, settings.hard_edge_angle)
    select_only(context, remeshed)
    return remeshed
