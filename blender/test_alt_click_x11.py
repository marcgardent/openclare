"""Alt+click on a loop, in every mode of the Loops tool, clicked for real, and
Alt+drag (middle drag with no emulation) turning the view from anywhere:
through the X server (XTest), as a person's mouse would, so that Blender's
own handling of the events runs, Emulate 3 Button Mouse included, which a
simulated event skips. Three Blenders: the emulation on Alt, on the OS key,
and off; with --profile, a fourth with the preferences of that Blender
profile as they are (scripts/try-*.sh make one from a person's own).

Run, in an X server of its own:
scripts/blender-hidden.sh --run python3 blender/test_alt_click_x11.py [--profile DIR]

Needs libX11 and libXtst."""

import ctypes
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
x11 = ctypes.CDLL("libX11.so.6")
xtst = ctypes.CDLL("libXtst.so.6")
x11.XOpenDisplay.restype = ctypes.c_void_p
display = ctypes.c_void_p(x11.XOpenDisplay(None))
if not display:
    sys.exit("no X display: run under scripts/blender-hidden.sh --run")
ALT = x11.XKeysymToKeycode(display, 0xFFE9)


def flush(pause=0.12):
    x11.XFlush(display)
    time.sleep(pause)


def move(x, y):
    xtst.XTestFakeMotionEvent(display, -1, x, y, 0)
    flush()


def button(down, which=1):
    xtst.XTestFakeButtonEvent(display, which, 1 if down else 0, 0)
    flush()


def key(code, down):
    xtst.XTestFakeKeyEvent(display, code, 1 if down else 0, 0)
    flush()


def act(kind, x, y):
    x11.XSetInputFocus(display, 1, 1, 0)
    move(x, y)
    move(x + 1, y)
    if kind == "click":
        button(True)
        button(False)
    elif kind == "alt_click":
        key(ALT, True)
        button(True)
        button(False)
        key(ALT, False)
    elif kind == "alt_drag":
        key(ALT, True)
        button(True)
        for step in range(1, 13):
            move(x + 10 * step, y + 4 * step)
        button(False)
        key(ALT, False)
    elif kind == "middle_drag":
        button(True, 2)
        for step in range(1, 13):
            move(x + 10 * step, y + 4 * step)
        button(False, 2)
    time.sleep(0.6)


def one(emulation, profile=None):
    folder = pathlib.Path(tempfile.mkdtemp(prefix="openclare-alt-"))
    env = dict(os.environ, OPENCLARE_ALT_DIR=str(folder), OPENCLARE_EMULATE=emulation)
    arguments = [os.environ.get("BLENDER", "blender")]
    if profile is None:
        arguments.append("--factory-startup")
    else:
        env["BLENDER_USER_RESOURCES"] = str(profile)
    arguments += ["--python", str(HERE / "test_alt_click_scene.py")]
    blender = subprocess.Popen(arguments, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    done = -1
    try:
        for _ in range(1200):
            result = folder / "result.json"
            if result.exists():
                time.sleep(0.2)
                return json.loads(result.read_text())
            ask = folder / "ask.json"
            if ask.exists():
                try:
                    asked = json.loads(ask.read_text())
                except ValueError:
                    asked = None
                if asked and asked["step"] > done:
                    act(asked["kind"], asked["x"], asked["y"])
                    (folder / f"done-{asked['step']}").write_text("")
                    done = asked["step"]
            time.sleep(0.1)
        return {"error": "timed out"}
    finally:
        blender.kill()


def main():
    runs = [("ALT", None), ("OSKEY", None), ("OFF", None)]
    if "--profile" in sys.argv:
        runs.append(("", pathlib.Path(sys.argv[sys.argv.index("--profile") + 1])))
    failed = False
    for emulation, profile in runs:
        found = one(emulation, profile)
        if "error" in found:
            print("ALT-CLICK", emulation or "profile", "ERROR", found["error"])
            failed = True
            continue
        bad = [mode for mode, good in found["results"].items() if not good]
        print("ALT-CLICK", emulation or f"profile ({found['emulation']})", "every mode" if not bad else "FAILS in " + ", ".join(bad),
              json.dumps(found["results"]))
        failed |= bool(bad)
    print("ALT-CLICK REAL EVENTS", "FAILED" if failed else "OK")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
