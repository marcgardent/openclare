"""The errors of the add-on's own code (`openclare.base.errors`): kept, printed
once, reported; without a window they go on to Blender as before.

    blender -b --factory-startup --python blender/test_errors.py

Exits with an error if anything is not as it should be.
"""

import contextlib
import io
import sys
import urllib.parse
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.base import errors  # noqa: E402

openclare.register()

# Without a window, an error goes on to Blender, as it did: a test fails on it.
assert errors.RAISE
calls = []


@errors.guarded
def draw_handler():
    calls.append(1)
    raise ZeroDivisionError("on purpose")


try:
    draw_handler()
    raise AssertionError("the error did not go on without a window")
except ZeroDivisionError:
    pass
assert len(errors.FAULTS) == 1
errors.FAULTS.clear()

# With one, it stops there: kept once, printed once, counted.
errors.RAISE = False
printed = io.StringIO()
with contextlib.redirect_stderr(printed):
    for _ in range(50):
        assert draw_handler() is None
assert len(calls) == 51
assert len(errors.FAULTS) == 1, errors.FAULTS
fault = errors.faults()[0]
assert fault.count == 50 and fault.kind == "ZeroDivisionError" and fault.where == "__main__.draw_handler", vars(fault)
assert printed.getvalue().count("Traceback") == 1, printed.getvalue()
assert "happened 10 times" in printed.getvalue()


# A timer's fallback is what it returns in place of its result.
@errors.guarded(fallback=0.5)
def timer():
    raise KeyError("missing")


with contextlib.redirect_stderr(io.StringIO()):
    assert timer() == 0.5
assert len(errors.FAULTS) == 2

# The report: where, the versions, the traceback, without the home folder.
text = errors.report(fault)
assert text.startswith("Error in __main__.draw_handler: ZeroDivisionError: on purpose"), text
assert f"Blender: {bpy.app.version_string}" in text and "openclare: " in text and "engine: " in text, text
assert "Traceback" in text and 'raise ZeroDivisionError("on purpose")' in text, text
home = str(Path.home())
assert home not in text, text

# The new issue on GitHub: title and body filled in, short enough for a URL.
url = errors.issue_url(fault)
assert url.startswith("https://github.com/marcgardent/openclare/issues/new?"), url
query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
assert query["title"] == ["Error in __main__.draw_handler: ZeroDivisionError: on purpose"], query
assert "Traceback" in query["body"][0] and "What I was doing" in query["body"][0]
fault.trace = "Traceback (most recent call last):\n" + "".join(
    f'  File "module.py", line {n}, in function_{n}\n    call_{n}()\n' for n in range(1000)) + "ValueError: deep\n"
url = errors.issue_url(fault)
assert len(url) <= errors.URL_LENGTH, len(url)
body = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["body"][0]
assert "(...)" in body and "ValueError: deep" in body and "Blender:" in body, body[:400]


# The classes Blender registers: their methods are wrapped with the
# arguments Blender checks, and an operator reports the error.
class OPENCLARE_OT_test_fails(bpy.types.Operator):
    bl_idname = "openclare.test_fails"
    bl_label = "Fails"

    @classmethod
    def poll(cls, context):
        return True

    def execute(self, context):
        raise ValueError("operator on purpose")


errors.guard_class(OPENCLARE_OT_test_fails)
assert OPENCLARE_OT_test_fails.execute.openclare_guarded
bpy.utils.register_class(OPENCLARE_OT_test_fails)
with contextlib.redirect_stderr(io.StringIO()):
    try:
        bpy.ops.openclare.test_fails()
        raise AssertionError("the operator's error was not reported")
    except RuntimeError as error:
        # The report of an error is an exception for a script.
        assert "operator on purpose" in str(error), error
assert any(f.where == "__main__.OPENCLARE_OT_test_fails.execute" for f in errors.faults()), errors.faults()
bpy.utils.unregister_class(OPENCLARE_OT_test_fails)

# Every class of the add-on had its methods wrapped before it was registered.
for cls in (openclare.remesh.panels.OPENCLARE_PT_panel, openclare.remesh.operators.OPENCLARE_OT_remesh,
            openclare.mesh_overlay.draw.OPENCLARE_OT_draw_loop, openclare.mesh_overlay.panels.OPENCLARE_UL_loops):
    for name in ("execute", "invoke", "modal", "draw", "draw_item"):
        method = getattr(cls, name, None)
        if method is not None and name in errors.WRAPPERS:
            assert getattr(method, "openclare_guarded", False), (cls, name)
assert getattr(openclare.remesh.panels.OPENCLARE_PT_panel.poll, "openclare_guarded", False)

# The buttons: the report in the clipboard, the issue, dismissed.
assert bpy.ops.openclare.error_copy(index=0) == {"FINISHED"}
assert bpy.ops.openclare.error_copy(index=99) == {"CANCELLED"}
assert bpy.ops.openclare.error_dismiss() == {"FINISHED"}
assert not errors.FAULTS

# Kept no more than KEPT, the oldest going.
with contextlib.redirect_stderr(io.StringIO()):
    for n in range(errors.KEPT + 5):
        errors.record(f"place {n}", RuntimeError(str(n)))
assert len(errors.FAULTS) == errors.KEPT
assert errors.faults()[-1].where == "place 5"

errors.RAISE = True
openclare.unregister()
openclare.register()
openclare.unregister()
print("ERRORS OK")
