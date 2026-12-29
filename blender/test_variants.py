"""What an add-on that includes this one hangs on a remesh (`remesh.extend`,
`Variant`): a type of its own, what it asks of the engine, what it does to the
models in the modifier that shows them, and what it says in the panels; the
models stay in the object. Removed, nothing of it is left.

Run with (no screen needed):
blender -b --factory-startup --python-exit-code 1 --python blender/test_variants.py"""

import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import extend, job, request, settings, shown  # noqa: E402
from openclare.remesh.operators import OPENCLARE_OT_remesh  # noqa: E402

openclare.register()
context = bpy.context


class Double(extend.Variant):
    """The models twice as large, by a factor its input says; faces of one
    size and no draft for its own type."""

    models = ("Draft", "Refined")
    inputs = {"Factor": ("NodeSocketFloat", "How many times larger")}

    def __init__(self):
        self.seen = []

    def own(self, settings):
        return settings.density_type == "DOUBLE"

    def engine_settings(self, settings, asked):
        asked["alignment"] = 0.0

    def one_size(self, settings):
        return self.own(settings)

    def no_draft(self, settings):
        return self.own(settings)

    def kind(self, settings):
        return ".double" if self.own(settings) else None

    def made(self, original, given, mesh, report):
        report["doubled"] = "yes"
        self.seen.append("made")

    def placed(self, context, original, remeshed, in_place):
        self.seen.append(("placed", in_place))

    def nodes(self, tree, geometry, given, at, model):
        scale = tree.nodes.new("GeometryNodeTransform")
        combine = tree.nodes.new("ShaderNodeCombineXYZ")
        for axis in range(3):
            tree.links.new(given.outputs["Factor"], combine.inputs[axis])
        tree.links.new(geometry, scale.inputs["Geometry"])
        tree.links.new(combine.outputs[0], scale.inputs["Scale"])
        return scale.outputs["Geometry"]

    def values(self, owner):
        return {"Factor": 2.0}


class Clicked(job.Background, openclare.remesh.remeshing.Remeshing):
    """The operator, clicked, without its window (`test_refined_keeps_draft.py`)."""

    drafts = clicked = True

    def __init__(self):
        self.draft, self.draft_object, self.curves = False, None, []

    def report(self, kind, message):
        pass


def click(owner):
    operator = Clicked()
    operator.original = owner
    first = operator.draft_comes_first(owner)
    given, release = operator.begin(context, owner, copy=True)
    release()
    run = job.Run(given, draft=first)
    run.thread.start()
    run.thread.join()
    assert run.error is None, run.error
    if first:
        operator.show_draft(context, run)
    made = operator.finish(context, owner, run.made, run.given)
    assert OPENCLARE_OT_remesh.done(operator, context, made) == {"FINISHED"}


def radius(owner):
    evaluated = owner.evaluated_get(context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    found = max(vertex.co.length for vertex in mesh.vertices)
    evaluated.to_mesh_clear()
    return found


bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
ball = context.active_object
own = ball.oc1_settings
own.project_enabled, own.quads = True, 300
plain_types = own.bl_rna.properties["density_type"].enum_items.keys()

settings.add_type("DOUBLE", "Double", "For the test", 7, "QUADS", False)
variant = Double()
extend.vary(variant)
assert "DOUBLE" in own.bl_rna.properties["density_type"].enum_items.keys()
own.density_type = "DOUBLE"
assert settings.type_of(own) == "DOUBLE" and not settings.adapts(own) and not settings.draft_first(own)
evaluated = shown.evaluated(ball, context.evaluated_depsgraph_get())
assert request.engine_settings_of(ball, evaluated, evaluated.data)[0]["alignment"] == 0.0

click(ball)
# The models went into the object, no draft, and are seen twice as large.
assert context.active_object == ball and shown.holder(ball, "Draft") is None
assert variant.seen == ["made", ("placed", True)], variant.seen
assert ball["oc1_report"]["doubled"] == "yes"
assert 1.9 < radius(ball) < 2.1, radius(ball)
assert shown.socket(shown.modifier_of(ball), "Factor").value == 2.0

# Removed: no type of its own left, and an object that had it is quads.
extend.unvary(variant)
settings.remove_type("DOUBLE")
assert own.bl_rna.properties["density_type"].enum_items.keys() == plain_types
assert settings.type_of(own) == "QUAD_POLYCOUNT"
own.density_type = "QUAD_POLYCOUNT"
click(ball)
assert 0.9 < radius(ball) < 1.1, radius(ball)
assert shown.socket(shown.modifier_of(ball), "Factor") is None
print("variants: a type, a setting of the engine and the models of an add-on, then none of it")
