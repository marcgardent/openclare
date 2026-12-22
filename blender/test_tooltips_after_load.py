"""The tooltips of the Draw on Mesh column stay after a file is opened, with
its interface or without, and after a new file: Blender draws the cursor of
the tools (`column.draw_cursor`), and the tooltip with it, once at each draw
of the window. A file opened with its interface used to take that cursor
away, with the tooltips and the circles of the tools, until the add-on was
registered again.

Run with (no screen needed):
scripts/blender-hidden.sh --factory-startup \\
    --enable-event-simulate --python-exit-code 1 --python blender/test_tooltips_after_load.py"""

import os
import pathlib
import sys
import tempfile
import traceback

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import openclare  # noqa: E402
from openclare.mesh_overlay import column, tool_state  # noqa: E402

openclare.register()

FOLDER = tempfile.TemporaryDirectory()
FILE = os.path.join(FOLDER.name, "saved.blend")

# What Blender's own draws of the cursor gave: whether each was over the column.
drawn = []
hover = column.draw_hover


def watched(context, mouse):
    drawn.append(hover(context, mouse))
    return drawn[-1]


column.draw_hover = watched


def view():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return window, area, region


def in_view():
    window, area, region = view()
    return bpy.context.temp_override(window=window, area=area, region=region)


def take_tool():
    with in_view():
        bpy.ops.wm.tool_set_by_id(name=tool_state.LOOPS)


def close_splash():
    """Esc in the middle of the view: the splash of Blender takes the mouse."""
    window, _, region = view()
    for value in ("PRESS", "RELEASE"):
        window.event_simulate(type="ESC", value=value, x=region.x + region.width // 2, y=region.y + region.height // 2)


def over_column():
    """The mouse moved onto the second button of the column."""
    window, _, region = view()
    with in_view():
        _, buttons = tool_state.column_layout(bpy.context, region)
    _, left, bottom, side = buttons[1]
    x, y = int(region.x + left + side / 2), int(region.y + bottom + side / 2)
    for at in (x - 3, x):
        window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=at, y=y)


def tooltip_drawn(why):
    def step():
        drawn.clear()
        with in_view():
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        assert drawn, f"{why}: Blender does not draw the cursor of the tools, nor the column's tooltip"
        assert drawn == [True], f"{why}: the tooltip is to be drawn once at each draw of the window: {drawn}"
        print(f"TOOLTIPS AFTER LOAD: drawn after {why}")
    return step


def save():
    bpy.ops.wm.save_as_mainfile(filepath=FILE)


def load(ui):
    return lambda: bpy.ops.wm.open_mainfile(filepath=FILE, load_ui=ui)


def new_file():
    bpy.ops.wm.read_homefile(use_factory_startup=True)


def wait():
    pass


PAUSE = [wait] * 5


def shown_after(why, *steps):
    return list(steps) + PAUSE + [close_splash, take_tool] + PAUSE + [over_column] + PAUSE + [tooltip_drawn(why)]


STEPS = (
    shown_after("the start", save)
    + shown_after("a file opened with its interface", load(True))
    + shown_after("a second one", load(True))
    + shown_after("a file opened without its interface", load(False))
    + shown_after("a new file", new_file)
)


def run():
    try:
        STEPS.pop(0)()
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)
    if not STEPS:
        print("TOOLTIPS AFTER LOAD OK")
        sys.stdout.flush()
        FOLDER.cleanup()
        os._exit(0)
    return 0.1


# Kept through the files opened.
bpy.app.timers.register(run, first_interval=3.0, persistent=True)
