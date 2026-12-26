"""The promise of 1.x: a file saved with any 1.x version is read by every later
one, with nothing of openclare's lost in it.

blender/saved holds a file per version that changed what is kept, saved by
that version itself, and beside each a list of what it held (.json): the
settings of the object, its overlays with their curves, pins and marks, its
poles, its painted density, the models of its remesh, its T-mesh, the
checkboxes of the scene. The first is of 1.0.0-beta.12, the first with the
settings of the panel Density; blender/saved/old holds files of
before, which are not read (blender/test_old_data.py).

Each file is opened here, and must still hold
all of it; then saved and opened again. The files of 0.x are those whose
curves were kept elsewhere: 0.21.0, curve objects; 0.43.0, a property of the
mesh that is no longer registered.

A value that a new version keeps under another name, or in another way, is
moved when the file is opened, and `MOVED` says here where it went. The files
are never written again: a version that keeps something new adds its own.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_saved_files.py
and to add the file of the version in the sources, which must not be there:
HOME=/tmp blender -b --factory-startup --python-exit-code 1 --python blender/test_saved_files.py -- --write
"""

import json
import math
import pathlib
import shutil
import sys
import tempfile

import bpy
import numpy

HERE = pathlib.Path(__file__).resolve().parent
SAVED = HERE / "saved"
sys.path.insert(0, str(HERE))
import openclare  # noqa: E402
from openclare.base import engine  # noqa: E402
from openclare.mesh_overlay import loops  # noqa: E402
from openclare.remesh import shown, tmesh  # noqa: E402

openclare.register()

# Where a value listed beside a file went since, by its path there: its path
# now. Nothing was moved since 1.0.0-beta.12.
MOVED = {}
# Values not kept as they are: the mesh a curve is anchored on, read again by
# a timer, and the settings read and written through another.
NOT_KEPT = {"anchored", "quads_ratio", "smallest_quad"}


def value_of(value):
    """`value` as JSON keeps it."""
    if isinstance(value, bpy.types.ID):
        return value.name
    if isinstance(value, float):
        return round(value, 5)
    if hasattr(value, "__len__") and not isinstance(value, str):
        return [value_of(one) for one in value]
    return value


def told(struct, path, into):
    """Every value of the property group `struct` that is not the default one,
    by its path, into the dictionary `into`; of a collection, its length and
    its first and last items."""
    for prop in struct.bl_rna.properties:
        name = prop.identifier
        if name in NOT_KEPT or name == "rna_type":
            continue
        if prop.type == "COLLECTION":
            items = getattr(struct, name)
            into[f"{path}.{name}"] = len(items)
            for index in sorted({0, len(items) - 1} if len(items) else ()):
                told(items[index], f"{path}.{name}[{index}]", into)
        elif struct.is_property_set(name):
            into[f"{path}.{name}"] = value_of(getattr(struct, name))


def held():
    """What the file open now keeps of openclare's, on its object `ball`."""
    ball, found = bpy.data.objects["ball"], {}
    told(ball.oc1_settings, "settings", found)
    told(ball.data.oc1_overlays, "overlays", found)
    told(ball.data.oc1_poles, "poles", found)
    told(bpy.context.scene.oc1_inspect, "inspect", found)
    for name in shown.HELD:
        holder = shown.holder(ball, name)
        if holder is not None:
            found[f"model.{name}"] = len(holder.data.polygons)
    if shown.modifier_of(ball) is not None:
        found["model shown"] = shown.choice(ball)
        seen = ball.evaluated_get(bpy.context.evaluated_depsgraph_get())
        found["faces shown"] = len(seen.data.polygons)
    shapes = tmesh.shapes_of(ball)
    if shapes is not None:
        found["T-mesh"] = [[how, len(shape.positions)] for how, shape in shapes]
    found["density groups"] = [group.name for group in ball.vertex_groups]
    return found


def ring(height, count=60):
    radius = math.sqrt(1.0 - height * height)
    return [(radius * math.cos(a), radius * math.sin(a), height) for a in (2 * math.pi * k / count for k in range(count))]


def other_value(prop):
    """A value of `prop` that is not its default one; None for none."""
    if prop.type == "BOOLEAN":
        return [not one for one in prop.default_array] if prop.is_array else not prop.default
    if prop.type == "ENUM":
        return next(item.identifier for item in prop.enum_items if item.identifier != prop.default)
    if prop.type == "INT":
        return prop.default + 1 if prop.default < prop.hard_max else prop.default - 1
    if prop.type == "FLOAT":
        return 0.5 * (prop.default + min(prop.soft_max, prop.default + 1.0)) if prop.default < prop.soft_max else 0.5 * prop.default
    return None


def write(version):
    """The file of this version, with a value of its own in every setting, and
    the list of what it holds."""
    path = SAVED / f"{version}.blend"
    assert not path.exists(), f"{path.name} is there already: the file of a version is never written again"
    for one in list(bpy.data.objects):
        bpy.data.objects.remove(one)
    # A scene of its own: that of Blender names the folder of its brushes.
    before, bpy.context.window.scene = bpy.context.scene, bpy.data.scenes.new("Saved")
    bpy.data.scenes.remove(before)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3)
    ball = bpy.context.active_object
    ball.name = "ball"
    for height, marks in ((0.0, (True, False)), (0.4, (False, True))):
        loop = loops.add(ball.data, ring(height), True, marks)
        loops.made_curve(bpy.context, ball, loop, ring(height), True, 0.02)
    first, second = loops.layer(ball.data).items
    # Two control points pinned together, each naming the other.
    for one, other in ((first, second), (second, first)):
        one.controls[0].pin_kind, one.controls[0].pin_target = 2, other.controls[0].id
    second.use, second.locked, second.hide, second.mirror = False, False, True, (False, True, False)
    loops.add_layer(ball.data, "Details")
    loops.add(ball.data, ring(-0.4)[:20], False, (False, False), name="An open one")
    other = loops.layer(ball.data)
    other.mirror, other.mirror_follow, other.mirror_side, other.show = "Y", False, "NEGATIVE", False
    pole = ball.data.oc1_poles.items.add()
    pole.position, pole.valence, pole.touched = (0.0, 0.0, 1.0), 5, True
    ball.vertex_groups.new(name="painted").add(range(20), 0.7, "REPLACE")
    # What makes a mesh to hold, not the settings, which are changed after.
    ball.oc1_settings.quads = 300
    for name in ("Forms", "Draft"):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6 if name == "Draft" else 8)
        made = bpy.context.active_object
        mesh = made.data
        bpy.data.objects.remove(made)
        shown.hold_model(ball, mesh, name, True)
    corners = numpy.array(ring(0.0, 8), numpy.float32)
    tmesh.keep(ball, [("lines", engine.Shape("layout", 0, corners, None, numpy.array([8], numpy.uint32), None, (1.0, 1.0, 1.0)))])
    for group in (ball.oc1_settings, bpy.context.scene.oc1_inspect):
        for prop in group.bl_rna.properties:
            # Not those read or written through another, nor the size of the
            # details, which makes the forms again.
            if prop.identifier in {"smallest_quad", "quads_ratio", "detail_size"}:
                continue
            value = other_value(prop)
            if value is not None:
                setattr(group, prop.identifier, value)
    ball.oc1_settings.density_group, ball.oc1_settings.density_mode = "painted", "MANUAL"
    SAVED.mkdir(exist_ok=True)
    # Blender writes in a file the folder it was saved in and that of the user
    # (hence HOME=/tmp): saved elsewhere, then copied.
    with tempfile.TemporaryDirectory() as folder:
        made = pathlib.Path(folder) / path.name
        bpy.ops.wm.save_as_mainfile(filepath=str(made), compress=False)
        assert b"/home/" not in made.read_bytes(), "the file names a home folder: run it with HOME=/tmp"
        bpy.ops.wm.save_as_mainfile(filepath=str(made), compress=True)
        shutil.copyfile(made, path)
        path.with_suffix(".json").write_text(json.dumps(held(), indent=1, sort_keys=True) + "\n")
    print(f"written: {path.name}, {path.stat().st_size} bytes, {len(held())} values")


def check(path):
    """The file `path` opened, and what was listed when it was made found in
    it; then the same once it is saved by this version and opened again."""
    listed = json.loads(path.with_suffix(".json").read_text())
    with tempfile.TemporaryDirectory() as folder:
        again = pathlib.Path(folder) / path.name
        for opened in (path, again):
            bpy.ops.wm.open_mainfile(filepath=str(opened))
            found = held()
            lost = {name: (value, found.get(MOVED.get(name, name))) for name, value in listed.items()
                    if found.get(MOVED.get(name, name)) != value}
            assert not lost, f"{path.name}, {'as saved' if opened == path else 'saved again'}: (listed, found) {lost}"
            if opened == path:
                bpy.ops.wm.save_as_mainfile(filepath=str(again))
    print(f"SAVED BY {path.stem}: {len(listed)} values found, and again once saved")


if "--write" in sys.argv:
    write(openclare.base.engine.version())
else:
    files = sorted(SAVED.glob("*.blend"))
    assert files, "no saved file"
    for file in files:
        check(file)
