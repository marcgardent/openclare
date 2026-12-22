"""Every tool of the Draw on Mesh column, its toolbar button and the Poles
tool have a short tooltip: one sentence, no story, that the column draws in
at most three lines.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup --python-exit-code 1 --python blender/test_tooltips.py"""

import os
import pathlib
import sys

import blf
import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import column, tool_state  # noqa: E402
from openclare.remesh import poles  # noqa: E402

openclare.register()

MAX_CHARS = 90
bad = []
for idname, cls in column.MODE_CLASSES.items():
    text = cls.bl_description
    if len(text) > MAX_CHARS:
        bad.append(f"{idname}: {len(text)} characters, over {MAX_CHARS}")
    if ". " in text:
        bad.append(f"{idname}: more than one sentence: {text!r}")
    if "(" in text and not text.rstrip().endswith(")"):
        bad.append(f"{idname}: a bracket in the middle: {text!r}")
    if len(column.wrapped(0, text, 14.0 * 20 * 0.6)) > 3:
        bad.append(f"{idname}: drawn over more than three lines")
button = column.OPENCLARE_TL_loops.bl_description
if len(button) > MAX_CHARS + 30:
    bad.append(f"toolbar button: {len(button)} characters")
# Its level said first, as in every text of a Beta feature.
text = poles.OPENCLARE_TL_poles.bl_description.removeprefix("Beta. ")
if len(text) > MAX_CHARS:
    bad.append(f"Poles: {len(text)} characters, over {MAX_CHARS}")
if ". " in text:
    bad.append(f"Poles: more than one sentence: {text!r}")
assert not bad, "\n".join(bad)
for mode in tool_state.MODES.values():
    assert column.MODE_CLASSES[mode].bl_description.strip(), mode
print(f"TOOLTIPS OK: {len(column.MODE_CLASSES)} tools, the longest {max(len(c.bl_description) for c in column.MODE_CLASSES.values())} characters")
sys.stdout.flush()
os._exit(0)
