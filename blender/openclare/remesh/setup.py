"""Enable Remesh Project: the one button an object to remesh has, and the
five questions it asks in the panel, which set the object up.

Shape, Use, Size, Guides, Pipeline. Each answer only picks settings the panel
has already (a preset of the shape, Quad Size and its Largest, Symmetry,
what the quads follow) or adds a panel the object may be given by hand, Forms
and Computed Mesh Overlay (docs/MESH_OVERLAY_IMPLEMENTATION.md OCP-07):
nothing reaches the engine that the panels could not set, and no curve is
written. Skip enables with the answers given so far, the rest from their
preset; on the first step it enables the Default preset and asks nothing.

Once enabled (`OpenclareSettings.project_enabled`) the panel of the object is
the usual one, filled.

The questions are drawn in the panel of the object itself (`place`),
not in a dialog: a Blender dialog stays open under its buttons, and a
popup does not open from a script, so Back and Next, and the Quad Picker that
runs on the object, would each leave a window behind. The answers are kept in
the window manager (`OpenclareSetup`) while they are asked.
"""

import ast
import math
import os
import textwrap

import bpy

from ..base.objects import object_of, object_to_remesh
from . import computed, curves, forms, picker, settings as remesh_settings, shown
from .settings import SHAPE_PRESETS, size_of_quads, source_faces

STEPS = ("Shape", "Use", "Size", "Guides", "Pipeline")
LAST = len(STEPS) - 1
# The quads whose equal squares give the size the Largest starts at.
DEFAULT_COUNT, LOW_POLY_COUNT = 3000, 1000
TRIANGLE_COUNTS = (("1000", "Light"), ("3000", "Medium"), ("10000", "Dense"), ("30000", "Very dense"))

SOURCES = (
    ("sculpt", "Sculpt or character", "Organic forms from Sculpt Mode or another sculpting app"),
    ("hard", "Hard-surface model", "Mechanical parts, crisp edges, flat faces"),
    ("scan", "3D scan", "Photogrammetry or scanner output, a noisy surface"),
)
USES = (
    ("animation", "Animation", "Deforms with a rig"),
    ("subdiv", "Subdivision and sculpting", "Smoothed by a Subdivision Surface, sculpted further"),
    ("lowpoly", "Game asset, low poly", "Few faces, a clean silhouette"),
    ("print", "3D print or collision", "Triangles close to the shape"),
)
# What a preset says, in the questions. Triangles is no preset: the Default one
# is written and Decimate reads none of it.
SAYS = {
    "Default": "",
    "Organic": "Edges follow the bends closely, smaller quads where the shape curves. Smooth shading.",
    "Animation": "Fewer irregular vertices, for a mesh that deforms. Edges you marked Sharp are followed.",
    "Hard Surface": "Edges sharper than 30° kept exactly, quads of one size, none of the volume pushed off the surface.",
    "Low Poly": "Few quads, 8 per turn of a cylinder, edges sharper than 40° kept.",
    "Scan": "The curvature is not followed: the noise of a scan would mislead it.",
    "Triangles": "Triangles that keep closest to the shape, made by Blender’s Decimate (Collapse). Hard edges, curves "
                 "and materials are not followed.",
}
TRIANGLES = "Triangles"
# What the last step says.
CURVES_SAY = "Add curves to structure the remesher: draw them on the object in the 3D view, and the quads follow them."
MODELS_SAY = "In the Show modifier of the object, up to three models to switch between:"
MODELS = (
    ("Source", "The original, shown as it is."),
    ("Draft", "The first cast, in seconds: it judges the settings."),
    ("Refined", "The optimized model, with its loops closed."),
)
APPLY_SAY = "Apply the modifier: the model shown becomes the mesh of the object."

# The questions under way: whether they are asked, the object it is about (its
# `session_uid`), its step,
# the size picked on the object (None while none was), and what the object
# had before it was picked on, to put back if the questions are given up.
STATE = {"open": False, "owner": 0, "step": 0, "size": None, "before": None}


# What the answers say -------------------------------------------------------


def preset_file(name):
    """The file of the preset of the shape called `name`."""
    folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "presets", SHAPE_PRESETS)
    return os.path.join(folder, name.replace(" ", "_") + ".py")


def preset_values(name):
    """The settings a preset of the shape holds, as {name: value}: its lines
    `settings.name = value` read, not run."""
    with open(preset_file(name), encoding="utf-8") as lines:
        tree = ast.parse(lines.read())
    values = {}
    for line in tree.body:
        if isinstance(line, ast.Assign) and isinstance(line.targets[0], ast.Attribute) \
                and isinstance(line.targets[0].value, ast.Name) and line.targets[0].value.id == "settings":
            values[line.targets[0].attr] = ast.literal_eval(line.value)
    return values


def preset_of(source, use):
    """The preset the two first answers pick: its name."""
    if use == "print":
        return TRIANGLES
    if use == "lowpoly":
        return "Low Poly"
    if use == "animation":
        return "Animation"
    return {"sculpt": "Organic", "hard": "Hard Surface", "scan": "Scan"}[source]


def values_of(name):
    """The settings the preset `name` writes."""
    return preset_values("Default" if name == TRIANGLES else name)


def count_of(use):
    """The quads whose equal squares the Largest starts at."""
    return LOW_POLY_COUNT if use == "lowpoly" else DEFAULT_COUNT


# The edges the answers start from for each preset of the shape: (its hard
# edges, its edges marked Sharp).
GUIDES = {
    "Default": (True, False), "Hard Surface": (True, True), "Low Poly": (True, True), "Organic": (False, False),
    "Scan": (False, False), "Animation": (False, True),
}


def guides_of(name):
    """The edges the quads follow under the preset `name`: hard edges, edges
    marked Sharp. Triangles follow neither."""
    return (False, False) if name == TRIANGLES else GUIDES.get(name, (False, False))


def angle_of(name):
    """The angle of the hard edges of the preset `name`, in degrees."""
    return round(values_of(name)["hard_edge_angle"] * 180.0 / math.pi)


class Answers:
    """What the five questions come to: the preset, and what is set beyond
    it. `size` is the Largest picked on the object, None for the size of
    `count` equal squares; `detail` the Detail Size of the Forms, 0 to
    smooth nothing out; `overlay` the names of the Mesh Overlays followed,
    None for those the object follows (or none). Without `asked`, the
    panels Forms and Computed Mesh Overlay are left as they are."""

    def __init__(self, preset="Default", count=DEFAULT_COUNT, size=None, symmetry="NONE", hard=None, sharp=None,
                 materials=False, detail=0.0, overlay=None, asked=True):
        self.preset, self.count, self.size, self.symmetry = preset, count, size, symmetry
        guides = guides_of(preset)
        self.hard = guides[0] if hard is None else hard
        self.sharp = guides[1] if sharp is None else sharp
        self.materials, self.detail, self.overlay, self.asked = materials, detail, overlay, asked

    @property
    def triangles(self):
        return self.preset == TRIANGLES


def enable(owner, answers):
    """Sets `owner` up as the answers say, with the settings of its panels,
    and marks it as a remesh project. Its mesh is not touched, no curve is
    written, and nothing is computed: the first remesh does."""
    settings = owner.oc1_settings
    # An earlier project whose modifier was applied is over.
    shown.forget(owner)
    for name, value in values_of(answers.preset).items():
        setattr(settings, name, value)
    settings.symmetry = answers.symmetry
    if answers.overlay is not None:
        remesh_settings.set_followed(settings, answers.overlay)
    settings.quads = answers.count
    if answers.triangles:
        # Decimate keeps a number of triangles, not a size.
        settings.density_type, settings.adaptive = "DECIMATE", True
    else:
        settings.density_type = "QUAD_SIZE"
        settings.smallest_share = 100.0 / remesh_settings.SIZE_RANGE
        settings.largest_quad = answers.size if answers.size else size_of_quads(
            owner, bpy.context.evaluated_depsgraph_get(), answers.count)
    # The shape says where the quads are smaller: a paint is picked by hand.
    settings.density_mode = "AUTO"
    settings.project_enabled = True
    # Decimate reads neither: nothing was asked about them.
    if answers.asked and not answers.triangles:
        set_forms(owner, answers.detail)
        set_computed(owner, answers)


def set_forms(owner, detail):
    """The panel Forms added and turned on at the Detail Size `detail`; for
    0, turned off where the object has it, and not added."""
    settings = owner.oc1_settings
    if detail > 0.0:
        settings.forms_added, settings.forms_on = True, True
        settings.detail_size = detail
    elif forms.has_forms(owner):
        settings.forms_on = False


def set_computed(owner, answers):
    """The panel Computed Mesh Overlay added for the sources the answers
    tick, the others unticked; with none ticked it is not added, and one the
    object has stays with its sources unticked."""
    overlay = computed.of(owner)
    if answers.hard or answers.sharp or answers.materials:
        overlay.added, overlay.followed = True, True
    if not overlay.added:
        return
    overlay.degrees = answers.hard
    if answers.hard:
        overlay.angle = owner.oc1_settings.hard_edge_angle
    overlay.marked = answers.sharp
    if answers.sharp:
        overlay.sharp, overlay.seam = True, False
    overlay.materials = answers.materials


def default_answers():
    """What Start Default enables: the Default preset, the Largest at the
    size of 3,000 equal squares, no question asked, and no panel added: that
    is the artist's to do, by *Add Modifier* or the questions."""
    return Answers(hard=False, sharp=False, asked=False)


# The answers kept while the questions are asked ------------------------------------


def smooth_changed(self, context):
    """Ticked, the Detail Size starts from that of the object, or from the
    size of its smallest quads."""
    owner = current()
    if not self.smooth or self.detail_size > 0.0 or owner is None:
        return
    largest = STATE["size"] or size_of_quads(owner, context.evaluated_depsgraph_get(), count_of(self.use))
    self.detail_size = owner.oc1_settings.detail_size or largest / remesh_settings.SIZE_RANGE


def preset_changed(self, _context):
    """The guides start from the preset the shape and the use pick."""
    name = preset_of(self.source, self.use)
    self.hard, self.sharp = guides_of(name)


class OpenclareSetup(bpy.types.PropertyGroup):
    source: bpy.props.EnumProperty(
        name="Shape", items=[(i, label, sub) for i, label, sub in SOURCES], default="sculpt", update=preset_changed)
    use: bpy.props.EnumProperty(
        name="Use", items=[(i, label, sub) for i, label, sub in USES], default="subdiv", update=preset_changed)
    density: bpy.props.EnumProperty(
        name="Triangles", items=[(i, label, "") for i, label in TRIANGLE_COUNTS], default="3000")
    symmetry: bpy.props.EnumProperty(
        name="Symmetry", items=[("NONE", "None", ""), ("X", "X", ""), ("Y", "Y", ""), ("Z", "Z", "")],
        default="NONE")
    hard: bpy.props.BoolProperty(name="Hard edges")
    sharp: bpy.props.BoolProperty(name="Edges marked Sharp")
    materials: bpy.props.BoolProperty(name="Materials")
    smooth: bpy.props.BoolProperty(
        name="Smooth out small details", description="Read the object without its small details, by the panel Forms",
        update=smooth_changed)
    detail_size: bpy.props.FloatProperty(
        name="Detail Size", description="Details smaller than this are smoothed out", subtype="DISTANCE",
        unit="LENGTH", default=0.0, min=0.0, soft_max=1.0)
    curves: bpy.props.BoolProperty(name="Curves drawn on the mesh", default=True)


def overlay_names(owner):
    """The Mesh Overlays of the mesh of `owner`, by name."""
    listed = curves.overlays_of(owner)
    return [item.name for item in getattr(*listed)] if listed is not None else []


def two_materials(owner):
    """Whether the slots of `owner` hold two materials or more: it may have
    borders between them."""
    return len(set(computed.materials_part(owner))) > 1


def answers_of(owner, state):
    """What the answers come to."""
    name = preset_of(state.source, state.use)
    tris = name == TRIANGLES
    names = overlay_names(owner)
    return Answers(
        preset=name,
        count=int(state.density) if tris else count_of(state.use),
        size=None if tris else STATE["size"],
        symmetry=state.symmetry,
        hard=state.hard and not tris,
        sharp=state.sharp and not tris,
        materials=state.materials and two_materials(owner) and not tris,
        detail=state.detail_size if state.smooth and not tris else 0.0,
        overlay=None if not names or tris else (curves.followed(owner) or names) if state.curves else [],
    )


def asking(owner):
    """Whether the questions are being asked about `owner`."""
    return owner is not None and STATE["open"] and STATE["owner"] == owner.session_uid


def current():
    """The object the questions are about, or None."""
    return object_of(STATE["owner"]) if STATE["open"] else None


def restart(owner):
    """New questions about `owner`: the first step, the answers of its
    Default preset."""
    if STATE["open"]:
        # Earlier questions that were given up: what its picker changed goes back.
        close()
    settings = owner.oc1_settings
    STATE.update(open=True, owner=owner.session_uid, step=0, size=None,
                 before=(settings.largest_quad, settings.density_type))
    state = bpy.context.window_manager.openclare_setup
    state.source, state.use, state.density, state.symmetry = "sculpt", "subdiv", "3000", "NONE"
    # Curves are followed where the mesh has some, materials where it has two.
    state.curves = bool(overlay_names(owner))
    state.materials = two_materials(owner)
    state.smooth, state.detail_size = False, 0.0
    preset_changed(state, None)


def close(restore=True):
    """The questions are over. Given up, what the Quad Picker changed is put back."""
    owner = current()
    if restore and owner is not None and STATE["before"] is not None:
        # The type first: a Largest of 0 by size is filled in.
        largest, kind = STATE["before"]
        owner.oc1_settings.density_type = kind
        owner.oc1_settings.largest_quad = largest

    STATE.update(open=False, owner=0, step=0, size=None, before=None)


def forget():
    """Another file: the questions were about an object of the one before.
    Nothing of this one is put back."""
    close(restore=False)


def picked(_owner, size):
    """A size picked on the object."""
    if STATE["open"]:
        STATE["size"] = size



# The questions in the panel ---------------------------------------------------


def chars_across():
    """How many characters of the text of the interface fit across the region drawn."""
    region = bpy.context.region
    scale = bpy.context.preferences.system.ui_scale
    return 40 if region is None else max(20, int(region.width / (7.0 * scale)) - 6)


def wrapped(layout, text, width=None, icon="NONE", dim=False):
    """`text` in as many lines as the width of the panel takes."""
    column = layout.column(align=True)
    column.scale_y = 0.85
    column.active = not dim
    for number, line in enumerate(textwrap.wrap(text, width or chars_across()) or [""]):
        column.label(text=line, icon=icon if number == 0 else "NONE")


def draw_steps(layout):
    """Where the questions are: the step under way, and the five of them."""
    row = layout.row(align=True)
    row.label(text=f"Step {STATE['step'] + 1} of {len(STEPS)}: {STEPS[STATE['step']]}")
    for number in range(len(STEPS)):
        dot = row.row(align=True)
        dot.ui_units_x = 0.9
        dot.label(text="", icon="RADIOBUT_ON" if number == STATE["step"] else "CHECKMARK" if number < STATE["step"]
                  else "RADIOBUT_OFF")


def draw_options(layout, state, prop, options, columns=1):
    """One button for each answer, its few words under it."""
    grid = layout.grid_flow(row_major=True, columns=columns, even_columns=True, even_rows=False, align=False)
    for identifier, label, sub in options:
        box = grid.box().column(align=True)
        row = box.row()
        row.scale_y = 1.3
        row.prop_enum(state, prop, identifier, text=label)
        wrapped(box, sub, dim=True)


def draw_shape(layout, owner, state, context):
    layout.label(text="What are you remeshing?")
    wrapped(layout, "The kind of shape picks how closely the quads follow its bends.", dim=True)
    draw_options(layout, state, "source", SOURCES)


def draw_use(layout, owner, state, context):
    layout.label(text="What is the new mesh for?")
    draw_options(layout, state, "use", USES, columns=2)
    name = preset_of(state.source, state.use)
    box = layout.box().column(align=True)
    box.label(text="Preset chosen from your two answers", icon="PRESET")
    box.label(text=name if name != TRIANGLES else "Triangles: Blender’s Decimate")
    wrapped(box, SAYS[name], dim=True)


def faces_text(owner):
    return f"{source_faces(owner.oc1_settings):,}"


def draw_size(layout, owner, state, context):
    name = preset_of(state.source, state.use)
    if name == TRIANGLES:
        layout.label(text="How many triangles?")
        wrapped(layout, "Decimate keeps a number of triangles, not a size.", dim=True)
        row = layout.row(align=True)
        for identifier, label in TRIANGLE_COUNTS:
            row.prop_enum(state, "density", identifier, text=f"{label}  {int(identifier):,}")
        count = int(state.density)
        faces = source_faces(owner.oc1_settings)
        ratio = f"{100.0 * count / faces:.2f} %" if faces else "0 %"
        layout.label(text=f"{count:,} triangles, {ratio} of the {faces:,} faces of {owner.name}")
        return
    layout.label(text="How big are the quads?")
    wrapped(layout, "Pick the size of the largest quads on the object itself, as an eyedropper picks a colour. "
            "Where the shape bends, the quads get smaller.", dim=True)
    depsgraph = context.evaluated_depsgraph_get()
    count = count_of(state.use)
    size = STATE["size"] or size_of_quads(owner, depsgraph, count)
    area = size_of_quads(owner, depsgraph, 1) ** 2
    row = layout.row(align=True)
    row.label(text="Largest")
    row.label(text=picker.length_text(context, size))
    layout.operator(OPENCLARE_OT_setup_go.bl_idname, text="Pick on the object", icon="EYEDROPPER").action = "PICK"
    box = layout.box().column(align=True)
    box.label(text=f"≈ {round(area / (size * size) / 10.0) * 10:,} quads of this size would cover {owner.name}.")
    values = values_of(name)
    if values["adaptive"]:
        box.label(text=f"Where it bends: {values['quads_per_turn']} quads per turn of a cylinder, down to "
                  f"{picker.length_text(context, size / 8.0)}, 12.5 % of the largest.")
    else:
        box.label(text="The bends do not shrink the quads: one size all over, as hard surfaces want.")
    wrapped(layout, "The picker draws the square on the object; drag to size it, Enter keeps it. A number of quads "
            "instead stays in the panel Density.", dim=True)
    box = layout.box().column(align=True)
    box.prop(state, "smooth")
    wrapped(box, "Pores, scratches, the steps of a voxel remesh: the quads are decided on the object without them. "
            "Adds the panel Forms.", dim=True)
    if state.smooth:
        box.prop(state, "detail_size")


def draw_guides(layout, owner, state, context):
    name = preset_of(state.source, state.use)
    tris = name == TRIANGLES
    layout.label(text="What should the quads follow?")
    layout.row().prop(state, "symmetry", expand=True)
    names = overlay_names(owner)
    rows = (
        ("hard", f"Hard edges sharper than {angle_of(name)}°",
         "Found by their angle, followed by the quads and kept crisp.", not tris),
        ("sharp", "Edges marked Sharp",
         "Mark Sharp or a Smooth by Angle modifier: followed whatever their angle.", not tris),
        ("materials", "Materials",
         "Borders between materials stay lines of edges." if two_materials(owner) else
         "The object has one material: no border to follow.", two_materials(owner) and not tris),
        ("curves", "Curves drawn on the mesh",
         "Followed by the quads: the curves of the Mesh Overlay of the mesh." if names else
         "The mesh has no Mesh Overlay yet: the first curve drawn with Draw on Mesh is followed.",
         bool(names) and not tris),
    )
    for prop, label, sub, offered in rows:
        box = layout.box().column(align=True)
        box.active = offered
        line = box.row()
        line.enabled = offered
        line.prop(state, prop, text=label)
        wrapped(box, sub, dim=True)


def project_summary(owner, state, context):
    answers = answers_of(owner, state)
    size = STATE["size"] or size_of_quads(owner, context.evaluated_depsgraph_get(), answers.count)
    text = answers.preset + " · "
    if answers.triangles:
        text += f"{answers.count:,} triangles"
    else:
        text += f"quads of {picker.length_text(context, size)}"
        text += " and smaller where it bends" if values_of(answers.preset)["adaptive"] else ""
    text += " · symmetry " + ("none" if answers.symmetry == "NONE" else answers.symmetry)
    if answers.detail > 0.0:
        text += f" · details under {picker.length_text(context, answers.detail)} smoothed out"
    followed = []
    if answers.hard:
        followed.append(f"hard edges {angle_of(answers.preset)}°")
    if answers.sharp:
        followed.append("edges marked Sharp")
    if answers.materials:
        followed.append("materials")
    if answers.overlay:
        followed.append("curves")
    return text + (" · follows " + ", ".join(followed) if followed else "")


def draw_pipeline_step(layout, owner, state, context):
    layout.label(text="Structure it, then compute")
    layout.separator()
    layout.label(text="Curves", icon="CURVE_BEZCURVE")
    wrapped(layout, CURVES_SAY, dim=True)
    layout.separator()
    layout.label(text="Result", icon="MODIFIER")
    wrapped(layout, MODELS_SAY, dim=True)
    box = layout.box().column(align=True)
    for name, does in MODELS:
        row = box.row()
        row.label(text=name, icon={"Source": "MESH_DATA", "Draft": "SHADING_WIRE", "Refined": "MOD_REMESH"}[name])
        wrapped(box, does, dim=True)
    layout.separator()
    layout.label(text="When it is right", icon="CHECKMARK")
    wrapped(layout, APPLY_SAY, dim=True)
    layout.separator()
    box = layout.box().column(align=True)
    box.label(text="Your project")
    wrapped(box, project_summary(owner, state, context))
    row = layout.row(align=True)
    row.scale_y = 1.4
    if not answers_of(owner, state).triangles:
        row.operator(OPENCLARE_OT_setup_go.bl_idname, text="Compute Draft").action = "DRAFT"
    row.operator(OPENCLARE_OT_setup_go.bl_idname, text="Compute Refined").action = "REFINED"


DRAWERS = (draw_shape, draw_use, draw_size, draw_guides, draw_pipeline_step)


def draw_wizard(layout, context):
    """The questions of the object shown, with Back and Next side by side."""
    owner = current()
    if owner is None:
        return
    state = context.window_manager.openclare_setup
    box = layout.box()
    head = box.row()
    head.label(text="Set Up Remesh Project", icon="OBJECT_DATA")
    head.operator(OPENCLARE_OT_setup_go.bl_idname, text="", icon="X", emboss=False).action = "CLOSE"
    draw_steps(box)
    box.separator()
    DRAWERS[STATE["step"]](box.column(), owner, state, context)
    box.separator()
    foot = box.row()
    foot.operator(OPENCLARE_OT_setup_go.bl_idname,
                  text="Skip", icon="FF").action = "SKIP"
    buttons = foot.row(align=True)
    if STATE["step"] > 0:
        buttons.operator(OPENCLARE_OT_setup_go.bl_idname, text="Back").action = "BACK"
    buttons.operator(OPENCLARE_OT_setup_go.bl_idname,
                     text="Enable Project" if STATE["step"] == LAST else "Next").action = "NEXT"


class OPENCLARE_OT_setup(bpy.types.Operator):
    """Set this object up for a remesh: a few questions pick the settings, and explain the pipeline"""

    bl_idname = "object.openclare_setup"
    bl_label = "Enable Remesh Project"
    bl_options = {"INTERNAL"}

    # The Default settings at once, or the questions.
    wizard: bpy.props.BoolProperty(default=True, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return object_to_remesh(context) is not None

    @classmethod
    def description(cls, context, properties):
        if properties.wizard:
            return "Ask a few questions that set the remesh up for this object, and explain the pipeline"
        return "Set the remesh up with the Default settings, no question asked"

    def execute(self, context):
        owner = object_to_remesh(context)
        if self.wizard:
            restart(owner)
        else:
            enable(owner, default_answers())
        return {"FINISHED"}


class OPENCLARE_OT_setup_go(bpy.types.Operator):
    """A step of the questions: Back, Next, pick the size on the object, enable with the answers given so far, or
    give up"""

    bl_idname = "object.openclare_setup_go"
    bl_label = "Set Up Remesh Project"
    bl_options = {"INTERNAL"}

    action: bpy.props.EnumProperty(
        items=[(name, name.title(), "") for name in ("BACK", "NEXT", "SKIP", "PICK", "CLOSE", "DRAFT", "REFINED")],
        options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, properties):
        if properties.action == "SKIP":
            return ("Enable with the Default settings, no question asked" if STATE["step"] == 0
                    else "Enable with the answers given so far, the rest from their preset")
        return cls.bl_description if hasattr(cls, "bl_description") else (cls.__doc__ or "").strip()

    def execute(self, context):
        owner = current()
        if owner is None:
            return {"CANCELLED"}
        state = context.window_manager.openclare_setup
        if self.action == "BACK":
            STATE["step"] = max(0, STATE["step"] - 1)
        elif self.action == "NEXT" and STATE["step"] < LAST:
            STATE["step"] += 1
        elif self.action == "PICK":
            bpy.ops.object.openclare_quad_size("INVOKE_DEFAULT")
        elif self.action == "CLOSE":
            close()
        elif self.action in ("DRAFT", "REFINED"):
            # Enabled with the answers, then the first run, as the panel's buttons make it.
            enable(owner, answers_of(owner, state))
            close(restore=False)
            bpy.ops.object.openclare_remesh("INVOKE_DEFAULT", draft=self.action == "DRAFT")
        else:
            enable(owner, default_answers() if self.action == "SKIP" and STATE["step"] == 0
                   else answers_of(owner, state))
            close(restore=False)
        return {"FINISHED"}


CLASSES = (OpenclareSetup, OPENCLARE_OT_setup, OPENCLARE_OT_setup_go)


def register():
    bpy.types.WindowManager.openclare_setup = bpy.props.PointerProperty(type=OpenclareSetup)
    picker.PICKED.append(picked)


def unregister():
    if picked in picker.PICKED:
        picker.PICKED.remove(picked)
    del bpy.types.WindowManager.openclare_setup
    close(restore=False)
