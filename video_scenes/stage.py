"""The stage of a video scene, inside Blender: the mouse and the keys of the
scene, sent as real events, and the picture of the screen, taken one video
frame at a time.

The time of a scene is that of its video, not that of the machine: a step of
the scene moves the mouse by a sixtieth of a second, Blender handles the event
and draws, and only then the screen is read. The movement is as smooth on a
slow machine as on a fast one. A computation is the exception: it takes the
time it takes, its pictures are dated, and the montage (`montage.py`) plays
them faster.

The pictures have no cursor: the events move none (Blender takes the place of
the mouse from the event, the X server knows nothing of it). Each picture is
logged with the place of the mouse the event was sent at, its button and its
keys, and the montage draws the cursor from that log: what Blender was told
and what is seen are one path.

A scene is a generator: it yields each time Blender has to run. The methods
here that take time are generators too, called with `yield from`."""

import importlib
import json
import math
import os
import subprocess
import sys
import time
import traceback

import bpy
import numpy
from bpy_extras import view3d_utils
from mathutils import Vector

FPS = 60
ADDON = "bl_ext.user_default.openclare"
# How many times Blender runs before the screen is read: the event is handled
# and drawn in the first, what it asks to be drawn again in the second.
SETTLE = 2
# The longest a computation may take, in seconds.
LONGEST = 300.0


class SceneFailed(AssertionError):
    """A check of the scene that does not hold: the test fails."""


def expect(holds, said):
    if not holds:
        raise SceneFailed(said)


def module(name):
    """A module of the add-on under test, as "mesh_overlay.loops"."""
    return importlib.import_module(f"{ADDON}.{name}")


def eased(t):
    """Where a hand is at the time `t` of its move, both from 0 to 1: it
    starts and stops with no speed nor acceleration (minimum jerk)."""
    return t * t * t * (10.0 - 15.0 * t + 6.0 * t * t)


def steady(t, ramp=0.18):
    """As `eased`, for a stroke: at speed along most of it, slow only over
    the share `ramp` at each end."""
    whole = 1.0 - ramp
    if t < ramp:
        return t * t / (2.0 * ramp * whole)
    if t > 1.0 - ramp:
        return 1.0 - (1.0 - t) ** 2 / (2.0 * ramp * whole)
    return (t - ramp / 2.0) / whole


class Stage:
    def __init__(self, folder, framebuffer):
        self.window = bpy.context.window_manager.windows[0]
        self.width, self.height = self.window.width, self.window.height
        self.screen = self.opened(framebuffer)
        self.folder = folder
        self.frames, self.notes, self.facts = [], [], {}
        self.mouse = (self.width * 0.5, self.height * 0.25)
        self.held, self.label = None, None
        self.encoder = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{self.width}x{self.height}",
             "-r", str(FPS), "-i", "-", "-c:v", "libx264rgb", "-preset", "ultrafast", "-qp", "0",
             str(folder / "screen.mkv")], stdin=subprocess.PIPE)

    def opened(self, framebuffer):
        """The screen as its X server keeps it in a file (`-fbdir`): an XWD
        header of 32-bit words, the colours, then the rows of pixels."""
        head = numpy.fromfile(framebuffer, ">u4", 25)
        size, width, height, bits, row, colours = (int(head[k]) for k in (0, 4, 5, 11, 12, 19))
        expect((width, height) == (self.width, self.height) and bits == 32 and row == 4 * width,
               f"the window ({self.width}x{self.height}) does not fill the screen ({width}x{height}, {bits} bits)")
        return numpy.memmap(framebuffer, numpy.uint8, "r", offset=size + 12 * colours, shape=(height * row,))

    # The picture --------------------------------------------------------------

    def area(self, kind="VIEW_3D"):
        return next(area for area in self.window.screen.areas if area.type == kind)

    def region(self, kind="VIEW_3D", name="WINDOW"):
        return next(region for region in self.area(kind).regions if region.type == name)

    def override(self, kind="VIEW_3D"):
        """Blender's context in the editor `kind`, for an operator."""
        return bpy.context.temp_override(window=self.window, area=self.area(kind), region=self.region(kind))

    def run(self, times=SETTLE):
        """Lets Blender run, with nothing recorded."""
        for _ in range(times):
            self.area().tag_redraw()
            yield

    def capture(self, repeat=1, real=None):
        """The screen as it is now, in the video for `repeat` frames."""
        self.encoder.stdin.write(self.screen)
        self.frames.append({"mouse": self.mouse, "held": self.held, "label": self.label, "repeat": repeat,
                            "real": real})

    def frame(self):
        """One frame of the video, once Blender has drawn."""
        yield from self.run()
        self.capture()

    def hold(self, seconds):
        """Nothing moves."""
        yield from self.run()
        self.capture(repeat=max(1, round(seconds * FPS)))

    def note(self, said, details):
        """A note for the editor of the video, from the next frame on: what is
        `said` in the voice script, and the `details` written beside it."""
        self.notes.append({"frame": len(self.frames), "said": said, "details": details})

    # The mouse and the keys -----------------------------------------------------

    def event(self, kind, value, **keys):
        x, y = self.mouse
        self.window.event_simulate(type=kind, value=value, x=int(x), y=int(y), **keys)

    def put(self, at):
        """The mouse at `at`, in pixels of the window from its bottom left: whole
        ones, as an event holds them, so that the cursor is drawn there."""
        self.mouse = (min(max(round(at[0]), 0), self.width - 1), min(max(round(at[1]), 0), self.height - 1))
        self.event("MOUSEMOVE", "NOTHING")

    def move(self, to, seconds=None):
        """The mouse goes to `to` as a hand does: along a slight arc, slow at both
        ends, in a time that grows with the way (`seconds` to choose it)."""
        start, way = Vector(self.mouse), Vector(to) - Vector(self.mouse)
        if seconds is None:
            seconds = 0.35 + 0.13 * math.log2(1.0 + way.length / 40.0)
        side = Vector((-way.y, way.x)) * (0.10 if way.x >= 0.0 else -0.10)
        count = max(1, round(seconds * FPS))
        for k in range(1, count + 1):
            t = eased(k / count)
            self.put(start + way * t + side * (4.0 * t * (1.0 - t)))
            yield from self.frame()

    def press(self, button="LEFTMOUSE"):
        self.held = button
        self.event(button, "PRESS")
        yield from self.frame()

    def release(self):
        button, self.held = self.held, None
        self.event(button, "RELEASE")
        yield from self.frame()

    def click(self, to, button="LEFTMOUSE"):
        """Goes to `to`, rests, and clicks."""
        yield from self.move(to)
        yield from self.hold(0.15)
        yield from self.press(button)
        yield from self.hold(0.1)
        yield from self.release()
        yield from self.hold(0.3)

    def drag(self, path, seconds, button="LEFTMOUSE"):
        """A stroke along `path`, pixels of the window, pressed at its first
        point and let go at its last. Returns the places the mouse was at."""
        yield from self.move(path[0])
        yield from self.hold(0.2)
        yield from self.press(button)
        lengths = [0.0]
        for a, b in zip(path, path[1:]):
            lengths.append(lengths[-1] + math.dist(a, b))
        xs, ys = zip(*path)
        count, been = max(2, round(seconds * FPS)), [self.mouse]
        for k in range(1, count + 1):
            at = steady(k / count) * lengths[-1]
            self.put((numpy.interp(at, lengths, xs), numpy.interp(at, lengths, ys)))
            been.append(self.mouse)
            yield from self.frame()
        yield from self.hold(0.15)
        yield from self.release()
        return been

    def key(self, kind, label, **keys):
        """A key pressed, `label` shown beside the cursor meanwhile."""
        self.label = label
        self.event(kind, "PRESS", **keys)
        yield from self.frame()
        self.event(kind, "RELEASE", **keys)
        yield from self.hold(0.7)
        self.label = None

    # Where things are ------------------------------------------------------------

    def pixel(self, point):
        """Where the 3D viewport shows `point`, in pixels of the window."""
        region = self.region()
        at = view3d_utils.location_3d_to_region_2d(region, self.area().spaces.active.region_3d, Vector(point))
        expect(at is not None, f"{tuple(point)} is behind the view")
        return region.x + at.x, region.y + at.y

    def button(self, command, kind="PROPERTIES", region="WINDOW"):
        """The middle of the button that runs `command`, as Blender writes it
        ("bpy.ops.object.openclare_remesh()"). Blender says what a button runs
        only for the one under the mouse: the region is swept, nothing being
        recorded, and the mouse put back."""
        before, area, found, others = self.mouse, self.area(kind), [], set()
        region = self.region(kind, region)
        columns = [region.x + region.width * share for share in (0.25, 0.5, 0.75)]
        for y in range(region.y + region.height - 8, region.y + 8, -14):
            for x in columns:
                self.put((x, y))
                yield
                yield
                bpy.context.window_manager.clipboard = ""
                try:
                    with bpy.context.temp_override(window=self.window, area=area, region=region):
                        bpy.ops.ui.copy_python_command_button()
                except RuntimeError:
                    continue  # no button there
                others.add(bpy.context.window_manager.clipboard)
                if bpy.context.window_manager.clipboard == command:
                    found.append((x, y))
            if found and found[-1][1] > y:
                break
        self.put(before)
        yield from self.run(4)
        expect(found, f"no button runs {command}; those there run {sorted(others)}")
        xs, ys = zip(*found)
        return (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0

    # The view ----------------------------------------------------------------------

    def look(self, view):
        """The 3D viewport put at `view`: (place looked at, rotation, distance)."""
        shown = self.area().spaces.active.region_3d
        shown.view_location, shown.view_rotation, shown.view_distance = view

    def looking(self):
        shown = self.area().spaces.active.region_3d
        return shown.view_location.copy(), shown.view_rotation.copy(), shown.view_distance

    def camera(self, view, seconds):
        """The view goes to `view` by itself, as no hand turns it so evenly."""
        start, count = self.looking(), max(1, round(seconds * FPS))
        for k in range(1, count + 1):
            t = eased(k / count)
            self.look((start[0].lerp(view[0], t), start[1].slerp(view[1], t),
                       start[2] * (view[2] / start[2]) ** t))
            yield from self.frame()

    # A computation -----------------------------------------------------------------

    def wait(self, done, seconds, said, details):
        """Records until `done()`, for `seconds` of the video whatever it took,
        under a note that says by how much it is sped up: `{speed}` and
        `{real}` in its `details`."""
        first, began = len(self.frames), time.monotonic()
        while True:
            yield from self.run(1)
            real = time.monotonic() - began
            self.capture(real=real)
            if done():
                break
            expect(real < LONGEST, f"the computation was not over after {LONGEST:.0f} s")
        dates = [frame["real"] for frame in self.frames[first:]]
        count = max(1, round(seconds * FPS))
        # The picture shown at each frame of the video: the last one taken by then.
        shown = numpy.searchsorted(dates, [real * (k + 1) / count for k in range(count)], side="right") - 1
        times = numpy.bincount(numpy.maximum(shown, 0), minlength=len(dates))
        for frame, repeat in zip(self.frames[first:], times):
            frame["repeat"] = int(repeat)
        self.notes.append({"frame": first, "said": said,
                           "details": details.format(speed=f"{real / seconds:.1f}", real=f"{real:.1f}")})

    def quietly(self, done):
        """Waits until `done()`, with nothing recorded."""
        began = time.monotonic()
        while not done():
            expect(time.monotonic() - began < LONGEST, f"the computation was not over after {LONGEST:.0f} s")
            yield

    def close(self):
        self.encoder.stdin.close()
        expect(self.encoder.wait() == 0, "ffmpeg could not write the pictures of the screen")


def setup_window():
    """What a video asks of the preferences, on top of scripts/video_vertical.py:
    what depends on the time of the machine is off."""
    view = bpy.context.preferences.view
    view.show_tooltips = False
    view.smooth_view = 0


def perform(scene, folder, framebuffer):
    """Plays `scene` and ends Blender, `folder`/report.json written: what was
    checked, or what failed."""
    setup_window()
    state = {"stage": None, "play": None}

    def ended(failed):
        stage, report = state["stage"], {"failed": failed}
        if stage is not None:
            report.update(fps=FPS, size=(stage.width, stage.height), frames=stage.frames, notes=stage.notes,
                          facts=stage.facts)
        (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")
        sys.stdout.flush()
        # Not `quit_blender`, which asks about the file changed.
        os._exit(0)

    def step():
        try:
            if state["play"] is None:
                state["stage"] = Stage(folder, framebuffer)
                state["play"] = scene.play(state["stage"])
            next(state["play"])
            return 0.0
        except StopIteration:
            pass
        except BaseException as error:
            if not isinstance(error, SceneFailed):
                traceback.print_exc()
            ended(f"{type(error).__name__}: {error}")
        try:
            state["stage"].close()
        except BaseException as error:
            ended(str(error))
        ended(None)

    bpy.app.timers.register(step, first_interval=1.5)
