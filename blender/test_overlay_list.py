"""The list of the Mesh Overlays in the Input panel: a row an overlay, its
checkbox ticked when the remesh of the object follows it, its name and its
number of curves; the row highlighted is the active overlay. Ticking is per
object, the mesh shared or not. No screen: the panel and its rows are drawn
in a layout that records them.

Run with blender -b --factory-startup --python-exit-code 1 --python blender/test_overlay_list.py"""

import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.remesh import curves, panels  # noqa: E402

openclare.register()
context = bpy.context


class Layout:
    """What is drawn, in order: (kind, what), and the lists asked for."""

    def __init__(self, drawn=None):
        self.drawn = [] if drawn is None else drawn

    def row(self, **_options):
        return Layout(self.drawn)

    column = row

    def label(self, text="", **_options):
        self.drawn.append(("label", text))

    def operator(self, _idname, icon="NONE", **_options):
        button = type("Button", (), {})()
        self.drawn.append(("button", (icon, button)))
        return button

    def template_list(self, list_type, _list_id, data, name, active_data, active_name, **options):
        self.drawn.append(("list", (list_type, data, name, active_data, active_name, options)))


def panel(obj):
    layout = Layout()
    panels.draw_overlays(layout, obj)
    return layout.drawn


def rows(obj):
    """Each row of the list, drawn for `obj`: (ticked, name, count, button)."""
    (list_type, data, name, *_), = [what for kind, what in panel(obj) if kind == "list"]
    out = []
    for overlay in getattr(data, name):
        layout = Layout()
        with context.temp_override(object=obj, active_object=obj):
            getattr(bpy.types, list_type).draw_item(None, bpy.context, layout, data, overlay, 0, data, "active")
        (_, (icon, button)), (_, said), (_, count) = layout.drawn
        out.append((icon == "CHECKBOX_HLT", said, count, button))
    return out


def press(obj, row):
    button = row[3]
    with context.temp_override(object=obj, active_object=obj):
        assert bpy.ops.object.openclare_follow_overlay(overlay=button.overlay, follow=button.follow) == {"FINISHED"}


for one in list(bpy.data.objects):
    bpy.data.objects.remove(one)
bpy.ops.mesh.primitive_cube_add()
cube = context.active_object
cube.oc1_settings.project_enabled = True

# No overlay: nothing.
assert panel(cube) == []

for name in ("Overlay", "Hard Edges"):
    assert bpy.ops.object.mesh_overlay_add() == {"FINISHED"}
    cube.data.oc1_overlays.items[-1].name = name
overlays = cube.data.oc1_overlays
overlays.items[1].items.add()

# One list, of the overlays of the mesh, its row highlighted the active one.
(list_type, data, name, active_data, active_name, options), = [what for kind, what in panel(cube) if kind == "list"]
assert list_type == "OPENCLARE_UL_followed_overlays"
assert data == overlays and name == "items" and active_data == overlays and active_name == "active"
assert options["rows"] == 2
overlays.active = 0
assert getattr(active_data, active_name) == 0
assert [(on, said, count) for on, said, count, _ in rows(cube)] == [(True, "Overlay", "0"), (True, "Hard Edges", "1")]

# Unticked, ticked again; the active overlay is not what is followed.
press(cube, rows(cube)[1])
assert curves.followed(cube) == ["Overlay"] and [row[0] for row in rows(cube)] == [True, False]
assert overlays.active == 0
press(cube, rows(cube)[1])
assert curves.followed(cube) == ["Overlay", "Hard Edges"]

# Two objects of one mesh, each following its own.
other = cube.copy()
context.collection.objects.link(other)
assert other.data == cube.data
press(cube, rows(cube)[0])
press(other, rows(other)[1])
assert [row[0] for row in rows(cube)] == [False, True]
assert [row[0] for row in rows(other)] == [True, False]
assert curves.followed(cube) == ["Hard Edges"] and curves.followed(other) == ["Overlay"]

# None ticked: said under the list; not on the object that follows one.
press(cube, rows(cube)[1])
assert ("label", "No curve followed: tick a Mesh Overlay") in panel(cube)
assert ("label", "No curve followed: tick a Mesh Overlay") not in panel(other)

print("OVERLAY LIST: a row an overlay, ticked per object, the active one highlighted")
