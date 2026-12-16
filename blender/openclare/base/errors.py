"""The errors of the add-on's own code, caught where Blender calls it: the
operators, the panels, the draw handlers of the viewport, the timers and the
handlers of the application.

Uncaught, an error in a draw handler is printed again at every redraw, and
one in a timer stops it for good, with nothing said in the interface. Caught
here, each different error is printed once in the console, with its
traceback, and kept: a button in the header of the 3D Viewport (and a box at
the top of the openclare panel) says it happened, and its popup copies a
report of it, versions included, to the clipboard, or opens a new issue on
GitHub with that report filled in.

Without a window (`blender -b`, the tests), an error goes on as it did:
there is no one to see a warning, and a test must fail on it.
"""

import functools
import importlib
import os
import pkgutil
import platform
import sys
import time
import tomllib
import traceback
import urllib.parse

import bpy

from . import engine

ISSUES = "https://github.com/marcgardent/openclare/issues/new"
# The errors kept, for the popup: the oldest go past this.
KEPT = 20
# A new issue is opened by a URL: GitHub refuses those much longer.
URL_LENGTH = 7000
# The console says again how many times an error happened at these counts.
RECOUNTED = {10, 100, 1000, 10000}

# Whether an error goes on to Blender after it is kept: without a window,
# where no warning can be seen, or when OPENCLARE_RAISE_ERRORS=1 asks for it
# (a test sets it as it needs).
RAISE = bpy.app.background or os.environ.get("OPENCLARE_RAISE_ERRORS") == "1"


class Fault:
    """One error, as it happened first, and how many times since."""

    def __init__(self, where, error):
        self.where = where
        self.kind = type(error).__name__
        self.message = str(error)
        self.trace = "".join(traceback.format_exception(type(error), error, own_frames(error)))
        self.count = 0
        self.first = self.last = time.time()

    def summary(self):
        return f"{self.kind}: {self.message}" if self.message else self.kind


def own_frames(error):
    """The traceback of `error` from the frame that called the add-on: the
    frames of this module, which caught it, left out."""
    frames = error.__traceback__
    while frames is not None and frames.tb_frame.f_code.co_filename == __file__ and frames.tb_next is not None:
        frames = frames.tb_next
    return frames


# Each different error, by `key`, oldest first.
FAULTS = {}


def key(where, error):
    """What tells one error from another: where it was caught, its type, and
    the line it was raised from; not its message, which may change with the
    numbers in it."""
    frames = traceback.extract_tb(error.__traceback__)
    last = frames[-1] if frames else None
    return (where, type(error).__name__, last.filename if last else "", last.lineno if last else 0)


def record(where, error):
    """Keeps `error`, caught in `where`: printed in the console the first
    time, counted the other times. Returns its `Fault`."""
    found = key(where, error)
    fault = FAULTS.get(found)
    if fault is None:
        while len(FAULTS) >= KEPT:
            FAULTS.pop(next(iter(FAULTS)))
        fault = FAULTS[found] = Fault(where, error)
        print(f"openclare: an error in {where}, printed once (the 3D Viewport's header has a button to report it):",
              file=sys.stderr)
        print(fault.trace, end="", file=sys.stderr)
        redraw_soon()
    fault.count += 1
    fault.last = time.time()
    if fault.count in RECOUNTED:
        print(f"openclare: the error in {where} ({fault.summary()}) happened {fault.count} times", file=sys.stderr)
    return fault


def call(function, where, args, fallback, operator=None, cleanup=None):
    """`function(*args)`; if it raises, the error is kept, the operator
    `operator` reports it and `cleanup` is called, and `fallback` is
    returned."""
    try:
        return function(*args)
    except Exception as error:
        fault = record(where, error)
        if RAISE:
            raise
        if operator is not None:
            try:
                operator.report({"ERROR"}, f"openclare: {fault.summary()} (see the button in the 3D Viewport's header)")
            except Exception:  # noqa: BLE001 - the error is kept already
                pass
        if cleanup is not None:
            try:
                cleanup()
            except Exception as again:  # noqa: BLE001
                record(f"{where} (ending it)", again)
        return fallback


def place(function):
    module = function.__module__.rsplit(".", 1)[-1]
    return f"{module}.{function.__qualname__}"


def guarded(function=None, *, fallback=None):
    """The decorator of a draw handler, a timer or a handler of the
    application: an error in it is kept, and `fallback` returned in place of
    its result (None: a timer stops, as it would have). Not for the methods
    Blender calls on a class it registers (`draw`, `execute`...): it checks
    their arguments; `guard_package` takes those."""
    if function is None:
        return lambda function: guarded(function, fallback=fallback)
    where = place(function)

    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        return call(lambda: function(*args, **kwargs), where, (), fallback)

    wrapper.openclare_guarded = True
    return wrapper


# The methods Blender calls on the classes it registers, by name: each
# wrapper takes the arguments Blender checks it has.
def _execute(original, where):
    def execute(self, context):
        return call(original, where, (self, context), {"CANCELLED"}, operator=self)
    return execute


def _invoke(original, where):
    def invoke(self, context, event):
        return call(original, where, (self, context, event), {"CANCELLED"}, operator=self)
    return invoke


def _modal(original, where):
    def modal(self, context, event):
        def cleanup():
            # What the operator does when it is ended: its draw handlers go.
            end = getattr(self, "cancel", None) or getattr(self, "stop", None)
            if end is not None:
                end(context)
        return call(original, where, (self, context, event), {"CANCELLED"}, operator=self, cleanup=cleanup)
    return modal


def _draw(original, where):
    def draw(self, context):
        return call(original, where, (self, context), None)
    return draw


def _draw_header(original, where):
    def draw_header(self, context):
        return call(original, where, (self, context), None)
    return draw_header


def _draw_header_preset(original, where):
    def draw_header_preset(self, context):
        return call(original, where, (self, context), None)
    return draw_header_preset


def _draw_item(original, where):
    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index=0, flt_flag=0):
        return call(original, where, (self, context, layout, data, item, icon, active_data, active_property, index,
                                      flt_flag), None)
    return draw_item


def _poll(original, where):
    def poll(cls, context):
        return call(original, where, (cls, context), False)
    return poll


WRAPPERS = {
    "execute": _execute,
    "invoke": _invoke,
    "modal": _modal,
    "draw": _draw,
    "draw_header": _draw_header,
    "draw_header_preset": _draw_header_preset,
    "draw_item": _draw_item,
    "poll": _poll,
}
GUARDED_TYPES = (bpy.types.Operator, bpy.types.Panel, bpy.types.Menu, bpy.types.Header, bpy.types.UIList,
                 bpy.types.AddonPreferences)


def guard_class(cls):
    """Wraps the methods of `cls` that Blender calls (see `WRAPPERS`); before
    it is registered. A method wrapped already, here or by `guarded`, is left
    as it is."""
    for name, wrap in WRAPPERS.items():
        found = cls.__dict__.get(name)
        inherited = found is None
        if inherited:
            # A method of a base class that is not registered (a mixin).
            found = next((base.__dict__[name] for base in cls.__mro__[1:] if name in base.__dict__), None)
        if found is None:
            continue
        is_classmethod = isinstance(found, classmethod)
        function = found.__func__ if is_classmethod else found
        if not callable(function) or getattr(function, "openclare_guarded", False):
            continue
        if (getattr(function, "__module__", None) or "").startswith("bpy"):
            continue  # one of Blender's own (bpy_types)
        wrapper = wrap(function, f"{place(cls)}.{name}" if inherited else place(function))
        wrapper.openclare_guarded = True
        wrapper.__doc__ = function.__doc__
        setattr(cls, name, classmethod(wrapper) if is_classmethod else wrapper)


def guard_package(package):
    """Wraps the classes of every module of `package` and of the packages in
    it (`guard_class`)."""
    folder = os.path.dirname(sys.modules[package].__file__)
    modules = [sys.modules[package]] + [importlib.import_module(found.name)
                                        for found in pkgutil.walk_packages([folder], prefix=f"{package}.")]
    for module in modules:
        for value in list(vars(module).values()):
            if (isinstance(value, type) and issubclass(value, GUARDED_TYPES)
                    and value.__module__ == module.__name__):
                guard_class(value)


def redraw_soon():
    """The header and the panel are drawn again, to show the warning: not
    from the draw handler that failed, a moment after."""
    if not bpy.app.background and not bpy.app.timers.is_registered(redraw):
        bpy.app.timers.register(redraw, first_interval=0.0)


def redraw():
    window_manager = getattr(bpy.context, "window_manager", None)
    for window in window_manager.windows if window_manager is not None else ():
        for area in window.screen.areas:
            if area.type in {"VIEW_3D", "PROPERTIES"}:
                area.tag_redraw()
    return None


def versions():
    """The versions a report gives: the add-on's, the engine's, Blender's,
    the system's."""
    addon = "unknown"
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "blender_manifest.toml"), "rb") as manifest:
            addon = tomllib.load(manifest).get("version", addon)
    except Exception:  # noqa: BLE001
        pass
    try:
        engine_version = engine.version()
    except Exception as error:  # noqa: BLE001
        engine_version = f"not loaded ({type(error).__name__})"
    build = bpy.app.build_hash
    build = build.decode(errors="replace") if isinstance(build, bytes) else str(build)
    return [
        f"openclare: {addon}",
        f"engine: {engine_version}",
        f"Blender: {bpy.app.version_string} ({build})",
        f"system: {platform.platform()}",
        f"Python: {platform.python_version()}",
    ]


def private(text):
    """`text` without the name of the user's home folder."""
    home = os.path.expanduser("~")
    return text.replace(home, "~") if home and home != "~" else text


def stamp(seconds):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(seconds))


def report(fault):
    """The report of `fault`: where, how often, the versions, the traceback."""
    lines = [
        f"Error in {fault.where}: {fault.summary()}",
        f"Happened {fault.count} time{'s' if fault.count != 1 else ''}, first {stamp(fault.first)}, "
        f"last {stamp(fault.last)}",
        "",
        *versions(),
        "",
        fault.trace.rstrip(),
    ]
    return private("\n".join(lines))


def issue_url(fault):
    """The URL of a new issue on GitHub, its title and body filled in with
    the report of `fault`; the traceback is cut from the top to stay short
    enough for a URL."""
    title = private(f"Error in {fault.where}: {fault.summary()}")[:150]
    head = "**What I was doing**\n\n(Please say what you did just before the error.)\n\n**Report**\n\n```text\n"
    tail = "\n```\n"
    text = report(fault)

    def url(text):
        query = urllib.parse.urlencode({"title": title, "body": head + text + tail}, quote_via=urllib.parse.quote)
        return f"{ISSUES}?{query}"

    made = url(text)
    lines = text.split("\n")
    while len(made) > URL_LENGTH and len(lines) > 12:
        # The first lines (where, the versions) stay; the traceback's oldest
        # frames go.
        del lines[10]
        made = url("\n".join(lines[:10] + ["(...)"] + lines[10:]))
    return made


def faults():
    """The errors kept, last seen first."""
    return sorted(FAULTS.values(), key=lambda fault: fault.last, reverse=True)


def fault_at(index):
    shown = faults()
    return shown[index] if 0 <= index < len(shown) else None


class OPENCLARE_OT_error_report(bpy.types.Operator):
    """Errors in openclare: copy a report of each, or report it on GitHub"""

    bl_idname = "openclare.error_report"
    bl_label = "openclare Errors"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=520)

    def execute(self, context):
        return {"FINISHED"}

    def draw(self, context):
        draw_faults(self.layout, every=True)


def draw_faults(layout, every):
    """What the popup (`every`) and the panel show of the errors kept."""
    shown = faults()
    if not shown:
        layout.label(text="No error in openclare", icon="CHECKMARK")
        return
    column = layout.column()
    column.alert = True
    column.label(text="openclare hit an error. Please report it:", icon="ERROR")
    for index, fault in enumerate(shown if every else shown[:1]):
        box = layout.box()
        box.label(text=f"{fault.where}: {fault.summary()}"[:120])
        box.label(text=f"{fault.count} time{'s' if fault.count != 1 else ''}, last at {stamp(fault.last)[11:]}")
        row = box.row()
        row.operator(OPENCLARE_OT_error_copy.bl_idname, icon="COPYDOWN").index = index
        row.operator(OPENCLARE_OT_error_issue.bl_idname, icon="URL").index = index
    row = layout.row()
    if not every and len(shown) > 1:
        row.operator(OPENCLARE_OT_error_report.bl_idname, text=f"All {len(shown)} Errors", icon="ERROR")
    row.operator(OPENCLARE_OT_error_dismiss.bl_idname, icon="X")


class OPENCLARE_OT_error_copy(bpy.types.Operator):
    """Copy a report of this error to the clipboard: where, the versions and the traceback"""

    bl_idname = "openclare.error_copy"
    bl_label = "Copy Report"
    bl_options = {"INTERNAL"}

    index: bpy.props.IntProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        fault = fault_at(self.index)
        if fault is None:
            return {"CANCELLED"}
        context.window_manager.clipboard = report(fault)
        self.report({"INFO"}, "openclare: the report of the error is in the clipboard")
        return {"FINISHED"}


class OPENCLARE_OT_error_issue(bpy.types.Operator):
    """Open a new issue on GitHub, filled in with a report of this error; nothing is sent before you submit it"""

    bl_idname = "openclare.error_issue"
    bl_label = "Report on GitHub"
    bl_options = {"INTERNAL"}

    index: bpy.props.IntProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        fault = fault_at(self.index)
        if fault is None:
            return {"CANCELLED"}
        bpy.ops.wm.url_open(url=issue_url(fault))
        return {"FINISHED"}


class OPENCLARE_OT_error_dismiss(bpy.types.Operator):
    """Forget the errors kept: the warning goes until the next one"""

    bl_idname = "openclare.error_dismiss"
    bl_label = "Dismiss"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        FAULTS.clear()
        redraw()
        return {"FINISHED"}


def draw_header(self, context):
    """In the header of the 3D Viewport, once an error is kept: the button
    of the popup."""
    if not FAULTS:
        return
    row = self.layout.row()
    row.alert = True
    count = len(FAULTS)
    row.operator(OPENCLARE_OT_error_report.bl_idname, text="openclare Error" + (f"s ({count})" if count > 1 else ""),
                 icon="ERROR")


CLASSES = (OPENCLARE_OT_error_report, OPENCLARE_OT_error_copy, OPENCLARE_OT_error_issue, OPENCLARE_OT_error_dismiss)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_HT_header.append(draw_header)


def unregister():
    bpy.types.VIEW3D_HT_header.remove(draw_header)
    if bpy.app.timers.is_registered(redraw):
        bpy.app.timers.unregister(redraw)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
