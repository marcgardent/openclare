"""The data of openclare 0.x in a file: said to be there, when the file is
opened and in the panels of the objects that have them, never read as this
version's, and never written to: they are still in the file once it is saved
(blender/openclare/base/old_data.py). The files of blender/saved/old were
saved by openclare 1.0.0-beta and 0.43.0.

Run with:
blender -b --factory-startup --python-exit-code 1 --python blender/test_old_data.py
"""

import pathlib
import shutil
import sys
import tempfile
from types import SimpleNamespace

import bpy

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import openclare  # noqa: E402
from openclare.base import keys, old_data  # noqa: E402
from openclare.mesh_overlay import anchor, panels as overlay_panels  # noqa: E402
from openclare.remesh import panels, setup, shown  # noqa: E402

openclare.register()
assert " ".join(old_data.LINES) == old_data.MESSAGE

SAID = []
anchor.say = lambda context, text, seconds=0.0: SAID.append(text)


def plain(value):
    """`value`, as the file keeps it, in Python values to compare."""
    if isinstance(value, bpy.types.ID):
        return f"{type(value).__name__} {value.name}"
    if hasattr(value, "keys"):
        return {key: plain(value[key]) for key in value.keys()}
    if hasattr(value, "to_list"):
        return value.to_list()
    if isinstance(value, (list, tuple)):
        return [plain(one) for one in value]
    return value


def old_data_of_file():
    """All the data of 0.x the open file has, and the models and modifiers
    that go with them."""
    found = {}
    for kind, names in (("objects", old_data.OBJECT_NAMES), ("meshes", old_data.MESH_NAMES),
                        ("scenes", old_data.SCENE_NAMES)):
        for block in getattr(bpy.data, kind):
            for name in names:
                value = old_data.kept(block, name)
                if value is not None:
                    found[f"{kind} {block.name} {name}"] = plain(value)
    for owner in bpy.data.objects:
        for modifier in owner.modifiers:
            if modifier.type == "NODES" and modifier.node_group is not None and not shown.ours(modifier.node_group):
                found[f"modifier {owner.name} {modifier.name}"] = modifier.node_group.name
    found["faces"] = sorted((mesh.name, len(mesh.polygons)) for mesh in bpy.data.meshes if mesh.users)
    return found


class Layout:
    """Stands for the layout of a panel: the texts of its labels."""

    def __init__(self, texts):
        self.__dict__["texts"] = texts

    def label(self, text="", **_):
        self.texts.append(text)

    def __getattr__(self, name):
        return lambda *args, **kwargs: Layout(self.texts)

    def __setattr__(self, name, value):
        pass


def said_by(panel):
    texts = []
    panel.draw(SimpleNamespace(layout=Layout(texts)), bpy.context)
    return texts


def nothing_read(owner):
    """Nothing of 0.x was taken for data of this version."""
    assert not owner.is_property_set(keys.SETTINGS) or not len(owner.oc1_settings.followed)
    assert not owner.oc1_settings.project_enabled and owner.oc1_draft is None and owner.oc1_forms is None
    assert not len(owner.data.oc1_overlays.items) and not len(owner.data.oc1_poles.items)
    assert shown.modifier_of(owner) is None and shown.models_held(owner) == ("Source",)


def check(path, folder):
    opened = pathlib.Path(folder) / path.name
    shutil.copyfile(path, opened)
    SAID.clear()
    bpy.ops.wm.open_mainfile(filepath=str(opened))
    assert old_data.found(), f"{path.name}: no data of 0.x found"
    # Blender's timers do not run here: the one that says it is called.
    assert bpy.app.timers.is_registered(openclare.bridge.say_old_data)
    bpy.app.timers.unregister(openclare.bridge.say_old_data)
    openclare.bridge.say_old_data()
    assert SAID == [old_data.MESSAGE], SAID
    before = old_data_of_file()
    names = {entry.split()[-1] for entry in before}
    expected = {"mesh_overlays", "openclare", "openclare_draft"} if "beta" in path.stem else {"openclare_loops"}
    assert expected <= names, (path.name, sorted(before))
    ball = bpy.data.objects["ball"]
    bpy.context.view_layer.objects.active = ball
    assert old_data.of_object(ball)
    for panel in (overlay_panels.OPENCLARE_PT_mesh_overlays, panels.OPENCLARE_PT_add):
        assert panel.poll(bpy.context)
        texts = said_by(panel)
        assert [text for text in texts if text in old_data.LINES] == list(old_data.LINES), (panel.__name__, texts)
    for _ in range(5):
        anchor.step(bpy.context)
        bpy.context.view_layer.update()
    nothing_read(ball)
    assert old_data_of_file() == before, f"{path.name}: the data of 0.x changed on opening"
    bpy.ops.wm.save_as_mainfile(filepath=str(opened))
    bpy.ops.wm.open_mainfile(filepath=str(opened))
    after = old_data_of_file()
    assert after == before, (path.name, {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)})
    print(f"OLD {path.stem}: said, not read, still there once saved ({len(before)} entries)")

    # A new work started on the same object stands beside the old data.
    ball = bpy.data.objects["ball"]
    bpy.context.view_layer.objects.active = ball
    setup.enable(ball, setup.default_answers())
    mesh = bpy.data.meshes.new("made")
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    shown.hold_model(ball, mesh, "Draft", True)
    assert shown.choice(ball) == "Draft" and shown.modifier_of(ball) is not None
    bpy.ops.object.openclare_remove()
    assert shown.modifier_of(ball) is None
    now = old_data_of_file()
    changed = {key for key in before if key != "faces" and before[key] != now.get(key)}
    assert not changed, f"{path.name}: a new project changed {changed}"
    print(f"OLD {path.stem}: a new project beside them leaves them as they are")


# A file with nothing of 0.x says nothing.
bpy.ops.wm.read_homefile(use_empty=False)
assert not old_data.found()
with tempfile.TemporaryDirectory() as folder:
    files = sorted((HERE / "saved" / "old").glob("*.blend"))
    assert files, "no old file"
    for file in files:
        check(file, folder)
openclare.unregister()
print("OLD DATA OK")
