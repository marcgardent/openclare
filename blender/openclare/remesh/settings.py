"""The settings of a remesh, kept on each object to remesh
(`OpenclareSettings`), and what is read from them: the shape as the engine
takes it, the sizes asked for, what comes out."""

import math

import bpy
import numpy

from ..base import generations, keys
from ..base.objects import scale_of
from . import experimental, shown


PRESETS = [
    ("organic", "Organic", "Sculpts and characters: edges follow the shape closely, quads are smaller where it bends"),
    ("animation", "Animation", "Meshes meant to deform: fewer irregular vertices, at some cost in fidelity"),
    ("hard-surface", "Hard surface", "Mechanical parts: edges sharper than 30 degrees are kept exactly"),
]
# The shapes the engine's presets of these names stand for, as the values of
# the settings they set. The add-on's own presets are files (presets/ here), each
# set apart from Default by a setting that is not experimental.
SHAPES = {
    "organic": dict(adaptive=True, adaptive_size=50.0, quads_per_turn=12, quads_around=6, hard_edge_angle=math.radians(30.0),
                    follow_curvature=0.05, fewer_irregular=2.0, volume_fit=1.0),
    "animation": dict(adaptive=True, adaptive_size=50.0, quads_per_turn=12, quads_around=6, hard_edge_angle=math.radians(30.0),
                      follow_curvature=0.05, fewer_irregular=3.0, volume_fit=1.0),
    "hard-surface": dict(adaptive=False, adaptive_size=50.0, quads_per_turn=12, quads_around=6,
                         hard_edge_angle=math.radians(30.0),
                         follow_curvature=0.02, fewer_irregular=2.0, volume_fit=1.0),
}
# The settings a preset of the shape holds, from the panels Density and
# openclare. The type, the number, the sizes and the paint are the object's.
SHAPE_NAMES = [*SHAPES["organic"], "shading"]
# Where the presets of the shape are: those the add-on ships, Default and
# one for each kind of object (presets/ here), and those a user saves, under
# presets/ in Blender's own folder.
SHAPE_PRESETS = "openclare_shape"
# The types of the panel Density: what each makes, and whether it is asked
# for by the size of the faces rather than by their number.
TYPES = {
    "QUAD_POLYCOUNT": ("QUADS", False),
    "QUAD_SIZE": ("QUADS", True),
    "TRIANGLE_POLYCOUNT": ("TRIANGLES", False),
    "TRIANGLE_SIZE": ("TRIANGLES", True),
    "DECIMATE": ("TRIANGLES", False),
    "NGON_POLYCOUNT": ("NGONS", False),
    "NGON_SIZE": ("NGONS", True),
    "CAGE_POLYCOUNT": ("CAGE", False),
    "CAGE_SIZE": ("CAGE", True),
}
# The area of an equilateral triangle of edge 1.
EQUILATERAL = math.sqrt(3.0) / 4.0
# What the engine is given under these values: the shapes are said in full.
BASE_PRESET = "organic"


def detail_changed(settings, context):
    # Here: the forms read the settings.
    from .forms import detail_changed as changed

    changed(settings, context)
    generations.settings_written(settings.id_data)


def forms_toggled(settings, context):
    # Here: the forms read the settings.
    from .forms import turned

    turned(settings.id_data)
    generations.settings_written(settings.id_data)


def size_changed(settings):
    fill_largest(settings)
    generations.settings_written(settings.id_data)


def paint_changed(settings):
    # Here: the density reads the settings.
    from .density import painted_on

    painted_on(settings.id_data)
    generations.settings_written(settings.id_data)


def symmetry_axis(owner):
    """The axis of the remesh's Symmetry of `owner`: 0, 1 or 2, or None when
    it is off. The remesh mirrors the curves it reads across it."""
    settings = getattr(owner, keys.SETTINGS, None)
    symmetry = getattr(settings, "symmetry", "NONE") if settings is not None else "NONE"
    return "XYZ".index(symmetry) if symmetry in ("X", "Y", "Z") else None


def is_a_mesh(settings, candidate):
    return candidate.type == "MESH"


# How many times smaller than the largest the smallest quad is at first.
SIZE_RANGE = 8.0


def smallest_of(settings):
    """The edge of the smallest quad set, in the scene: its share of the
    largest."""
    return settings.largest_quad * settings.smallest_share / 100.0


def type_of(settings):
    """The type the object is remeshed as: its own, or quads while that is of
    a level hidden."""
    return experimental.value(settings, "density_type")


def output_of(settings):
    """What comes out: QUADS, TRIANGLES, NGONS or CAGE."""
    return TYPES[type_of(settings)][0]


def by_size(settings):
    """Whether the size of the faces is asked for, not their number."""
    return TYPES[type_of(settings)][1]


def asks_sizes(settings):
    """Whether sizes are asked for, with a largest: without one the number
    is."""
    return by_size(settings) and settings.largest_quad > 0.0


def adapts(settings):
    """Whether the faces are smaller in places: Adaptive, but for a cage,
    which has one size."""
    return settings.adaptive and output_of(settings) != "CAGE"


def automatic(settings):
    """Whether the shape says where the faces are smaller."""
    return adapts(settings) and settings.density_mode == "AUTO"


def painted_by(settings):
    """The vertex group that says where the faces are smaller; empty for
    none."""
    return settings.density_group if adapts(settings) and settings.density_mode == "MANUAL" else ""


def sizes_of(settings):
    """The largest and the smallest face asked for, in the scene: the same
    where one size is."""
    return settings.largest_quad, smallest_of(settings) if adapts(settings) else settings.largest_quad


def contrast_of(settings):
    """How many times more faces a weight of 1 gets than a weight of 0, for
    the same area: by size, what takes the Largest to the Smallest."""
    if not asks_sizes(settings):
        return settings.density_factor
    largest, smallest = sizes_of(settings)
    return (largest / smallest) ** 2


def squares_of(settings):
    """The number asked for, as squares of the same edge over the same
    surface: a triangle covers less than a square."""
    return max(settings.quads, 1) * (EQUILATERAL if output_of(settings) == "TRIANGLES" else 1.0)


def asked_of(settings):
    """All that the sizes of the faces asked for depend on, but for the shape
    and the weights painted, as JSON can hold it: what a setting without
    effect holds is left out."""
    shape = shape_of(settings)
    painted = painted_by(settings)
    asked = [round(size, 9) for size in sizes_of(settings)] if asks_sizes(settings) else [
        round(squares_of(settings), 3)]
    return [asks_sizes(settings), *asked, shape["adaptivity"] if not asks_sizes(settings) else 0.0,
            shape["quads_a_turn"] if asks_sizes(settings) else 0, shape["quads_around"],
            painted, round(contrast_of(settings), 6) if painted else 0.0]


def size_of_quads(owner, depsgraph=None, count=None):
    """The edge, in the scene, of as many equal faces as `owner` asks for (or
    of `count` squares) covering its surface: the Largest when a size is
    first asked for."""
    mesh = shown.evaluated(owner, depsgraph).data if depsgraph is not None else owner.data
    area = numpy.empty(len(mesh.polygons), numpy.float64)
    mesh.polygons.foreach_get("area", area)
    return (float(area.sum()) / max(count or squares_of(owner.oc1_settings), 1e-9)) ** 0.5 * scale_of(owner)


def fill_largest(settings, depsgraph=None):
    """With a size asked for, a Largest of 0 is given the size of as many
    faces as the number, and shown: no size stands hidden behind a 0."""
    owner = settings.id_data
    if not by_size(settings) or settings.largest_quad > 0.0 or getattr(owner, "type", None) != "MESH":
        return
    if depsgraph is None:
        try:
            depsgraph = bpy.context.evaluated_depsgraph_get()
        except (AttributeError, RuntimeError):
            depsgraph = None
    size = size_of_quads(owner, depsgraph)
    if size > 0.0:
        settings.largest_quad = size


def set_smallest(settings, length):
    """A Smallest typed as a length: kept as its share of the Largest."""
    if settings.largest_quad > 0.0:
        settings.smallest_share = min(max(100.0 * length / settings.largest_quad, 0.1), 100.0)


def source_faces(settings):
    """The faces of the object the settings are of, as it is seen (modifiers
    applied) where that can be read, else of its mesh."""
    owner = settings.id_data
    if getattr(owner, "type", None) != "MESH":
        return 0
    try:
        return len(shown.evaluated(owner, bpy.context.evaluated_depsgraph_get()).data.polygons)
    except (AttributeError, RuntimeError, ReferenceError):
        return len(owner.data.polygons)


def quads_ratio_of(settings):
    """The Quads asked for, as a share of the faces of the object."""
    faces = source_faces(settings)
    return 100.0 * settings.quads / faces if faces else 0.0


def set_quads_ratio(settings, ratio):
    """A share of the faces typed: kept as the number of Quads it makes."""
    faces = source_faces(settings)
    if faces:
        settings.quads = max(1, round(ratio * faces / 100.0))


def shape_of(settings):
    """The settings of the shape as the engine takes them."""
    settings = experimental.effective(settings)
    read = automatic(settings)
    return {
        "adaptivity": round(settings.adaptive_size / 100.0, 6) if read else 0.0,
        "quads_a_turn": settings.quads_per_turn if read else 0,
        "quads_around": settings.quads_around if adapts(settings) else 0,
        # The hard edges reach the remesh as curves alone (Convert to Mesh
        # Overlay): none found by their angle, but for N-gons, whose faces
        # are the flat parts between the edges sharper than the angle.
        "edge_angle": round(math.degrees(settings.hard_edge_angle), 4) if of_ngons(settings) else "none",
        "alignment": round(settings.follow_curvature, 6),
        "singularity_reach": round(settings.fewer_irregular, 6),
        "volume_fit": round(settings.volume_fit, 6),
    }


def decimating(settings):
    """Whether `settings` ask for Blender's Decimate rather than the engine:
    not without Adaptive, Decimate following the shape always."""
    return type_of(settings) == "DECIMATE" and settings.adaptive


def of_ngons(settings):
    """Whether these settings ask for flat parts as faces of many sides."""
    return output_of(settings) == "NGONS"


def of_cage(settings):
    """Whether these settings ask for a cage for a Subdivision Surface, by
    the engine's chain by slices."""
    return output_of(settings) == "CAGE"


def draft_first(settings):
    """Whether a run of the engine with these settings of the object shows a
    draft first: one of a result with loops to close (Blender's Decimate,
    the triangles and the cage have none)."""
    return output_of(settings) not in {"TRIANGLES", "CAGE"}


class FollowedOverlay(bpy.types.PropertyGroup):
    """A Mesh Overlay the remesh follows, by its name (the `name` every
    property group has)."""


def followed_names(settings):
    """The names of the Mesh Overlays the remesh follows, in the order they
    were followed."""
    return [one.name for one in settings.followed]


def follow(settings, name, on=True):
    """Has the remesh follow the overlay named `name`, or no longer."""
    known = followed_names(settings)
    if on and name not in known:
        settings.followed.add().name = name
    elif not on and name in known:
        settings.followed.remove(known.index(name))


def set_followed(settings, names):
    """Has the remesh follow the overlays named `names`, and no other."""
    settings.followed.clear()
    for name in names:
        follow(settings, name, True)


def rename_followed(settings, old, new):
    """An overlay followed renamed: followed under its new name."""
    for one in settings.followed:
        if one.name == old:
            one.name = new


class OpenclareSettings(bpy.types.PropertyGroup):
    project_enabled: bpy.props.BoolProperty(
        options=set(),
        name="Remesh Project",
        description="The object has been set up for a remesh: its settings are shown. Enable Remesh Project sets it",
        default=False,
    )
    followed: bpy.props.CollectionProperty(
        type=FollowedOverlay,
        options=set(),
        name="Mesh Overlays Followed",
        description="The Mesh Overlays of the mesh whose curves the remesh follows, by their names: the quads have "
        "edges along them",
    )
    density_type: bpy.props.EnumProperty(
        options=set(),
        name="Type",
        description="Which faces the object is remeshed into, and whether by their number or by their size",
        items=[
            ("QUAD_POLYCOUNT", "Quad Polycount", "A number of quads, with edge loops that follow the shape", "NONE", 0),
            ("QUAD_SIZE", "Quad Size", "Quads of a size, with edge loops that follow the shape: their number is what "
             "that makes", "NONE", 1),
            ("TRIANGLE_POLYCOUNT", "Triangle Polycount", "A number of triangles close to equilateral: for cloth, soft "
             "bodies, simulation", "NONE", 2),
            ("TRIANGLE_SIZE", "Triangle Size", "Triangles close to equilateral, of a size: their number is what that "
             "makes", "NONE", 3),
            ("DECIMATE", "Decimate", "A number of triangles that keep closest to the shape, stretched where it needs "
             "them, made by Blender's Decimate (Collapse): for printing and collision meshes. Hard edges, curves and "
             "materials are not followed", "NONE", 4),
            ("NGON_POLYCOUNT", "N-gon Polycount", "Beta. A number of quads, then each flat part as a few faces of many "
             "sides, creased all round: fewer faces, which a Subdivision Surface subdivides as it does the quads",
             experimental.ICON, 5),
            ("NGON_SIZE", "N-gon Size", "Beta. Quads of a size, then each flat part as a few faces of many sides, "
             "creased all round", experimental.ICON, 6),
            ("CAGE_POLYCOUNT", "Cage Polycount", "Alpha. A number of quads for a Subdivision Surface, made by cutting "
             "the shape across with planes: the edge loops follow the rings they cut. Hard edges, curves and poles "
             "are not followed", experimental.ICON, 7),
            ("CAGE_SIZE", "Cage Size", "Alpha. Quads of a size for a Subdivision Surface, made by cutting the shape "
             "across with planes: the edge loops follow the rings they cut. Hard edges, curves and poles are not "
             "followed", experimental.ICON, 8),
        ],
        default="QUAD_POLYCOUNT",
        update=lambda settings, context: size_changed(settings),
    )
    adaptive: bpy.props.BoolProperty(
        options=set(),
        name="Adaptive",
        description="Smaller faces in places, where the shape or a paint asks for them. Off, one size is aimed at "
        "everywhere",
        default=True,
        update=lambda settings, context: generations.settings_written(settings.id_data),
    )
    density_mode: bpy.props.EnumProperty(
        options=set(),
        name="Density",
        description="What says where the faces are smaller",
        items=[
            ("AUTO", "Auto", "The shape, read by each remesh"),
            ("MANUAL", "Manual", "A vertex group, painted by hand"),
        ],
        default="AUTO",
        update=lambda settings, context: generations.settings_written(settings.id_data),
    )
    quads: bpy.props.IntProperty(
        options=set(),
        name="Quads",
        description="Number of faces asked for",
        default=3000,
        min=1,
        soft_min=100,
        soft_max=50_000,
    )
    largest_quad: bpy.props.FloatProperty(
        options=set(),
        name="Largest",
        description=(
            "Edge of the largest faces, in the units of the scene: what the shape is meshed with wherever "
            "nothing smaller is asked for. Set to 0, it takes the edge of as many equal faces as the number "
            "last asked for"
        ),
        default=0.0,
        min=0.0,
        subtype="DISTANCE",
        precision=4,
        update=lambda settings, context: size_changed(settings),
    )
    smallest_share: bpy.props.FloatProperty(
        options=set(),
        name="Smallest",
        description=(
            "Edge of the smallest faces, as a share of the Largest: no face is made smaller, whatever the "
            "shape or the paint asks for"
        ),
        subtype="PERCENTAGE",
        default=100.0 / SIZE_RANGE,
        min=0.1,
        max=100.0,
        precision=1,
    )
    # The same number, as a share of the faces of the object: not kept, read
    # and written through the number. Changing one changes the other.
    quads_ratio: bpy.props.FloatProperty(
        options=set(),
        name="Ratio",
        description="The number asked for, as a share of the faces of the object as it is seen",
        min=0.0,
        soft_max=100.0,
        subtype="PERCENTAGE",
        precision=2,
        get=quads_ratio_of,
        set=set_quads_ratio,
    )
    # The same Smallest, as a length of the scene: not kept, read and written
    # through its share. Changing one changes the other.
    smallest_quad: bpy.props.FloatProperty(
        options=set(),
        name="Smallest",
        description=(
            "Edge of the smallest faces, in the units of the scene: the share beside it of the Largest, "
            "which is what is kept"
        ),
        min=0.0,
        subtype="DISTANCE",
        precision=4,
        get=lambda settings: smallest_of(settings),
        set=set_smallest,
    )
    adaptive_size: bpy.props.FloatProperty(
        options=set(),
        name="Adaptive Size",
        description=(
            "How much the size of the faces follows the curvature: at 0 % the bends count for nothing; towards "
            "100 % the faces get smaller where the shape bends and larger where it is flat, for the same number "
            "in total"
        ),
        subtype="PERCENTAGE",
        default=50.0,
        min=0.0,
        max=100.0,
    )
    quads_per_turn: bpy.props.IntProperty(
        options=set(),
        name="Quads per Turn",
        description=(
            "The faces that go round a cylinder, whatever its radius: where the shape bends, they are as small as "
            "it takes for that many to go round, no larger than the largest and no smaller than the smallest. "
            "0 does not look at how the shape bends"
        ),
        default=12,
        min=0,
        soft_max=32,
    )
    quads_around: bpy.props.IntProperty(
        options=set(),
        name="Quads Around Thin Parts",
        description=(
            "Fewest quads that go round a thin part, a finger: smaller quads there and larger elsewhere, "
            "for the part to keep its volume instead of coming out flat. 0 does not look at thickness"
        ),
        default=6,
        min=0,
        soft_max=16,
    )
    hard_edge_angle: bpy.props.FloatProperty(
        options=set(),
        name="Flat Parts Angle",
        description="An edge of the object sharper than this bounds a flat part, and is never inside one face. It is "
        "a hard edge too: drawn by Openclare Inspect, kept by Snap to Hard Edges, made a curve by Enable Remesh "
        "Project, and shaded sharp by Shading By Angle",
        subtype="ANGLE",
        default=math.radians(30.0),
        min=0.0,
        max=math.pi,
    )
    shading: bpy.props.EnumProperty(
        options=set(),
        name="Shading",
        description="How the faces of the result are shaded",
        items=[
            (
                "BY_ANGLE", "By Angle",
                "Smooth, but sharp across the edges sharper than the angle of the hard edges: a sculpt stays "
                "smooth, a mechanical part keeps its edges crisp",
            ),
            ("SMOOTH", "Smooth", "Every face smooth"),
            ("FLAT", "Flat", "Every face flat"),
        ],
        default="BY_ANGLE",
    )
    follow_curvature: bpy.props.FloatProperty(
        options=set(),
        name="Follow Curvature",
        description=(
            "Beta. How strongly the edges are drawn along the directions in which the shape bends, against how "
            "smoothly they flow. 0 ignores the curvature; higher follows the shape more closely, with more "
            "irregular vertices"
        ),
        default=0.05,
        min=0.0,
        soft_max=0.2,
        step=0.1,
        precision=3,
    )
    fewer_irregular: bpy.props.FloatProperty(
        options=set(),
        name="Fewer Irregular Vertices",
        description=(
            "Beta. Irregular vertices closer than this many quads to one of the opposite kind are cancelled with "
            "it. 0 keeps them all; higher gives fewer, and edges that follow the shape a little less: for "
            "meshes meant to deform"
        ),
        default=2.0,
        min=0.0,
        soft_max=6.0,
        step=50,
        precision=1,
    )
    volume_fit: bpy.props.FloatProperty(
        options=set(),
        name="Volume Fit",
        description=(
            "Beta. How far the vertices leave the surface, at the very end, for the mesh to keep the volume of the "
            "shape. 0 leaves them on the surface, where the faces run under it wherever it bulges; 1 puts "
            "as much of the mesh above the surface as below"
        ),
        subtype="FACTOR",
        default=1.0,
        min=0.0,
        max=1.0,
    )
    forms_added: bpy.props.BoolProperty(
        options=set(),
        name="Forms Panel",
        description="The object has the panel Forms: Add Modifier adds it, the cross of its header removes it. An "
        "object with a Detail Size or Forms has it too",
        default=False,
    )
    forms_on: bpy.props.BoolProperty(
        options=set(),
        name="Forms",
        description="Read the Forms. Off, they are kept and the remesh reads the source",
        default=True,
        update=lambda settings, context: forms_toggled(settings, context),
    )
    detail_size: bpy.props.FloatProperty(
        options=set(),
        name="Detail Size",
        description=(
            "Details smaller than this, the steps of a voxel remesh, the pores, the scratches, are smoothed out "
            "of the Forms, on which the remesh is decided. Make Forms makes them; the smaller, the longer "
            "it takes. 0 for none"
        ),
        subtype="DISTANCE",
        unit="LENGTH",
        default=0.0,
        min=0.0,
        soft_max=1.0,
        update=lambda settings, context: detail_changed(settings, context),
    )
    density_group: bpy.props.StringProperty(
        options=set(),
        name="Vertex Group",
        description="Vertex group painted with the density wanted: the faces are smallest where the weight is 1, "
        "largest where it is 0",
        update=lambda settings, context: paint_changed(settings),
    )
    density_painted_on: bpy.props.StringProperty(
        options={"HIDDEN"},
        name="Painted On",
        description="What tells the mesh the vertex group was written or picked on",
    )
    density_factor: bpy.props.FloatProperty(
        options=set(),
        name="Factor",
        description=(
            "How many times more faces a weight of 1 gets than a weight of 0, for the same area. "
            "At 4, their edges are half as long; at 1 the paint has no effect"
        ),
        default=4.0,
        min=1.0,
        soft_max=16.0,
        max=100.0,
    )
    symmetry: bpy.props.EnumProperty(
        options=set(),
        name="Symmetry",
        description=(
            "The quads come out the same on both sides of the plane through the origin of the object across "
            "this axis, in the object's own axes. The object must be the same on both sides"
        ),
        items=[
            ("NONE", "None", "No plane of symmetry"),
            ("X", "X", "The plane across the object's X axis"),
            ("Y", "Y", "The plane across the object's Y axis"),
            ("Z", "Z", "The plane across the object's Z axis"),
        ],
        default="NONE",
    )
    export_materials: bpy.props.BoolProperty(
        options=set(),
        name="Materials",
        description=(
            "Give each quad of the result the material of the surface it lies on, and keep the borders "
            "between materials as lines of edges where that can be done. Has no effect on an object of "
            "one material"
        ),
        default=True,
    )
    export_sharp_edges: bpy.props.BoolProperty(
        options=set(),
        name="Sharp Edges",
        description=(
            "Mark as sharp the edges of the result along an edge marked sharp on the original, and along a "
            "curve marked Sharp: the marks you made, and no other. A hard edge found by its angle is followed, "
            "not marked"
        ),
        default=True,
    )


CLASSES = (FollowedOverlay, OpenclareSettings)
