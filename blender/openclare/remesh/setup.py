"""Enable Remesh Project: the one button an object to remesh has, and the
dialog of five questions it opens, which sets the object up.

Shape, Use, Size, Guides, Pipeline. Each answer only picks settings the panel
has already (a preset of the shape, Ask For Sizes and its Largest, Symmetry,
what the quads follow): nothing reaches the engine that the panel could not
set. Beside the questions, a picture of the pipeline lights the stages that
the answers of the step tune. Skip enables with the answers given so far, the
rest from their preset; on the first step it enables the Default preset and
asks nothing.

Once enabled (`OpenclareSettings.project_enabled`) the panel of the object is
the usual one, filled.

A Blender dialog closes whenever one of its buttons is pressed that runs an
operator, so the steps are a dialog opened again at the next one, with the
answers kept in the window manager (`OpenclareSetup`); the Quad Picker, which
runs on the object, closes it too and opens it again, at the same step, when
it ends.
"""

import ast
import os
import textwrap

import bpy

from ..base.icons import ICONS
from ..base.objects import object_to_remesh
from . import curves, picker, settings as remesh_settings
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
# What a preset says, in the dialog. Triangles is no preset: the Default one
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
# What the picture beside the questions says, for each step.
PIPELINE_SAYS = (
    "The kind of shape tunes Field, how closely the edges follow its bends, and Mesh, how the quads sit on the "
    "surface.",
    "The use tunes Field, how many poles are kept, and how Quantize trades regularity for the shape.",
    "Prepare sizes the quads, from the largest down to where the shape bends. Quantize rounds the sides to whole "
    "quads.",
    "Prepare reads every line to hold. Layout must keep each one: where its map lets go, the piece is laid out "
    "again.",
    "Five stages, three loops. The progress over the 3D viewport shows them in the same order during a remesh.",
)
PIPELINE_SAYS_TRIANGLES = (
    None,
    "Triangles for printing come from Blender’s Decimate: this pipeline is not run.",
    "Decimate keeps this number of triangles.",
)
STAGES = (
    ("Prepare", "analysis, preprocessing, sizing, refinement", "Reads the triangles, the lines to hold and the "
     "sizes asked for.", "tris"),
    ("Field", "cross field, singularities", "Turns a field of quad directions over the surface and places the "
     "poles.", "poles"),
    ("Layout", "layout, parametrization", "Cuts the surface into rectangles and flattens each into a map.", "rects"),
    ("Quantize", "quantization", "Gives each side a whole number of quads, so the loops close.", "lengths"),
    ("Mesh", "meshing, relaxation, fitting, extraction", "Builds the quads, relaxes them, fits them on the shape.",
     "quads"),
)
LOOPS = (
    "Tries. A map that lets go of a held line, or folds over, sends its piece back to Prepare, on a work mesh of "
    "another size. If no try holds, the first is kept.",
    "Searches. Up to 21, several at once, to close the loops.",
    "Two passes. Draft runs it all once with the loops left as they come, to judge the settings in seconds. Remesh "
    "to Quads runs it again and closes the loops: the Refined model.",
)

# The dialog under way: whether it is open, the object it is about, its step,
# the size picked on the object (None while none was), and what the object
# had before it was picked on, to put back if the dialog is given up.
STATE = {"open": False, "owner": "", "step": 0, "size": None, "before": None, "picking": False}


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


def guides_of(name):
    """What the quads follow under the preset `name`: hard edges, edges marked
    Sharp. Triangles follow neither."""
    values = values_of(name)
    return (False, False) if name == TRIANGLES else (values["use_hard_edges"], values["use_marked_sharp"])


def angle_of(name):
    """The angle of the hard edges of the preset `name`, in degrees."""
    return round(values_of(name)["hard_edge_angle"] * 180.0 / 3.141592653589793)


class Answers:
    """What the five questions come to: the preset, and what is set beyond
    it. `size` is the Largest picked on the object, None for the size of
    `count` equal squares; `overlay` the name of the Mesh Overlay followed,
    None for the one the object follows (or none)."""

    def __init__(self, preset="Default", count=DEFAULT_COUNT, size=None, symmetry="NONE", hard=None, sharp=None,
                 materials=True, overlay=None):
        values = values_of(preset)
        self.preset, self.count, self.size, self.symmetry = preset, count, size, symmetry
        self.hard = values["use_hard_edges"] if hard is None else hard
        self.sharp = values["use_marked_sharp"] if sharp is None else sharp
        self.materials, self.overlay = materials, overlay

    @property
    def triangles(self):
        return self.preset == TRIANGLES


def enable(owner, answers):
    """Sets `owner` up as the answers say, with the settings of the panel, and
    marks it as a remesh project. Its mesh is not touched."""
    settings = owner.openclare
    for name, value in values_of(answers.preset).items():
        setattr(settings, name, value)
    settings.use_hard_edges, settings.use_marked_sharp = answers.hard, answers.sharp
    settings.export_materials = answers.materials
    settings.symmetry = answers.symmetry
    if answers.overlay is not None:
        settings.overlay = answers.overlay
    settings.quads = answers.count
    if answers.triangles:
        # Decimate keeps a number of triangles, not a size.
        settings.output, settings.triangles_for, settings.target = "TRIANGLES", "SHAPE", "COUNT"
    else:
        settings.output, settings.target = "QUADS", "SIZE"
        settings.smallest_share = 100.0 / remesh_settings.SIZE_RANGE
        settings.largest_quad = answers.size if answers.size else size_of_quads(
            owner, bpy.context.evaluated_depsgraph_get(), answers.count)
    settings.project_enabled = True


def default_answers():
    """What Skip on the first step enables: the Default preset, the Largest at
    the size of 3,000 equal squares, no question asked."""
    return Answers()


# The answers kept while the dialog is open ------------------------------------


def preset_changed(self, _context):
    """The guides start from the preset the shape and the use pick."""
    name = preset_of(self.source, self.use)
    self.hard, self.sharp = guides_of(name)
    self.materials = True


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
    curves: bpy.props.BoolProperty(name="Curves drawn on the mesh", default=True)
    materials: bpy.props.BoolProperty(name="Materials", default=True)


def overlay_names(owner):
    """The Mesh Overlays of the mesh of `owner`, by name."""
    listed = curves.overlays_of(owner)
    return [item.name for item in getattr(*listed)] if listed is not None else []


def answers_of(owner, state):
    """What the dialog's answers come to."""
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
        materials=state.materials,
        overlay=None if not names or tris else (owner.openclare.overlay or names[0]) if state.curves else "",
    )


def current():
    """The object of the dialog, or None."""
    return bpy.data.objects.get(STATE["owner"]) if STATE["open"] else None


def restart(owner):
    """A new dialog about `owner`: the first step, the answers of its
    Default preset."""
    if STATE["open"]:
        # An earlier dialog that was given up: what its picker changed goes back.
        close()
    settings = owner.openclare
    STATE.update(open=True, owner=owner.name, step=0, size=None, picking=False,
                 before=(settings.largest_quad, settings.target))
    state = bpy.context.window_manager.openclare_setup
    state.source, state.use, state.density, state.symmetry = "sculpt", "subdiv", "3000", "NONE"
    # Curves are followed where the mesh has some.
    state.curves = bool(overlay_names(owner))
    preset_changed(state, None)


def close(restore=True):
    """The dialog is over. Given up, what the Quad Picker changed is put back."""
    owner = current()
    if restore and owner is not None and STATE["before"] is not None and not owner.openclare.project_enabled:
        # The target first: a Largest of 0 under Sizes is filled in.
        largest, target = STATE["before"]
        owner.openclare.target = target
        owner.openclare.largest_quad = largest

    STATE.update(open=False, owner="", step=0, size=None, before=None, picking=False)


def reopen():
    """The dialog opened again, where it was, as soon as Blender can."""
    def run():
        windows = bpy.context.window_manager.windows
        if STATE["open"] and windows:
            with bpy.context.temp_override(window=windows[0]):
                bpy.ops.object.openclare_setup("INVOKE_DEFAULT", resume=True)
        return None

    bpy.app.timers.register(run, first_interval=0.0)


def picked(_owner, size):
    """A size picked on the object while the dialog is shut."""
    if STATE["open"]:
        STATE["size"] = size


def picker_ended(_context):
    """The Quad Picker the dialog started is over: the dialog is back."""
    if STATE["open"] and STATE["picking"]:
        STATE["picking"] = False
        reopen()


# The dialog -----------------------------------------------------------------


def wrapped(layout, text, width=64, icon="NONE", dim=False):
    """`text` in as many lines as the width of the dialog takes."""
    column = layout.column(align=True)
    column.scale_y = 0.85
    column.active = not dim
    for number, line in enumerate(textwrap.wrap(text, width) or [""]):
        column.label(text=line, icon=icon if number == 0 else "NONE")


def draw_steps(layout):
    """Where the dialog is: the five steps, the one under way marked."""
    row = layout.row(align=True)
    for number, name in enumerate(STEPS):
        mark = "CHECKMARK" if number < STATE["step"] else "RADIOBUT_ON" if number == STATE["step"] else "RADIOBUT_OFF"
        label = row.row(align=True)
        label.active = number <= STATE["step"]
        label.label(text=f"{number + 1}  {name}", icon=mark)


def draw_options(layout, state, prop, options, columns=1):
    """One button for each answer, its few words under it."""
    grid = layout.grid_flow(row_major=True, columns=columns, even_columns=True, even_rows=False, align=False)
    for identifier, label, sub in options:
        box = grid.box().column(align=True)
        row = box.row()
        row.scale_y = 1.3
        row.prop_enum(state, prop, identifier, text=label)
        wrapped(box, sub, width=44 if columns > 1 else 64, dim=True)


def preview_icon(step, triangles):
    """The picture of the pipeline for `step`: none lit for triangles."""
    return ICONS.get(f"pipeline_{5 if triangles else step + 1}")


def draw_pipeline(layout, step, triangles):
    layout.label(text="THE PIPELINE")
    picture = preview_icon(step, triangles)
    if picture is not None:
        layout.template_icon(icon_value=picture.icon_id, scale=10.0)
    said = PIPELINE_SAYS_TRIANGLES[step] if triangles and step < len(PIPELINE_SAYS_TRIANGLES) and \
        PIPELINE_SAYS_TRIANGLES[step] else PIPELINE_SAYS[step]
    wrapped(layout, said, width=36)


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
    return f"{source_faces(owner.openclare):,}"


def draw_size(layout, owner, state, context):
    name = preset_of(state.source, state.use)
    if name == TRIANGLES:
        layout.label(text="How many triangles?")
        wrapped(layout, "Decimate keeps a number of triangles, not a size.", dim=True)
        row = layout.row(align=True)
        for identifier, label in TRIANGLE_COUNTS:
            row.prop_enum(state, "density", identifier, text=f"{label}  {int(identifier):,}")
        count = int(state.density)
        faces = source_faces(owner.openclare)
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
    row.operator(OPENCLARE_OT_setup_pick.bl_idname, text="Pick on the object", icon="EYEDROPPER")
    box = layout.box().column(align=True)
    box.label(text=f"≈ {round(area / (size * size) / 10.0) * 10:,} quads of this size would cover {owner.name}.")
    turn = values_of(name)["quads_per_turn"]
    if turn:
        box.label(text=f"Where it bends: {turn} quads per turn of a cylinder, down to "
                  f"{picker.length_text(context, size / 8.0)}, 12.5 % of the largest.")
    else:
        box.label(text="The bends do not shrink the quads: one size all over, as hard surfaces want.")
    wrapped(layout, "The picker draws the square on the object; drag to size it, Enter keeps it. A number of quads "
            "instead stays in the panel, under Output.", dim=True)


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
        ("curves", "Curves drawn on the mesh",
         "Followed by the quads: the curves of the Mesh Overlay of the mesh." if names else
         "The mesh has no Mesh Overlay yet: the first curve drawn with Draw on Mesh is followed.",
         bool(names) and not tris),
        ("materials", "Materials",
         "Each quad gets the material under it; borders between materials stay lines of edges.", True),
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
        text += f"quads of {picker.length_text(context, size)} and smaller where it bends"
    text += " · symmetry " + ("none" if answers.symmetry == "NONE" else answers.symmetry)
    followed = []
    if answers.hard:
        followed.append(f"hard edges {angle_of(answers.preset)}°")
    if answers.sharp:
        followed.append("edges marked Sharp")
    if answers.overlay:
        followed.append("curves")
    return text + (" · follows " + ", ".join(followed) if followed else "")


def draw_pipeline_step(layout, owner, state, context):
    layout.label(text="How openclare remeshes")
    for name, words, does, out in STAGES:
        box = layout.box().column(align=True)
        box.label(text=f"{name}  →  {out}")
        wrapped(box, f"{words}: {does}", dim=True)
    for line in LOOPS:
        wrapped(layout, line, icon="FILE_REFRESH")
    box = layout.box().column(align=True)
    box.label(text="Your project")
    wrapped(box, project_summary(owner, state, context))


DRAWERS = (draw_shape, draw_use, draw_size, draw_guides, draw_pipeline_step)


class OPENCLARE_OT_setup(bpy.types.Operator):
    """Set this object up for a remesh: a few questions pick the settings, and explain the pipeline"""

    bl_idname = "object.openclare_setup"
    bl_label = "Enable Remesh Project"
    bl_options = {"INTERNAL"}

    # Opened again at the step it was left at, not from the start.
    resume: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def poll(cls, context):
        return object_to_remesh(context) is not None

    def invoke(self, context, event):
        owner = object_to_remesh(context)
        if not (self.resume and STATE["open"] and STATE["owner"] == owner.name):
            restart(owner)
        label = "Enable Project" if STATE["step"] == LAST else "Next"
        return context.window_manager.invoke_props_dialog(self, width=820, title="Set Up Remesh Project",
                                                          confirm_text=label)

    def draw(self, context):
        owner = current()
        if owner is None:
            return
        state = context.window_manager.openclare_setup
        layout = self.layout
        head = layout.row()
        head.label(text=owner.name, icon="OBJECT_DATA")
        draw_steps(head)
        layout.separator()
        split = layout.split(factor=0.72)
        DRAWERS[STATE["step"]](split.column(), owner, state, context)
        draw_pipeline(split.column(), STATE["step"], preset_of(state.source, state.use) == TRIANGLES)
        layout.separator()
        foot = layout.row()
        skip = foot.operator(OPENCLARE_OT_setup_go.bl_idname,
                             text="Skip: Default settings" if STATE["step"] == 0 else "Skip: enable with these answers")
        skip.action = "SKIP"
        if STATE["step"] > 0:
            foot.operator(OPENCLARE_OT_setup_go.bl_idname, text="Back").action = "BACK"

    def execute(self, context):
        owner = current()
        if owner is None:
            return {"CANCELLED"}
        if STATE["step"] < LAST:
            STATE["step"] += 1
            reopen()
            return {"FINISHED"}
        enable(owner, answers_of(owner, context.window_manager.openclare_setup))
        close()
        return {"FINISHED"}


class OPENCLARE_OT_setup_go(bpy.types.Operator):
    """Back, or enable with the answers given so far"""

    bl_idname = "object.openclare_setup_go"
    bl_label = "Set Up Remesh Project"
    bl_options = {"INTERNAL"}

    action: bpy.props.EnumProperty(items=[("BACK", "Back", ""), ("SKIP", "Skip", "")], options={"SKIP_SAVE"})

    def execute(self, context):
        owner = current()
        if owner is None:
            return {"CANCELLED"}
        if self.action == "BACK":
            STATE["step"] = max(0, STATE["step"] - 1)
            reopen()
        elif STATE["step"] == 0:
            enable(owner, default_answers())
            close(restore=False)
        else:
            enable(owner, answers_of(owner, context.window_manager.openclare_setup))
            close(restore=False)
        return {"FINISHED"}


class OPENCLARE_OT_setup_pick(bpy.types.Operator):
    """Pick the size of the largest quads on the object: the dialog shuts while the Quad Picker runs, then opens
    again at this step"""

    bl_idname = "object.openclare_setup_pick"
    bl_label = "Pick on the object"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        STATE["picking"] = True
        if bpy.ops.object.openclare_quad_size("INVOKE_DEFAULT") != {"RUNNING_MODAL"}:
            # The picker could not start (the object is hidden): the dialog stays.
            STATE["picking"] = False
            reopen()
        return {"FINISHED"}


CLASSES = (OpenclareSetup, OPENCLARE_OT_setup, OPENCLARE_OT_setup_go, OPENCLARE_OT_setup_pick)


def register():
    bpy.types.WindowManager.openclare_setup = bpy.props.PointerProperty(type=OpenclareSetup)
    picker.PICKED.append(picked)
    picker.ENDED.append(picker_ended)


def unregister():
    if picked in picker.PICKED:
        picker.PICKED.remove(picked)
    if picker_ended in picker.ENDED:
        picker.ENDED.remove(picker_ended)
    del bpy.types.WindowManager.openclare_setup
    close(restore=False)
