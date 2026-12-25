"""The settings of a remesh, kept on each object to remesh
(`OpenclareSettings`), and what is read from them: the shape as the engine
takes it, the sizes asked for, what comes out."""

import math

import bpy
import numpy

from ..base import generations
from ..base.objects import scale_of
from . import experimental, shown


PRESETS = [
    ("organic", "Organic", "Sculpts and characters: edges follow the shape closely, quads are smaller where it bends"),
    ("animation", "Animation", "Meshes meant to deform: fewer irregular vertices, at some cost in fidelity"),
    ("hard-surface", "Hard surface", "Mechanical parts: edges sharper than 30 degrees are kept exactly"),
]
# The shapes the engine's presets of these names stand for, as the values of
# the settings they set. Files of 0.1, which named one of these, are still
# given its values. The add-on's own presets are files (presets/ here), each
# set apart from Default by a setting that is not experimental.
SHAPES = {
    "organic": dict(adaptive_size=50.0, quads_per_turn=12, quads_around=6, use_hard_edges=True, hard_edge_angle=math.radians(30.0),
                    follow_curvature=0.05, fewer_irregular=2.0, volume_fit=1.0),
    "animation": dict(adaptive_size=50.0, quads_per_turn=12, quads_around=6, use_hard_edges=True, hard_edge_angle=math.radians(30.0),
                      follow_curvature=0.05, fewer_irregular=3.0, volume_fit=1.0),
    "hard-surface": dict(adaptive_size=0.0, quads_per_turn=0, quads_around=0, use_hard_edges=True, hard_edge_angle=math.radians(30.0),
                         follow_curvature=0.02, fewer_irregular=2.0, volume_fit=1.0),
}
# The settings a preset of the shape holds, from the three blocks of the panel.
SHAPE_NAMES = [*(name for name in SHAPES["organic"] if name != "use_hard_edges"), "shading"]
# Where the presets of the shape are: those the add-on ships, Default and
# one for each kind of object (presets/ here), and those a user saves, under
# presets/ in Blender's own folder.
SHAPE_PRESETS = "openclare_shape"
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


def symmetry_axis(owner):
    """The axis of the remesh's Symmetry of `owner`: 0, 1 or 2, or None when
    it is off. The remesh mirrors the curves it reads across it."""
    settings = getattr(owner, "openclare", None)
    symmetry = getattr(settings, "symmetry", "NONE") if settings is not None else "NONE"
    return "XYZ".index(symmetry) if symmetry in ("X", "Y", "Z") else None


def is_a_mesh(settings, candidate):
    return candidate.type == "MESH"


# How many times smaller than the largest the smallest quad is at first.
SIZE_RANGE = 8.0


def smallest_of(settings):
    """The edge of the smallest quad asked for, in the scene: its share of the
    largest."""
    return settings.largest_quad * settings.smallest_share / 100.0


def size_of_quads(owner, depsgraph=None, count=None):
    """The edge, in the scene, of as many equal squares as the Quads of
    `owner` (or as `count`) covering its surface: the Largest when Sizes is
    first asked for."""
    mesh = shown.evaluated(owner, depsgraph).data if depsgraph is not None else owner.data
    area = numpy.empty(len(mesh.polygons), numpy.float64)
    mesh.polygons.foreach_get("area", area)
    return (float(area.sum()) / max(count or owner.openclare.quads, 1)) ** 0.5 * scale_of(owner)


def fill_largest(settings, depsgraph=None):
    """With Sizes asked for, a Largest of 0 is given the size of the Quads,
    and shown: no size stands hidden behind a 0."""
    owner = settings.id_data
    if settings.target != "SIZE" or settings.largest_quad > 0.0 or getattr(owner, "type", None) != "MESH":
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
    return {
        "adaptivity": round(settings.adaptive_size / 100.0, 6),
        "quads_a_turn": settings.quads_per_turn,
        "quads_around": settings.quads_around,
        # The hard edges reach the remesh as curves alone (Convert to Mesh
        # Overlay): none found by their angle, but for N-gons, whose faces
        # are the flat parts between the edges sharper than the angle.
        "edge_angle": round(math.degrees(settings.hard_edge_angle), 4) if of_ngons(settings) else "none",
        "alignment": round(settings.follow_curvature, 6),
        "singularity_reach": round(settings.fewer_irregular, 6),
        "volume_fit": round(settings.volume_fit, 6),
    }


def decimating(settings):
    """Whether `settings` ask for Blender's Decimate rather than the engine."""
    settings = experimental.effective(settings)
    return settings.output == "TRIANGLES" and settings.triangles_for == "SHAPE"


def of_ngons(settings):
    """Whether these settings ask for flat parts as faces of many sides: an
    experimental output, quads while those are hidden."""
    return experimental.value(settings, "output") == "NGONS"


def of_cage(settings):
    """Whether these settings ask for a cage for a Subdivision Surface, by
    the engine's chain by slices: an experimental output, quads while those
    are hidden."""
    return experimental.value(settings, "output") == "CAGE"


def draft_first(settings):
    """Whether a run of the engine with these settings of the object shows a
    draft first: one of a result with loops to close (Blender's Decimate,
    the triangles and the cage have none)."""
    return experimental.effective(settings).output not in {"TRIANGLES", "CAGE"}


def legacy_inputs(settings):
    """The edges the remesh of a file of before followed that it no longer
    reads, by their names: Hard Edges, Marked Sharp, Marked Seams."""
    return [name for name, on in (("Hard Edges", settings.use_hard_edges), ("Marked Sharp", settings.use_marked_sharp),
                                  ("Marked Seams", settings.use_marked_seams)) if on]


class FollowedOverlay(bpy.types.PropertyGroup):
    """A Mesh Overlay the remesh follows, by its name (the `name` every
    property group has)."""


def followed_names(settings):
    """The names of the Mesh Overlays the remesh follows, in the order they
    were followed. The setting of files of before, which named one
    (`overlay`), counts until it is moved (`adopt_followed`)."""
    names = [one.name for one in settings.followed]
    if settings.overlay and settings.overlay not in names:
        names.append(settings.overlay)
    return names


def adopt_followed(settings):
    """The one overlay a file of before followed (`overlay`) moved to the
    overlays followed."""
    if settings.overlay:
        follow(settings, settings.overlay, True)
        settings.overlay = ""


def follow(settings, name, on=True):
    """Has the remesh follow the overlay named `name`, or no longer."""
    known = [one.name for one in settings.followed]
    if on and name not in known:
        settings.followed.add().name = name
    elif not on and name in known:
        settings.followed.remove(known.index(name))
    if not on and settings.overlay == name:
        settings.overlay = ""


def set_followed(settings, names):
    """Has the remesh follow the overlays named `names`, and no other."""
    settings.overlay = ""
    settings.followed.clear()
    for name in names:
        follow(settings, name, True)


def rename_followed(settings, old, new):
    """An overlay followed renamed: followed under its new name."""
    for one in settings.followed:
        if one.name == old:
            one.name = new
    if settings.overlay == old:
        settings.overlay = new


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
    # Read only in files of before several overlays were followed, which
    # named the one: moved to `followed` (`adopt_followed`).
    overlay: bpy.props.StringProperty(
        options=set(),
        name="Mesh Overlay",
        description="Read only in files of before: the one Mesh Overlay the remesh followed",
    )
    source: bpy.props.PointerProperty(
        options=set(),
        name="Object",
        type=bpy.types.Object,
        poll=is_a_mesh,
        description=(
            "Read only in the settings of a scene saved by openclare 0.1: the object those settings are given to"
        ),
    )
    # Read only in files of 0.1, which named a preset of the engine: turned
    # into the values of the shape it stood for (see `adopt_preset`).
    preset: bpy.props.EnumProperty(
        options=set(),
        name="Preset", description="The preset of files saved by openclare 0.1", items=PRESETS, default="organic"
    )
    output: bpy.props.EnumProperty(
        options=set(),
        name="Output",
        description="What the object is remeshed into",
        items=[
            ("QUADS", "Quads", "Quads, with edge loops that follow the shape: to model, sculpt on, animate", "NONE", 0),
            (
                "TRIANGLES",
                "Triangles",
                "Triangles of one size or as the shape asks, close to equilateral: for simulation, 3D printing, "
                "collision",
                "NONE",
                1,
            ),
            (
                "NGONS",
                "N-gons",
                "Beta. Quads, and each flat part as a few faces of many sides, creased all round: fewer "
                "faces, which a Subdivision Surface subdivides as it does the quads. A flat part one face can "
                "stand for takes no quads at all",
                experimental.ICON,
                2,
            ),
            (
                "CAGE",
                "SubD Cage",
                "Alpha. A cage for a Subdivision Surface, made by cutting the shape across with planes: its "
                "edge loops follow the rings they cut, creased where a ring turns a corner. Comes with its "
                "Subdivision Surface modifier. Hard edges, curves and poles are not followed",
                experimental.ICON,
                3,
            ),
        ],
        default="QUADS",
    )
    triangles_for: bpy.props.EnumProperty(
        options=set(),
        name="For",
        description="What the triangles are for, which says what makes them",
        items=[
            (
                "SIMULATION",
                "Simulation",
                "Beta. Triangles close to equilateral, made by openclare: for cloth and soft bodies, an even "
                "surface",
                experimental.ICON,
                0,
            ),
            (
                "SHAPE",
                "Shape",
                "Triangles that keep closest to the shape, stretched where it needs them, made by Blender's "
                "Decimate (Collapse): for printing and collision meshes. Hard edges, curves and materials are not "
                "followed",
                "NONE",
                1,
            ),
        ],
        default="SIMULATION",
    )
    target: bpy.props.EnumProperty(
        options=set(),
        name="Ask For",
        description="What says how dense the mesh is",
        items=[
            (
                "COUNT",
                "Number",
                "A number of quads: the shape says where they are smaller, and the number is kept",
                "NONE",
                0,
            ),
            (
                "SIZE",
                "Sizes",
                "The largest and the smallest quad: the shape says which where, and the number of quads is what "
                "that makes",
                "NONE",
                1,
            ),
        ],
        default="COUNT",
        update=lambda settings, context: size_changed(settings),
    )
    quads: bpy.props.IntProperty(
        options=set(),
        name="Quads",
        description="Number of quads asked for; Sizes starts the Largest at the edge of that many equal squares",
        default=3000,
        min=1,
        soft_min=100,
        soft_max=50_000,
    )
    largest_quad: bpy.props.FloatProperty(
        options=set(),
        name="Largest",
        description=(
            "Edge of the largest quads, in the units of the scene: what the shape is meshed with wherever "
            "it asks for nothing smaller. Set to 0, it takes the edge of as many equal squares as Quads"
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
            "Edge of the smallest quads, as a share of the Largest: thin parts and tight bends get quads "
            "down to that size, and what would call for smaller comes out coarser than its shape asks"
        ),
        subtype="PERCENTAGE",
        default=100.0 / SIZE_RANGE,
        min=0.1,
        max=100.0,
        precision=1,
    )
    # The same Quads, as a share of the faces of the object: not kept, read
    # and written through the number. Changing one changes the other.
    quads_ratio: bpy.props.FloatProperty(
        options=set(),
        name="Ratio",
        description="The number of quads asked for, as a share of the faces of the object as it is seen",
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
            "Edge of the smallest quads, in the units of the scene: the share beside it of the Largest, "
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
            "With a number asked for, how much the size of the quads follows the curvature: at 0 % they are all "
            "the same size; towards 100 % they get smaller where the shape bends and larger where it is flat, "
            "for the same number in total. With sizes asked for, Quads per Turn says it"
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
            "With sizes asked for, the quads that go round a cylinder, whatever its radius: where the shape bends, "
            "the quads are as small as it takes for that many to go round, no larger than the largest and no "
            "smaller than the smallest. 0 does not look at how the shape bends"
        ),
        default=12,
        min=0,
        soft_max=32,
    )
    quads_around: bpy.props.IntProperty(
        options=set(),
        name="Quads Around Thin Parts",
        description=(
            "Beta. Fewest quads that go round a thin part, a finger: smaller quads there and larger elsewhere, "
            "for the part to keep its volume instead of coming out flat. 0 does not look at thickness"
        ),
        default=6,
        min=0,
        soft_max=16,
    )
    # Read only in files of before the remesh read curves alone: the edges
    # these followed are made curves by Computed Mesh Overlay, and the
    # panel says that they are no longer read (`legacy_inputs`).
    use_hard_edges: bpy.props.BoolProperty(
        options=set(),
        name="Hard Edges",
        description="Read only in files of before: the remesh followed the hard edges. Computed Mesh Overlay "
        "makes them curves",
        default=False,
    )
    hard_edge_angle: bpy.props.FloatProperty(
        options=set(),
        name="Angle",
        description="How sharp an edge of the object must be to be a hard edge: drawn by Openclare Inspect, made "
        "curves by Enable Remesh Project, and shaded sharp by Shading By Angle",
        subtype="ANGLE",
        default=math.radians(30.0),
        min=0.0,
        max=math.pi,
    )
    use_marked_sharp: bpy.props.BoolProperty(
        options=set(),
        name="Marked Sharp",
        description="Read only in files of before: the remesh followed the edges marked sharp. Convert to Mesh "
        "Overlay makes them curves",
        default=False,
    )
    use_marked_seams: bpy.props.BoolProperty(
        options=set(),
        name="Marked Seams",
        description="Read only in files of before: the remesh followed the edges marked as seams. Convert to Mesh "
        "Overlay makes them curves",
        default=False,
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
        name="Density",
        description=(
            "Vertex group painted with the density wanted (Weight Paint): quads are smallest where the weight "
            "is 1, largest where it is 0. Leave empty for none"
        ),
    )
    density_factor: bpy.props.FloatProperty(
        options=set(),
        name="Factor",
        description=(
            "How many times more quads a weight of 1 gets than a weight of 0, for the same area. "
            "At 4, their edges are half as long; at 1 the paint has no effect"
        ),
        default=4.0,
        min=1.0,
        soft_max=16.0,
        max=100.0,
    )
    shape_quads_per_turn: bpy.props.IntProperty(
        options={"HIDDEN"},
        name="Quads per Turn Written",
        description=(
            "The Quads per Turn Density from Shape read the shape with before it switched it off: what it reads "
            "the shape with again while Quads per Turn stays off and its group is the Density"
        ),
        default=0,
        min=0,
    )
    shape_adaptive_size: bpy.props.FloatProperty(
        options={"HIDDEN"},
        name="Adaptive Size Written",
        description=(
            "The Adaptive Size Density from Shape read the shape with before it switched it off: what it reads "
            "the shape with again while Adaptive Size stays off and its group is the Density"
        ),
        subtype="PERCENTAGE",
        default=0.0,
        min=0.0,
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
